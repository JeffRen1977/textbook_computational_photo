#!/usr/bin/env python3
"""Lab L04 real-device Autofocus search & VCM delay diagnosis harness.

Works with either:
  - Route A: live captures produced by `python3 english/companion/chapter_04/capture_ch04.py --serial <SERIAL>`
  - Route B: the extracted Google Drive archive `ch04_p26_dataset.tar.gz` (or the lightweight
             `af-sweep.csv` and `vcm-step-response.csv` committed in `english/data/captures/ch04_p26/`)

Usage:
    python3 english/companion/chapter_04/run_lab_l04.py --data-dir english/data/captures/ch04_p26
"""
import argparse
import csv
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
ENG_DIR = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(ENG_DIR))
from companion.chapter_04.autofocus import (
    coarse_to_fine,
    filter_settled_frames,
    full_scan,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ENG_DIR / "data" / "captures" / "ch04_p26",
        help="Directory containing af-sweep.csv and vcm-step-response.csv",
    )
    parser.add_argument("--sep-threshold", type=float, default=0.55, help="Weak-texture separability threshold")
    args = parser.parse_args()

    data_dir = args.data_dir.resolve()
    sweep_csv = data_dir / "af-sweep.csv"
    trace_csv = data_dir / "vcm-step-response.csv"
    if not sweep_csv.is_file() or not trace_csv.is_file():
        raise FileNotFoundError(f"Missing CSVs in {data_dir}. Run capture_ch04.py + analyze_ch04.py or extract Drive archive.")

    settled = list(csv.DictReader(sweep_csv.open()))
    all_rows = list(csv.DictReader(trace_csv.open()))
    pos = [float(r["actual_diopters"]) for r in settled]

    print("=== Lab L04 Real-Device CDAF Search & Timing Diagnosis (`p26`) ===")
    print(f"Settled sweep positions: {len(pos)} ({pos[0]:.2f} D -> {pos[-1]:.2f} D)")

    # 1. Compare Full Scan vs. Coarse-to-Fine across 3 real ROIs (dual-depth + weak texture)
    print("\n[1. Dual-Depth & Weak-Texture CDAF Search]")
    for roi, desc in [
        ("crosshair_raw", "Crosshair target (farther plane, RAW)"),
        ("fabric_raw", "Mid-frame fabric (closer plane, RAW)"),
        ("white_raw", "Uniform white patch (weak texture, RAW)"),
        ("crosshair_jpeg", "Crosshair target (HW-sharpened JPEG)"),
    ]:
        sc = [float(r[roi]) for r in settled]
        fs = full_scan(pos, sc, sep_threshold=args.sep_threshold)
        cf = coarse_to_fine(pos, sc, sep_threshold=args.sep_threshold)
        print(f"  {desc}:")
        print(f"    Full scan      : obs={fs['search_observations']:2d} | peak={fs['best_position']:.2f} D | vertex={fs['parabolic_vertex']:.2f} D | sep={fs['separability']:.3f} | state={fs['state']}")
        print(f"    Coarse-to-fine : obs={cf['search_observations']:2d} | peak={cf['best_position']:.2f} D | vertex={cf['parabolic_vertex']:.2f} D | sep={cf['separability']:.3f} | state={cf['state']}")

    # 2. Frame-attribution bug demonstration: using unsettled (LENS_STATE=1) frames as if settled
    unsettled = [r for r in all_rows if r["label"].startswith("4B_") and int(r["lens_state"]) == 1]
    bug_fs = full_scan([float(r["requested_diopters"]) for r in unsettled], [float(r["crosshair_raw"]) for r in unsettled], sep_threshold=args.sep_threshold)
    valid_only = filter_settled_frames([r for r in all_rows if r["label"].startswith("4B_")])
    print("\n[2. Settling Gate & Frame-Attribution Delay Audit]")
    print(f"  Total 4B frames={len([r for r in all_rows if r['label'].startswith('4B_')])} | Settled (LENS_STATE=0)={len(valid_only)} | Rejected MOVING (LENS_STATE=1)={len(unsettled)}")
    print(f"  Buggy attribution (ignoring LENS_STATE=1) shifts crosshair peak -> {bug_fs['best_position']:.2f} D (vertex {bug_fs['parabolic_vertex']:.2f} D) vs. true {full_scan(pos, [float(r['crosshair_raw']) for r in settled])['best_position']:.2f} D!")

    # 3. VCM step response (9.52 D -> 3.00 D)
    print("\n[3. Real VCM Step-Response Settling (9.52 D -> 3.00 D)]")
    for r in all_rows:
        if int(r["index"]) in (29, 30, 31, 32, 33):
            print(f"  F{int(r['index']):2d}: req={float(r['requested_diopters']):5.2f}D act={float(r['actual_diopters']):5.2f}D LENS_STATE={r['lens_state']} | crosshair={float(r['crosshair_raw']):.3f} fabric={float(r['fabric_raw']):.3f}")


if __name__ == "__main__":
    main()
