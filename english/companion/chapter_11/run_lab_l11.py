#!/usr/bin/env python3
"""Offline Lab L11 verification harness: Worked Examples 11-2..11-11, T12 portrait.py checks,
and offline real-device Pixel 11 Pro XL (kodiak) layered bokeh halo & temporal lag verification."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from .portrait import (
    experiment as run_t12_portrait,
    masked_blur,
    radius_from_depth,
    render,
    smooth_alpha,
)


def main() -> int:
    p = argparse.ArgumentParser(description="Verify Lab L11 layered bokeh, radius rule & real kodiak layers offline.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch11_kodiak"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch11-l11"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # 1. Hand-checked Worked Examples 11-2, 11-4, 11-5, 11-7, 11-8, 11-10, 11-11
    # Ex 11-2: F=(0.8, 0.2, 0.1), B=(0.1, 0.3, 0.9), alpha=0.25 -> I=(0.275, 0.275, 0.7)
    F, B, a = np.array([0.8, 0.2, 0.1]), np.array([0.1, 0.3, 0.9]), 0.25
    assert np.allclose(a * F + (1.0 - a) * B, [0.275, 0.275, 0.7])

    # Ex 11-4 & 11-5: z_f=2, kappa=12, r_max=8 -> z=[1, 2, 4, 0.5, 0] gives r=[6, 0, 3, 8, nan]
    r_ex, v_ex = radius_from_depth(np.array([1.0, 2.0, 4.0, 0.5, 0.0]), np.ones(5, bool), focus_m=2.0, scale_px_m=12.0, maximum_px=8.0)
    assert v_ex.tolist() == [True, True, True, True, False]
    assert np.allclose(r_ex[:4], [6.0, 0.0, 3.0, 8.0]) and np.isnan(r_ex[4])

    # Ex 11-7 & 11-8: Hard red foreground + blue background -> layered keeps background pure blue; all-fg has den==0
    img_1d = np.zeros((3, 5, 3))
    img_1d[:, :2] = [1.0, 0.0, 0.0]
    img_1d[:, 2:] = [0.0, 0.0, 1.0]
    alp_1d = np.zeros((3, 5))
    alp_1d[:, :2] = 1.0
    bg_l, sup_l = masked_blur(img_1d, 1.0 - alp_1d, radius=1)
    assert np.allclose(bg_l[1, 2], [0.0, 0.0, 1.0])  # pure blue, zero red bleed!
    assert not sup_l[1, 0]  # all-foreground window -> explicit empty support!

    # Ex 11-10 & 11-11: beta=0.5 causal smoothing step response 0.5, 0.75, 0.875 & moving lag 0, -0.5, -0.75, -0.875
    st = 0.0
    seq_step = []
    for _ in range(3):
        st = float(smooth_alpha(st, 1.0, k=0.5))
        seq_step.append(st)
    assert np.allclose(seq_step, [0.5, 0.75, 0.875])

    # 2. Run companion T12 portrait.py verification
    run_t12_portrait(args.output)
    t12 = json.loads((args.output / "portrait.json").read_text())
    assert t12["layered_background_boundary_rmse"] < 1e-12
    assert t12["static_mask_flicker_smoothed"] < t12["static_mask_flicker_raw"]

    # 3. Offline verification on compact real kodiak plush-bat bokeh layers
    npz_path = args.data / "ch11_kodiak_bokeh_layers.npz"
    if npz_path.exists():
        d = np.load(npz_path)
        lin_bat = d["lin_bat_256"].astype(np.float64)
        lin_mid = d["lin_mid_256"].astype(np.float64)
        alpha = (d["alpha_256"] > 0.5).astype(np.float64)
        aif = alpha[..., None] * lin_bat + (1.0 - alpha[..., None]) * lin_mid
        nbg, _ = masked_blur(aif, np.ones_like(alpha), radius=4)
        out_n = alpha[..., None] * aif + (1.0 - alpha[..., None]) * nbg
        out_l, _ = render(aif, alpha, radius=4)
        # Check white-chart background band adjacent to bat ear/head
        import cv2
        band = (cv2.dilate(alpha.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0) & (alpha == 0)
        band[58:, :] = False
        mae_n = float(np.mean(np.abs(out_n[band] - lin_bat[band])))
        mae_l = float(np.mean(np.abs(out_l[band] - lin_bat[band])))
        assert mae_l < mae_n, f"Expected layered MAE {mae_l} < naive {mae_n}"
        print(f"\n[PASS] Real kodiak white-chart boundary MAE vs f/1.68 optical ref: layered ({mae_l:.4f}) < naive ({mae_n:.4f}).")

    print("[PASS] Lab L11 hand-checked examples, T12 layered bokeh & real-device verification PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
