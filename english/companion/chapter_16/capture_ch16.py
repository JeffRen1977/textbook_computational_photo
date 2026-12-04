#!/usr/bin/env python3
"""Live Qualcomm Android Camera2 benchmark & telemetry harness for Chapter 16.

Uses 100% standard public Android Camera2 APIs via BookCamCapture (Ch16BenchRunner):
  16A: Multi-stream session configuration matrix (format/size combinations)
  16B: Multi-stream asynchronous event & image arrival skew (RAW + YUV + JPEG + Partial/Total results)
  16C: Qualcomm YUV_420_888 stride/alignment, CPU stride-copy vs HardwareBuffer zero-copy, maxImages exhaustion
  16D: Computational photography captureBurst() patterns (HDR bracket, 8-frame MFNR RAW burst, Spectra ISP latency)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from ..common.capture_common import adb, get_device_info, run_capture_session


def read_qualcomm_hw_profile(serial: str) -> dict:
    """Query public Android/Qualcomm SoC, GPU, DSP, CamX, and thermal properties over adb."""
    cmd = (
        "echo SOC_ID=$(cat /sys/devices/soc0/soc_id 2>/dev/null); "
        "echo SOC_MACHINE=$(cat /sys/devices/soc0/machine 2>/dev/null); "
        "echo SOC_FAMILY=$(cat /sys/devices/soc0/family 2>/dev/null); "
        "echo GPU_MODEL=$(cat /sys/class/kgsl/kgsl-3d0/gpu_model 2>/dev/null); "
        "echo GPU_MAX_CLK=$(cat /sys/class/kgsl/kgsl-3d0/max_gpuclk 2>/dev/null); "
        "echo PUBLIC_LIBS=$(cat /vendor/etc/public.libraries.txt 2>/dev/null | tr '\\n' ','); "
        "echo THERMAL_START; "
        "for z in /sys/class/thermal/thermal_zone*; do "
        "  t=$(cat $z/type 2>/dev/null); v=$(cat $z/temp 2>/dev/null); "
        "  case $t in cpu-max-virtual|gpu-max-virtual|gpuss-1|nsphvx-0|nsphmx-0|nsp-max-virtual|camera|video) "
        "    echo $t=$v ;; "
        "  esac; "
        "done; "
        "echo CAMX_START; "
        "for f in /vendor/lib64/camera/com.qti.*; do echo ${f##*/}; done | head -n 40"
    )
    out = adb(serial, "shell", cmd, check=False).stdout
    profile: dict = {"thermal_mC": {}, "camx_nodes": []}
    section = "props"
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        if line == "THERMAL_START":
            section = "thermal"
            continue
        if line == "CAMX_START":
            section = "camx"
            continue
        if section == "props" and "=" in line:
            k, v = line.split("=", 1)
            if k == "PUBLIC_LIBS":
                profile["public_libraries"] = [x for x in v.split(",") if x]
            else:
                profile[k.lower()] = v
        elif section == "thermal" and "=" in line:
            k, v = line.split("=", 1)
            try:
                profile["thermal_mC"][k] = int(v)
            except ValueError:
                pass
        elif section == "camx":
            profile["camx_nodes"].append(line)
    return profile


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture Chapter 16 Qualcomm Camera2 telemetry & benchmarks.")
    parser.add_argument("--serial", default="G0B68K0263540013", help="ADB device serial")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("english/data/captures/ch16_p26"),
        help="Output directory for pulled artifacts",
    )
    parser.add_argument("--camera-id", default="0", help="Camera2 camera ID")
    parser.add_argument("--install-apk", action="store_true", help="Install freshly built APK before capture")
    args = parser.parse_args()

    if args.install_apk:
        apk = Path(__file__).resolve().parents[1] / "common" / "build" / "book-camcapture.apk"
        if not apk.exists():
            raise FileNotFoundError(f"APK not built: {apk}")
        print(f"Installing {apk} on {args.serial}...", flush=True)
        adb(args.serial, "install", "-r", "-g", str(apk))

    args.out.mkdir(parents=True, exist_ok=True)
    dev_info = get_device_info(args.serial)
    (args.out / "device_info.json").write_text(json.dumps(dev_info, indent=2) + "\n")

    hw_before = read_qualcomm_hw_profile(args.serial)

    spec = {
        "mode": "ch16_bench",
        "camera_id": args.camera_id,
        "dump_capabilities": True,
    }
    run_capture_session(args.serial, "ch16_p26", spec, args.out, timeout_s=180)

    hw_after = read_qualcomm_hw_profile(args.serial)
    hw_profile = {
        **hw_before,
        "thermal_before_mC": hw_before.get("thermal_mC", {}),
        "thermal_after_mC": hw_after.get("thermal_mC", {}),
    }
    hw_profile.pop("thermal_mC", None)
    (args.out / "qualcomm_hw_profile.json").write_text(json.dumps(hw_profile, indent=2) + "\n")

    bench_path = args.out / "ch16_bench.json"
    if bench_path.exists():
        data = json.loads(bench_path.read_text())
        print("\n=== Chapter 16 Qualcomm p26 Capture Summary ===")
        print(f"16A stream combinations tested: {len(data.get('exp16a_stream_matrix', []))}")
        print(f"16B async timeline frames: {len(data.get('exp16b_async_timeline', {}).get('frames', []))}")
        print(f"16C YUV resolutions tested: {len(data.get('exp16c_stride_and_copy', {}).get('yuv_resolutions', []))}")
        ex = data.get("exp16c_stride_and_copy", {}).get("max_images_exhaustion_test", {})
        print(f"16C maxImages={ex.get('max_images')} exhaustion caught: {ex.get('caught_exception')}")
        d = data.get("exp16d_comp_photo_bursts", {})
        print(f"16D HDR bracket frames: {len(d.get('hdr_bracket_burst', []))}, MFNR RAW burst: {len(d.get('mfnr_8frame_raw_burst', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
