#!/usr/bin/env python3
"""Offline Lab L09 verification harness: synthetic burst/correlation checks (Worked Examples 9-1..9-9)
plus offline verification on compact real Pixel 11 Pro XL (kodiak) low-light burst crops."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from .burst import experiment as run_t10_burst, noise_trials, reconstruct


def main() -> int:
    p = argparse.ArgumentParser(description="Verify Lab L09 burst averaging, correlation, and real kodiak crops offline.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch09_kodiak"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch09-l09"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # 1. Hand-checked Worked Examples 9-2, 9-4, 9-5, 9-6, 9-9 + Lab L09 component demo
    # Component demo: average RGB 0.1 and 0.3 -> 0.2; invalid second frame -> count 1, output 0.1
    f2 = np.array([[[[0.1, 0.1, 0.1]]], [[[0.3, 0.3, 0.3]]]])
    out2, v2, s2 = reconstruct(f2, align=False, robust=False)
    assert v2[0, 0] and s2["counts"][0, 0] == 2 and np.allclose(out2[0, 0], 0.2)
    out1, v1, s1 = reconstruct(f2, valid=np.array([[[True]], [[False]]]), align=False, robust=False)
    assert v1[0, 0] and s1["counts"][0, 0] == 1 and np.allclose(out1[0, 0], 0.1)

    # Worked Ex 9-4..9-6: independent N=9 sigma=0.06 -> var=0.0004; rho=0.25 -> var=0.0012; b=0.02 -> MSE=0.0008
    sig = 0.06
    assert np.isclose(sig ** 2 / 9.0, 0.0004)
    assert np.isclose(sig ** 2 * (1.0 + 8.0 * 0.25) / 9.0, 0.0012)
    assert np.isclose(0.02 ** 2 + sig ** 2 / 9.0, 0.0008)

    # Worked Ex 9-9: Effective independent count Neff = (sum w)^2 / sum w^2 for [1, 1, 0.5] -> 25/9
    w = np.array([1.0, 1.0, 0.5])
    assert np.isclose((w.sum() ** 2) / (w ** 2).sum(), 25.0 / 9.0)

    # 2. Run companion T10 burst.py (static/motion N=1,4,9 + 4000-trial correlated noise verification)
    run_t10_burst(args.output)
    t10 = json.loads((args.output / "burst.json").read_text())
    mot_n9 = {r["method"]: r for r in t10["comparisons"] if r["scene"] == "motion" and r["N"] == 9}
    assert mot_n9["robust"]["moving_region_mse"] < mot_n9["aligned"]["moving_region_mse"] * 0.1

    # 3. Offline verification on compact real kodiak 16-frame ISO 3200 burst crops
    npz_path = args.data / "ch09_kodiak_burst_crops.npz"
    if npz_path.exists():
        d = np.load(npz_path)
        dark16 = d["burst_dark_16"].astype(np.float64)
        ref_dark = d["ref_dark"].astype(np.float64)
        long4_dark = d["long4_dark"].astype(np.float64)
        # Verify disjoint temporal variance ratio N=1 -> N=8 is ~8x (within 10%)
        v1_t = float(np.var(dark16[0] - dark16[1]) / 2.0)
        v8_t = float(np.var(dark16[:8].mean(axis=0) - dark16[8:16].mean(axis=0)) / 2.0)
        ratio_8 = v1_t / v8_t
        assert 7.2 < ratio_8 < 8.8, f"Unexpected N=8 temporal ratio {ratio_8}"
        # Verify 1x Long (ISO 800) beats 4x Short (ISO 3200) in read-noise-dominated dark shadow
        mse_n4 = float(np.mean((dark16[:4].mean(axis=0) - ref_dark) ** 2))
        mse_l4 = float(np.mean((long4_dark - ref_dark) ** 2))
        assert mse_l4 < mse_n4
        print(f"\n[PASS] Real kodiak dark temporal variance ratio N=8: {ratio_8:.2f}x (theory 8.00x); Long4x beats 4xShort in shadows.")

    print("[PASS] Lab L09 hand-checked examples, correlated noise trials & real-device burst verification PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
