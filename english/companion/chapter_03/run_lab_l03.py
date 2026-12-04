#!/usr/bin/env python3
"""Lab L03 starter & diagnostic harness for real Android Camera2 RAW captures.

Works with either:
  - Route A: live captures produced by `python3 english/companion/chapter_03/capture_ch03.py --serial <SERIAL>`
  - Route B: the extracted Google Drive archive `ch03_p26_dataset.tar.gz` (or the lightweight
             real `p26` 256x256 RAW crop `ch03_raw_crop_256.npz` committed in `english/data/captures/ch03_p26/`)

Usage:
    python3 english/companion/chapter_03/run_lab_l03.py --data-dir english/data/captures/ch03_p26
"""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
ENG_DIR = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(ENG_DIR))
from companion.chapter_03.isp import demosaic, encode_srgb, process

STAGE_KEYS = ["normalized_mosaic", "camera_rgb", "balanced_rgb", "linear_output_rgb", "display_rgb"]


def mae(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(np.abs(np.asarray(a, float) - np.asarray(b, float))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ENG_DIR / "data" / "captures" / "ch03_p26",
        help="Directory containing ch03_raw_crop_256.npz (or full ch03_p26 captures)",
    )
    args = parser.parse_args()
    data_dir = args.data_dir.resolve()
    crop_npz = data_dir / "ch03_raw_crop_256.npz"
    if not crop_npz.is_file():
        raise FileNotFoundError(
            f"Missing {crop_npz}. Capture with capture_ch03.py + analyze_ch03.py or download ch03_p26_dataset.tar.gz."
        )

    pack = np.load(crop_npz)
    codes = pack["codes"]
    black = pack["black"].tolist()
    white = float(pack["white"])
    cfa = str(pack["cfa"])
    gains = tuple(float(x) for x in pack["wb_gains"])
    ccm = pack["ccm"]

    print("=== Lab L03 Real-Device Minimal ISP & Fault Diagnosis ===")
    print(f"Input: {crop_npz.name} ({codes.shape[0]}x{codes.shape[1]}, CFA={cfa}, black={black[0]}, white={white})")
    print(f"p26 Camera2 WB gains (R,G,B) = {[round(g, 4) for g in gains]}")

    # 1. Baseline interpretable ISP
    base = process(codes, black, white, cfa, gains=gains, matrix=ccm)
    print("\n[Baseline Stage Summary]")
    for k in STAGE_KEYS:
        arr = base[k]
        print(f"  {k:18s}: shape={str(arr.shape):14s} min={arr.min():+.5f} mean={arr.mean():+.5f} max={arr.max():+.5f}")
    print(f"  RAW saturated frac: {(~base['raw_valid']).mean()*100:.3f}% | CCM < 0 frac: {(base['linear_output_rgb']<0).mean()*100:.3f}% | CCM > 1 frac: {(base['linear_output_rgb']>1).mean()*100:.3f}%")

    # 2. Single-setting fault ablations & first-difference localization
    faults = {
        "wrong_black_128": process(codes, [128.0] * 4, white, cfa, gains=gains, matrix=ccm),
        "wrong_phase_RGGB": process(codes, black, white, "RGGB", gains=gains, matrix=ccm),
        "skip_wb_ccm": process(codes, black, white, cfa, gains=(1.0, 1.0, 1.0), matrix=np.eye(3)),
        "skip_srgb_gamma": {**base, "display_rgb": np.clip(base["linear_output_rgb"], 0.0, 1.0)},
    }
    print("\n[Single-Setting Fault Ablation: MAE vs. Baseline]")
    for name, res in faults.items():
        errs = {k: mae(res[k], base[k]) for k in STAGE_KEYS}
        first = next((k for k in STAGE_KEYS if errs[k] > 1e-9), "none")
        print(f"  {name:18s} | first_diff={first:17s} | linear_MAE={errs['linear_output_rgb']:.5f} | display_MAE={errs['display_rgb']:.5f}")

    # 3. Restoration verification
    restored = process(codes, black, white, cfa, gains=gains, matrix=ccm)
    assert mae(restored["display_rgb"], base["display_rgb"]) == 0.0
    print("\n[Restoration Check] Re-running baseline config reproduces display_rgb identically (MAE = 0.0): PASSED")

    # 4. Contract checks across all 4 CFA phases & sRGB knee 0.0031308
    for pat in ("RGGB", "BGGR", "GRBG", "GBRG"):
        rgb_const = np.zeros((16, 16, 3)) + [0.6, 0.35, 0.15]
        mos = np.array([rgb_const[r, c, "RGB".index(pat[(r % 2) * 2 + c % 2])] for r in range(16) for c in range(16)]).reshape(16, 16)
        assert np.max(np.abs(demosaic(mos, pat) - rgb_const)) < 1e-12
    knee = encode_srgb(np.array([0.0031308]))[0]
    assert abs(knee - 12.92 * 0.0031308) < 1e-7
    print("[Contract Checks] All 4 CFA phases exact on constant RGB + sRGB knee continuity: PASSED")


if __name__ == "__main__":
    main()
