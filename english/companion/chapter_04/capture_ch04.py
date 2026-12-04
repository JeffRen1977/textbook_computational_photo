#!/usr/bin/env python3
"""Capture Chapter 04 real-device Autofocus & VCM Step-Response dataset on p26 (AEOTS / Qualcomm vienna).

Uses standard Android Camera2 APIs (`CONTROL_AF_MODE_OFF`, `LENS_FOCUS_DISTANCE`, `LENS_STATE`,
`CONTROL_AF_STATE`, `RAW_SENSOR` + `JPEG`) to capture 37 full-resolution frames:
  4A. Auto-AF baseline (1 frame): lets Camera2 AF converge and logs baseline `LENS_FOCUS_DISTANCE`.
  4B. 14-position manual diopter sweep (0.0 D -> 9.5 D, count=2 per position = 28 frames) at
      fixed manual exposure (20 ms), ISO 100, locked WB/CCM, with simultaneous linear `RAW_SENSOR`
      and hardware-sharpened `JPEG` (`nr=2, edge=2`) to compare linear CDAF vs. sharpened JPEG
      focus curves across high-contrast target, secondary depth plane, and weak-texture ROIs.
  4C. Real VCM actuator step-response & settling delay (8 frames): abrupt jump 9.5 D -> 3.0 D
      (4 consecutive frames) and 3.0 D -> 9.5 D (4 consecutive frames), logging requested diopters,
      returned `LENS_FOCUS_DISTANCE`, `LENS_STATE`, `SENSOR_TIMESTAMP`, and frame-by-frame sharpness.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent / "common"))
from capture_common import run_capture_session, write_sha256_manifest


def build_ch04_spec() -> dict:
    shots = [
        # 4A: Auto-AF baseline
        {
            "label": "4A_auto_af_baseline",
            "ae_mode": "AUTO",
            "af_mode": "AUTO",
            "awb_mode": "AUTO",
            "nr_mode": 2,
            "edge_mode": 2,
            "count": 1,
        },
    ]

    # 4B: 14-position manual focus sweep (0.0 D infinity -> 9.5 D macro, dense around ~3.0 D target)
    diopters = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 2.75, 3.0, 3.25, 3.5, 4.0, 5.0, 7.0, 9.5]
    for d in diopters:
        tag = f"{d:.2f}".replace(".", "p")
        shots.append(
            {
                "label": f"4B_focus_{tag}D",
                "ae_mode": "OFF",
                "exposure_ns": 20_000_000,
                "iso": 100,
                "af_mode": "OFF",
                "focus_diopters": d,
                "awb_mode": "OFF",
                "nr_mode": 2,
                "edge_mode": 2,
                "count": 2,
            }
        )

    # 4C: Real VCM actuator step-response & settling delay (abrupt 9.5 D -> 3.0 D, then 3.0 D -> 9.5 D)
    shots.append(
        {
            "label": "4C_step_9p5_to_3p0D",
            "ae_mode": "OFF",
            "exposure_ns": 20_000_000,
            "iso": 100,
            "af_mode": "OFF",
            "focus_diopters": 3.0,
            "awb_mode": "OFF",
            "nr_mode": 2,
            "edge_mode": 2,
            "count": 4,
        }
    )
    shots.append(
        {
            "label": "4C_step_3p0_to_9p5D",
            "ae_mode": "OFF",
            "exposure_ns": 20_000_000,
            "iso": 100,
            "af_mode": "OFF",
            "focus_diopters": 9.5,
            "awb_mode": "OFF",
            "nr_mode": 2,
            "edge_mode": 2,
            "count": 4,
        }
    )

    return {
        "mode": "capture",
        "dump_capabilities": True,
        "camera_id": "0",
        "raw": True,
        "dng": False,
        "jpeg": True,
        "yuv": False,
        "max_images": 4,
        "warmup_frames": 8,
        "shots": shots,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="ADB device serial (e.g., G0B68K0263540013)")
    parser.add_argument(
        "--out",
        type=Path,
        default=SCRIPT_DIR.parents[1] / "data" / "captures" / "ch04_p26",
        help="Output directory for captured Chapter 04 files",
    )
    parser.add_argument("--timeout", type=int, default=240, help="Capture timeout in seconds")
    args = parser.parse_args()

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session = f"ch04_{ts}"
    out_dir = args.out.resolve()
    spec = build_ch04_spec()
    print(f"Starting Chapter 04 AF capture ({session}) on {args.serial} -> {out_dir}", flush=True)
    run_capture_session(args.serial, session, spec, out_dir, timeout_s=args.timeout)
    manifest_path = write_sha256_manifest(out_dir)
    manifest = json.loads(manifest_path.read_text())
    report = json.loads((out_dir / "capture_ledger.json").read_text())

    meta = {
        "chapter": "Chapter 04: Autofocus and Imaging Control",
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        "device_serial": args.serial,
        "session": session,
        "frame_count": len(report.get("frames", [])),
        "file_count": len(manifest),
    }
    (out_dir / "session_info.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
