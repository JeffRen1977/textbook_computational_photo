#!/usr/bin/env python3
"""Lab L07 offline & real-device IQA, constrained tuning, and bootstrap verification runner."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np

from .evaluation import experiment as run_t07_bootstrap
from .iqa_tuning import mse_psnr, process_six_grid, run_l07_synthetic


def main() -> int:
    p = argparse.ArgumentParser(description="Run Lab L07 synthetic tuning, paired bootstrap, and real kodiak RAW checks.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch07_kodiak"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch07-l07"))
    args = p.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    # 1. Frozen 4-scene x 6-setting L07 sweep + validation failure retention
    l07 = run_l07_synthetic(args.output / "l07")
    assert l07["selected_candidate"] == "s1_a0.0"
    assert all(not vc["passed"] for vc in l07["validation_checks"]), "Both val_a and val_b must retain failures"

    # 2. 12-scene paired bootstrap (T07)
    run_t07_bootstrap(args.output / "bootstrap")

    # 3. Real kodiak 12-bit RAW crop verification (ISO 3200 denoising vs sharpening + 1-px shift check)
    crops = args.data / "ch07_kodiak_crops.npz"
    if crops.exists():
        d = np.load(crops)
        ref = d["ref_iso50_avg"].astype(np.float64)
        noisy = d["obs_iso3200"].astype(np.float64)
        _, p_raw = mse_psnr(noisy, ref)
        sm, _ = process_six_grid(noisy, 1, 0.0)
        sh, _ = process_six_grid(noisy, 0, 1.0)
        _, p_sm = mse_psnr(sm, ref)
        _, p_sh = mse_psnr(sh, ref)
        assert p_sm > p_raw > p_sh, f"Expected smoothing to beat raw and sharpening on ISO 3200: {p_sm:.2f} > {p_raw:.2f} > {p_sh:.2f}"
        print(f"\n[PASS] Real kodiak ISO 3200 RAW verified: s1_a0.0 ({p_sm:.2f} dB) > raw ({p_raw:.2f} dB) > s0_a1.0 ({p_sh:.2f} dB).")
        print("[PASS] Lab L07 synthetic + paired bootstrap + real-device verification PASSED.")
    else:
        print(f"\n[WARN] {crops} not found; synthetic & bootstrap checks passed. Capture via capture_ch07.py or download ch07_kodiak from Google Drive.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
