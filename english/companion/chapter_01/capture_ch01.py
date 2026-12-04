#!/usr/bin/env python3
"""Capture Chapter 01 real-device dataset on p26 (AEOTS / Qualcomm vienna).

Experiments captured:
  1A. Auto-3A baseline (RAW_SENSOR + DNG + JPEG + full Camera2 characteristics)
  1B. Requested vs. actual SENSOR_EXPOSURE_TIME sweep (Worked Example 1-13 on real device),
      including out-of-range clamp tests (10 us < min, 500 ms > max) at fixed ISO 200
  1C. Single-factor exposure & gain comparison (0.5x/1x/2x exposure at 1x ISO, plus 0.5x exp at 2x ISO)
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent / "common"))
from capture_common import run_capture_session, write_sha256_manifest


def build_ch01_spec() -> dict:
    return {
        "mode": "capture",
        "dump_capabilities": True,
        "camera_id": "0",
        "raw": True,
        "dng": True,
        "jpeg": True,
        "yuv": False,
        "max_images": 4,
        "warmup_frames": 6,
        "shots": [
            # 1A: Auto-3A baseline
            {
                "label": "1A_auto_baseline",
                "ae_mode": "AUTO",
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "AUTO",
                "count": 1,
            },
            # 1B: Worked Example 1-13 — requested vs. actual exposure sweep at fixed ISO 200
            {
                "label": "1B_req_0p01ms_clamp_lo",
                "ae_mode": "OFF",
                "exposure_ns": 10_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1B_req_1ms_iso200",
                "ae_mode": "OFF",
                "exposure_ns": 1_000_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1B_req_5ms_iso200",
                "ae_mode": "OFF",
                "exposure_ns": 5_000_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1B_req_10ms_iso200",
                "ae_mode": "OFF",
                "exposure_ns": 10_000_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1B_req_20ms_iso200",
                "ae_mode": "OFF",
                "exposure_ns": 20_000_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1B_req_50ms_iso200",
                "ae_mode": "OFF",
                "exposure_ns": 50_000_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1B_req_500ms_clamp_hi",
                "ae_mode": "OFF",
                "exposure_ns": 500_000_000,
                "iso": 200,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            # 1C: Single-factor exposure vs. gain trade-off relative to baseline
            {
                "label": "1C_exp_0p5x_iso_1x",
                "ae_mode": "OFF",
                "exposure_scale": 0.5,
                "iso_scale": 1.0,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1C_exp_1p0x_iso_1x",
                "ae_mode": "OFF",
                "exposure_scale": 1.0,
                "iso_scale": 1.0,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1C_exp_2p0x_iso_1x",
                "ae_mode": "OFF",
                "exposure_scale": 2.0,
                "iso_scale": 1.0,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
            {
                "label": "1C_exp_0p5x_iso_2x",
                "ae_mode": "OFF",
                "exposure_scale": 0.5,
                "iso_scale": 2.0,
                "af_mode": "LOCK_BASELINE",
                "awb_mode": "OFF",
                "count": 1,
            },
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", default="G0B68K0263540013")
    parser.add_argument(
        "--out",
        type=Path,
        default=SCRIPT_DIR.parents[1] / "data" / "captures" / "ch01_p26",
    )
    args = parser.parse_args()

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session = f"ch01_{ts}"
    out_dir = args.out.resolve()
    spec = build_ch01_spec()
    run_capture_session(args.serial, session, spec, out_dir)
    manifest = write_sha256_manifest(out_dir)
    print(f"Chapter 01 capture complete. Saved to {out_dir}")
    print(f"Manifest written to {manifest}")


if __name__ == "__main__":
    main()
