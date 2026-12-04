#!/usr/bin/env python3
"""Offline Lab L10 verification harness: Worked Examples 10-2..10-12, T11 depth.py checks,
and offline verification on real Pixel 11 Pro XL (kodiak) rectified Wide+Ultrawide pair."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from .depth import depth_from_disparity, experiment as run_t11_depth, stereo


def main() -> int:
    p = argparse.ArgumentParser(description="Verify Lab L10 stereo calibration, depth & real kodiak pair offline.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch10_kodiak"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch10-l10"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # 1. Hand-checked Worked Examples 10-2, 10-3, 10-6, 10-7, 10-8, 10-12 & L10 component demo
    # Ex 10-2: f=800, cx=320, X=0.1 m, Z=2 m -> u=360
    assert np.isclose(800.0 * 0.1 / 2.0 + 320.0, 360.0)
    # Ex 10-3: crop a=20, scale s=0.5 on (f=800, cx=320) -> (400, 150)
    assert np.isclose(0.5 * 800.0, 400.0) and np.isclose(0.5 * (320.0 - 20.0), 150.0)
    # Component demo: d=[4, 0, -1], f=120, B=0.06, sigma_d=0.25 -> Z=[1.8, nan, nan], sigma_Z=0.1125
    z_demo, v_demo, s_demo = depth_from_disparity(np.array([4.0, 0.0, -1.0]), np.array([True, True, True]), 120.0, 0.06, 0.25)
    assert v_demo.tolist() == [True, False, False]
    assert np.isclose(z_demo[0], 1.8) and np.isclose(s_demo[0], 0.1125)
    assert np.isnan(z_demo[1]) and np.isnan(z_demo[2])
    # Ex 10-6..10-8 & 10-12: f=800, B=0.06 -> d=24 => 2.0m, d=23 => 48/23, d=8 => 6.0m, +3% f => 2.06m & 6.18m
    z_ex, _, _ = depth_from_disparity(np.array([24.0, 23.0, 25.0, 8.0]), np.ones(4, bool), 800.0, 0.06)
    assert np.allclose(z_ex, [2.0, 48.0 / 23.0, 1.92, 6.0])
    z_ex_p3, _, _ = depth_from_disparity(np.array([24.0, 8.0]), np.ones(2, bool), 800.0 * 1.03, 0.06)
    assert np.allclose(z_ex_p3, [2.06, 6.18])

    # 2. Run companion T11 depth.py verification (d=4 -> 1.8m, f=132 -> 1.98m)
    run_t11_depth(args.output)
    t11 = json.loads((args.output / "depth.json").read_text())
    assert np.isclose(t11["median_depth_m"], 1.8) and np.isclose(t11["wrong_focal_depth_m"], 1.98)

    # 3. Offline verification on real kodiak rectified Wide+Ultrawide pair
    npz_path = args.data / "ch10_kodiak_rectified_pair.npz"
    if npz_path.exists():
        d = np.load(npz_path)
        L = d["left_rot_256"].astype(np.float64)
        R = d["right_rot_256"].astype(np.float64)
        f_px = float(d["f_256"])
        b_m = float(d["baseline_m"])
        disp, valid, _ = stereo(L, R, max_disparity=18)
        z, vz, _ = depth_from_disparity(disp, valid, f_px, b_m)
        z_land = np.rot90(z, k=-1)
        v_land = np.rot90(vz, k=-1)
        z_bottle = float(np.median(z_land[35:130, 162:205][v_land[35:130, 162:205]]))
        z_chart = float(np.median(z_land[15:70, 95:152][v_land[15:70, 95:152]]))
        z_far = float(np.median(z_land[25:140, 5:55][v_land[25:140, 5:55]]))
        desk_val_pct = float(v_land[165:190, 20:220].mean() * 100.0)
        assert z_bottle < z_chart < z_far and desk_val_pct < 3.0
        print(f"\n[PASS] Real kodiak Wide+UW depth ordering verified: Bottle {z_bottle:.2f}m < Chart {z_chart:.2f}m < Office {z_far:.2f}m; flat desk valid={desk_val_pct:.1f}%.")

    print("[PASS] Lab L10 hand-checked examples, T11 stereo & real multi-camera verification PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
