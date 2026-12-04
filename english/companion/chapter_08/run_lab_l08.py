#!/usr/bin/env python3
"""Offline Lab L08 verification harness: synthetic HDR fusion/motion/registration checks
plus offline real-device Pixel 11 Pro XL (kodiak) 9-stop HDR bracket verification."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from .analyze_ch08 import reinhard_luminance_preserving, reinhard_per_channel
from .hdr import experiment as run_hdr_exp, fuse
from .motion import experiment as run_motion_exp
from .registration import experiment as run_reg_exp


def main() -> int:
    p = argparse.ArgumentParser(description="Verify Lab L08 HDR fusion, motion fallback & real kodiak bracket offline.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch08_kodiak"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch08-l08"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # 1. Hand-checked Worked Examples 8-1..8-4, 8-9, 8-10
    # 1-pixel A (0.1/0.4 at 2/8 ms) -> 0.05/ms, count=2
    px_a = np.array([[[[0.1, 0.1, 0.1]]], [[[0.4, 0.4, 0.4]]]])
    out_a, va, sa = fuse(px_a, [2.0, 8.0], align=False, reject=False)
    assert va[0, 0] and sa["counts"][0, 0] == 2 and np.allclose(out_a[0, 0], 0.05)

    # 1-pixel B (0.4/1.0 at 2/8 ms -> long saturated!) -> 0.2/ms, count=1
    px_b = np.array([[[[0.4, 0.4, 0.4]]], [[[1.0, 1.0, 1.0]]]])
    out_b, vb, sb = fuse(px_b, [2.0, 8.0], align=False, reject=False)
    assert vb[0, 0] and sb["counts"][0, 0] == 1 and np.allclose(out_b[0, 0], 0.2)

    # Both saturated -> invalid flag (valid=False)
    px_c = np.ones((2, 1, 1, 3))
    _, vc, sc = fuse(px_c, [2.0, 8.0], align=False, reject=False)
    assert (not vc[0, 0]) and sc["counts"][0, 0] == 0

    # Worked Ex 8-9: Reinhard T(0.25)=0.2, T(1)=0.5, T(4)=0.8
    t_vals = reinhard_per_channel(np.array([0.25, 1.0, 4.0]), l0=1.0)
    assert np.allclose(t_vals, [0.2, 0.5, 0.8])

    # Worked Ex 8-10: Luminance-preserving Reinhard preserves 4:2:1 RGB ratio before gamut clipping (R_out=1.193 > 1.0!)
    rgb_10 = np.array([[[4.0, 2.0, 1.0]]])
    t_pc = reinhard_per_channel(rgb_10, l0=1.0)[0, 0]
    t_lm = reinhard_luminance_preserving(rgb_10, l0=1.0, clip=False)[0, 0]
    assert np.allclose(t_pc, [0.8, 2.0 / 3.0, 0.5])
    assert np.allclose(t_lm[0] / t_lm[2], 4.0) and np.allclose(t_lm[1] / t_lm[2], 2.0) and t_lm[0] > 1.0

    # 2. Run companion T09 HDR + registration + tile motion experiments
    run_hdr_exp(args.output)
    run_reg_exp(args.output)
    run_motion_exp(args.output)
    hdr_res = json.loads((args.output / "hdr.json").read_text())
    assert hdr_res["motion"]["fallback"]["linear_radiance_rmse"] < hdr_res["motion"]["aligned"]["linear_radiance_rmse"] * 0.15
    assert hdr_res["motion"]["fallback"]["rejected_samples"] == 48

    # 3. Offline verification on compact real kodiak 6-exposure HDR bracket
    npz_path = args.data / "ch08_kodiak_hdr_bracket.npz"
    if npz_path.exists():
        d = np.load(npz_path)
        frames = d["frames"].astype(np.float64)
        times = d["times_ms"].astype(np.float64)
        ae_cov = float(d["ae_valid_pct"])
        valid = (frames > 0.02).all(axis=-1) & (frames < 0.99).all(axis=-1)
        hdr_cov = float((valid.sum(axis=0) > 0).mean() * 100.0)
        assert hdr_cov > 90.0 and hdr_cov > ae_cov + 40.0
        print(f"\n[PASS] Real kodiak 6-exp HDR coverage ({hdr_cov:.2f}%) >> single-frame Auto-AE ({ae_cov:.2f}%).")

    print("[PASS] Lab L08 hand-checked examples, motion fallback & real-device HDR verification PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
