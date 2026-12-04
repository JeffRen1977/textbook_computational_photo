#!/usr/bin/env python3
"""Lab L06 offline & real-device AWB/CCM verification runner."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np

from .awb import angular_error_deg, estimate_gains, experiment as run_awb_synth
from .color import experiment as run_ccm_synth


def main() -> int:
    p = argparse.ArgumentParser(description="Run Lab L06 AWB/CCM synthetic & real kodiak RAW checks.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch06_kodiak"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch06-l06"))
    args = p.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    # 1. Deterministic Chapter 06 synthetic counterexamples & temporal occlusion hold
    synth = run_awb_synth(args.output / "awb_synth")
    run_ccm_synth(args.output / "ccm_synth")

    # Verify red_wall Gray-World fails while Neutral-ROI succeeds
    by_sm = {(r["scene"], r["method"]): r for r in synth["scenes"]}
    assert by_sm[("red_wall", "gray_world")]["angle_left_deg"] > 20.0
    assert by_sm[("red_wall", "neutral_roi")]["angle_left_deg"] < 1e-6
    assert synth["temporal_occlusion"]["beta_0.5"]["adapted_frame"] > synth["temporal_occlusion"]["beta_1.0"]["adapted_frame"]

    # 2. Verify real 12-bit kodiak RAW thumbnail (black-level offset trap + neutral desk vs gray-world)
    thumb = args.data / "ch06_kodiak_raw_thumb.npz"
    if thumb.exists():
        d = np.load(thumb)
        lin = d["linear_rgb"].astype(np.float64)
        nobl = d["unsubtracted_rgb"].astype(np.float64)
        ref_wb = d["auto_wb_gains"].astype(np.float64)
        e_ref = np.array([1.0 / ref_wb[0], 1.0, 1.0 / ref_wb[2]])
        H, W, _ = lin.shape
        desk = np.zeros((H, W), dtype=bool)
        desk[int(0.78 * H):int(0.96 * H), int(0.15 * W):int(0.85 * W)] = True

        est_ok = estimate_gains(lin, desk)
        est_bad = estimate_gains(nobl, desk)
        ang_ok = angular_error_deg(est_ok["est_illum"], e_ref)
        ang_bad = angular_error_deg(est_bad["est_illum"], e_ref)
        assert ang_ok < 5.0, f"Expected desk ROI with BL=256 within 5 deg, got {ang_ok}"
        assert ang_bad > 12.0, f"Expected missing black-level subtraction to collapse gains (>12 deg), got {ang_bad}"
        print(f"\n[PASS] Real kodiak 12-bit RAW verified: Desk ROI (BL=256) = {ang_ok:.2f} deg vs No-Black-Sub = {ang_bad:.2f} deg.")
        print("[PASS] Lab L06 synthetic + real-device verification PASSED.")
    else:
        print(f"\n[WARN] {thumb} not found; synthetic checks passed. Capture via capture_ch06.py or download ch06_kodiak from Google Drive.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
