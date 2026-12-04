#!/usr/bin/env python3
"""Capture Chapter 02 real-device sensor/RAW/noise dataset on p26 (AEOTS / Qualcomm vienna).

Experiments captured (33 full-resolution 4096x3072 RAW_SENSOR frames + verification JPEGs):
  2A. Auto-3A baseline + full Camera2 characteristics & SENSOR_NOISE_PROFILE dump (1 frame)
  2B. Multi-exposure temporal pairs (count=2 per setting) at ISO 100 and ISO 400 spanning
      near-dark (34 us) through mid-tones to highlight clipping, for Photon Transfer Curve
      (PTC) estimation and Lab L02 mean-variance fitting (24 frames)
  2C. Same-brightness triad completion at ISO 1600 @ 2.5 ms (count=2) to compare against
      ISO 100 @ 40 ms and ISO 400 @ 10 ms (Worked Examples 2-10 and 2-13) (2 frames)
  2D. Fixed-pattern noise (FPN) vs. random temporal noise burst: 6 additional identical
      frames at ISO 400 @ 10 ms (combined with 2B_iso400_10ms -> N=8 burst for Worked
      Example 2-9 and Homework H06) (6 frames)
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent / "common"))
from capture_common import run_capture_session, write_sha256_manifest


def build_ch02_spec() -> dict:
    shots = [
        # 2A: Auto-3A baseline (locks focus & baseline AWB for manual shots)
        {
            "label": "2A_auto_baseline",
            "ae_mode": "AUTO",
            "af_mode": "LOCK_BASELINE",
            "awb_mode": "AUTO",
            "count": 1,
        },
    ]

    # 2B-1: ISO 100 temporal pairs (near-dark -> saturation cliff)
    iso100_exps = [
        ("0p034ms_dark", 34_016),
        ("5ms", 5_000_000),
        ("20ms", 20_000_000),
        ("40ms", 40_000_000),
        ("120ms", 120_000_000),
        ("278ms_clip", 278_000_000),
    ]
    for tag, exp_ns in iso100_exps:
        shots.append(
            {
                "label": f"2B_iso100_{tag}",
                "ae_mode": "OFF",
                "exposure_ns": exp_ns,
                "iso": 100,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 2,
            }
        )

    # 2B-2: ISO 400 temporal pairs (4x analog gain -> 4x steeper PTC slope K, lower FWC clip)
    iso400_exps = [
        ("0p034ms_dark", 34_016),
        ("2ms", 2_000_000),
        ("10ms", 10_000_000),
        ("30ms", 30_000_000),
        ("80ms", 80_000_000),
        ("180ms_clip", 180_000_000),
    ]
    for tag, exp_ns in iso400_exps:
        shots.append(
            {
                "label": f"2B_iso400_{tag}",
                "ae_mode": "OFF",
                "exposure_ns": exp_ns,
                "iso": 400,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 2,
            }
        )

    # 2C: Same-brightness triad completion (ISO 1600 @ 2.5 ms == ISO 400 @ 10 ms == ISO 100 @ 40 ms)
    shots.append(
        {
            "label": "2C_iso1600_2p5ms",
            "ae_mode": "OFF",
            "exposure_ns": 2_500_000,
            "iso": 1600,
            "af_mode": "LOCK_BASELINE",
            "awb_mode": "OFF",
            "count": 2,
        }
    )

    # 2D: Additional identical frames at ISO 400 @ 10 ms (with 2B_iso400_10ms -> N=8 FPN burst)
    shots.append(
        {
            "label": "2D_fpn_iso400_10ms",
            "ae_mode": "OFF",
            "exposure_ns": 10_000_000,
            "iso": 400,
            "af_mode": "LOCK_BASELINE",
            "awb_mode": "OFF",
            "count": 6,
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
        "warmup_frames": 6,
        "shots": shots,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="ADB device serial (e.g., G0B68K0263540013)")
    parser.add_argument(
        "--out",
        type=Path,
        default=SCRIPT_DIR.parents[1] / "data" / "captures" / "ch02_p26",
        help="Output directory for captured Chapter 02 files",
    )
    parser.add_argument("--timeout", type=int, default=240, help="Capture timeout in seconds")
    args = parser.parse_args()

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session = f"ch02_{ts}"
    out_dir = args.out.resolve()
    spec = build_ch02_spec()
    print(f"Starting Chapter 02 capture ({session}) on {args.serial} -> {out_dir}", flush=True)
    run_capture_session(args.serial, session, spec, out_dir, timeout_s=args.timeout)
    manifest_path = write_sha256_manifest(out_dir)
    manifest = json.loads(manifest_path.read_text())
    report = json.loads((out_dir / "capture_ledger.json").read_text())

    meta = {
        "chapter": "Chapter 02: Optics, Image Sensors, and RAW",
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
