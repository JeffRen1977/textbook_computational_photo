#!/usr/bin/env python3
"""Shared ADB orchestration helpers for BookCamCapture across Chapters 01–18."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

PKG = "com.book.camcapture"
ACTIVITY = f"{PKG}/.CaptureActivity"
AUTHORITY = f"content://{PKG}.files"


def adb(serial: str, *args: str, check: bool = True, capture_output: bool = True) -> subprocess.CompletedProcess:
    cmd = ["adb", "-s", serial, *args]
    return subprocess.run(cmd, check=check, capture_output=capture_output, text=True)


def get_device_info(serial: str) -> dict:
    props = [
        "ro.product.model",
        "ro.product.device",
        "ro.product.manufacturer",
        "ro.hardware",
        "ro.board.platform",
        "ro.build.version.release",
        "ro.build.version.sdk",
        "ro.build.fingerprint",
    ]
    shell_cmd = "; ".join(f"echo {p}=$(getprop {p})" for p in props)
    out = adb(serial, "shell", shell_cmd).stdout
    info = {"serial": serial}
    for line in out.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()
    return info


def content_read_text(serial: str, rel_path: str) -> str:
    res = adb(serial, "shell", "content", "read", "--uri", f"{AUTHORITY}/{rel_path}", check=False)
    if res.returncode != 0:
        return ""
    return res.stdout


def content_pull_file(serial: str, rel_path: str, local_dest: Path):
    local_dest.parent.mkdir(parents=True, exist_ok=True)
    with open(local_dest, "wb") as f:
        subprocess.run(
            ["adb", "-s", serial, "exec-out", "content", "read", "--uri", f"{AUTHORITY}/{rel_path}"],
            stdout=f,
            stderr=subprocess.PIPE,
            check=True,
        )


def content_list_files(serial: str, session_name: str) -> list[tuple[str, int]]:
    res = adb(serial, "shell", "content", "query", "--uri", f"{AUTHORITY}/{session_name}", check=False)
    items = []
    for line in res.stdout.splitlines():
        m = re.search(r"name=([^,\s]+),\s*bytes=(\d+)", line)
        if m:
            items.append((m.group(1), int(m.group(2))))
    return sorted(items)


def run_capture_session(serial: str, session_name: str, spec: dict, local_out_dir: Path, timeout_s: int = 120) -> Path:
    """Push JSON spec to p26, run CaptureActivity, pull results via ContentProvider, and wipe device temp files."""
    local_out_dir.mkdir(parents=True, exist_ok=True)

    spec_local = local_out_dir / "capture_spec.json"
    spec_local.write_text(json.dumps(spec, indent=2) + "\n")
    remote_spec = f"/data/local/tmp/{session_name}_spec.json"
    adb(serial, "push", str(spec_local), remote_spec)
    adb(serial, "shell", f"chmod 644 {remote_spec}")

    # Clean any stale session directory
    adb(serial, "shell", "content", "delete", "--uri", f"{AUTHORITY}/{session_name}", check=False)

    # Wake device screen so Camera2 foreground activity can open the camera cleanly
    adb(serial, "shell", "input keyevent KEYCODE_WAKEUP", check=False)
    adb(serial, "shell", "wm dismiss-keyguard", check=False)

    print(f"Launching {ACTIVITY} on {serial} for session '{session_name}'...", flush=True)
    adb(
        serial,
        "shell",
        "am",
        "start",
        "-W",
        "-n",
        ACTIVITY,
        "--es",
        "session",
        session_name,
        "--es",
        "spec_path",
        remote_spec,
    )

    t0 = time.time()
    status_data = None
    while time.time() - t0 < timeout_s:
        txt = content_read_text(serial, f"{session_name}/status.json")
        if txt.strip().startswith("{"):
            try:
                status_data = json.loads(txt)
                break
            except json.JSONDecodeError:
                pass
        time.sleep(1.0)

    if status_data is None:
        logcat = adb(serial, "shell", "logcat -d -s BookCamCapture AndroidRuntime", check=False).stdout
        raise TimeoutError(f"Timed out waiting for status.json in session {session_name}.\nLogcat:\n{logcat}")

    if not status_data.get("ok"):
        raise RuntimeError(f"Device capture failed: {json.dumps(status_data, indent=2)}")

    files = content_list_files(serial, session_name)
    total_mb = sum(sz for _, sz in files) / (1024 * 1024)
    print(
        f"Device capture succeeded ({status_data.get('frames_captured', 0)} frames, {len(files)} files, {total_mb:.1f} MiB). Pulling...",
        flush=True,
    )

    for fname, expected_bytes in files:
        dest = local_out_dir / fname
        content_pull_file(serial, f"{session_name}/{fname}", dest)
        actual_bytes = dest.stat().st_size
        if actual_bytes != expected_bytes:
            raise IOError(f"Byte count mismatch for {fname}: expected {expected_bytes}, got {actual_bytes}")

    # Dump full dumpsys media.camera snapshot for provenance
    ds = adb(serial, "shell", "dumpsys media.camera").stdout
    (local_out_dir / "dumpsys_media_camera.txt").write_text(ds)

    # Save device properties
    (local_out_dir / "device_info.json").write_text(json.dumps(get_device_info(serial), indent=2) + "\n")

    # Clean up device storage immediately so p26 stays tidy
    adb(serial, "shell", "content", "delete", "--uri", f"{AUTHORITY}/{session_name}", check=False)
    adb(serial, "shell", f"rm -f {remote_spec}", check=False)
    return local_out_dir


def write_sha256_manifest(directory: Path) -> Path:
    manifest = {}
    for p in sorted(directory.rglob("*")):
        if p.is_file() and p.name != "manifest_sha256.json":
            rel = str(p.relative_to(directory))
            manifest[rel] = {
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
    out = directory / "manifest_sha256.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n")
    return out
