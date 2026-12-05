#!/usr/bin/env python3
"""Lab L05 real-device Auto Exposure & constrained closed-loop control harness.

Works with either:
  - Route A: live captures produced by `python3 english/companion/chapter_05/capture_ch05.py --serial <SERIAL>`
  - Route B: the extracted Google Drive archive `ch05_p26_dataset.tar.gz` (or the lightweight
             `ae-sweep.csv` committed in `english/data/captures/ch05_p26/`)

Usage:
    python3 english/companion/chapter_05/run_lab_l05.py --data-dir english/data/captures/ch05_p26
"""
import argparse
import csv
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
ENG_DIR = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(ENG_DIR))
from companion.chapter_05.ae_control import allocate_time_priority, simulate_ae_loop


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ENG_DIR / "data" / "captures" / "ch05_p26",
        help="Directory containing ae-sweep.csv",
    )
    args = parser.parse_args()
    data_dir = args.data_dir.resolve()
    sweep_csv = data_dir / "ae-sweep.csv"
    if not sweep_csv.is_file():
        raise FileNotFoundError(f"Missing {sweep_csv}. Run capture_ch05.py + analyze_ch05.py or extract Drive archive.")

    rows = list(csv.DictReader(sweep_csv.open()))
    by_lbl = {r["label"]: r for r in rows}

    print("=== Lab L05 Real-Device AE Metering, Allocation & Delayed Control (`p26`) ===")

    # 1. AE Lock & Frame Duration separation (Worked Example 5-13)
    r_auto = by_lbl["5A_auto_ae_baseline"]
    r_lock = [r for r in rows if r["label"] == "5A_ae_locked"][0]
    print("\n[1. Camera2 AE Lock & Frame Duration Verification]")
    print(f"  Auto baseline : exp={r_auto['exposure_ms']} ms, fd={r_auto['frame_duration_ms']} ms, ISO={r_auto['iso']}, AE_STATE={r_auto['ae_state']}, LOCK={r_auto['ae_lock']}, raw={r_auto['full_raw']}")
    print(f"  AE locked     : exp={r_lock['exposure_ms']} ms, fd={r_lock['frame_duration_ms']} ms, ISO={r_lock['iso']}, AE_STATE={r_lock['ae_state']}, LOCK={r_lock['ae_lock']}, raw={r_lock['full_raw']}")

    # 2. Linear RAW vs JPEG metering ratio (20 ms -> 40 ms) & Backlight clipping (150 ms vs 250 ms)
    r20, r40 = by_lbl["5B_iso100_020ms"], by_lbl["5B_iso100_040ms"]
    r150, r250 = by_lbl["5B_iso100_150ms"], by_lbl["5B_iso100_250ms"]
    raw_ratio = float(r40["full_raw"]) / float(r20["full_raw"])
    jpg_ratio = float(r40["full_jpeg"]) / float(r20["full_jpeg"])
    print("\n[2. Metering Domain Linearity (20 ms -> 40 ms @ ISO 100) & Backlight Clipping]")
    print(f"  2x exposure ratio: Linear RAW = {raw_ratio:.3f}x  vs.  HW-ISP JPEG = {jpg_ratio:.3f}x")
    print(f"  150 ms: dark={r150['dark_raw']} (near 0.18 target), white={r150['white_raw']} (sat={r150['white_sat_pct']}%), lamp_sat={r150['lamp_sat_pct']}%")
    print(f"  250 ms: dark={r250['dark_raw']} (below 0.40!),      white={r250['white_raw']} (sat={r250['white_sat_pct']}%), lamp_sat={r250['lamp_sat_pct']}%")

    # 3. Equal Exposure Product Allocation (4000 ms*ISO)
    print("\n[3. Time-Priority vs. Motion-Limit Allocation (E = 4000 ms*ISO)]")
    for lbl in ("5B_iso100_040ms", "5C_alloc_10ms_iso400", "5C_alloc_5ms_iso800"):
        r = by_lbl[lbl]
        print(f"  {lbl:22s}: exp={float(r['exposure_ms']):4.1f} ms | fd={float(r['frame_duration_ms']):4.1f} ms | ISO={int(r['iso']):3d} | raw={float(r['full_raw']):.4f} | jpg={float(r['full_jpeg']):.3f} | white_std={float(r['white_noise_std_dn']):.2f} DN")

    # 4. Closed-loop AE simulations driven by p26's real radiances
    rad_w = float(r40["white_raw"]) / 40.0
    rad_d = float(r40["dark_raw"]) / 40.0
    ratio = rad_w / rad_d
    seq_dark = [rad_w] * 8 + [rad_w / 4.0] * 32
    print("\n[4. Delayed Closed-Loop AE Dynamics (real p26 radiance, delay=2, Table 5-3)]")
    for label, res in [
        ("Smoothed beta=0.5 (actual base) ", simulate_ae_loop(seq_dark, target=0.18, beta=0.5, delay=2, highlight_ratio=1.0, init_product=3200.0)),
        ("Direct   beta=1.0 (actual base) ", simulate_ae_loop(seq_dark, target=0.18, beta=1.0, delay=2, highlight_ratio=1.0, init_product=3200.0)),
        ("Buggy    beta=0.5 (request base)", simulate_ae_loop(seq_dark, target=0.18, beta=0.5, delay=2, highlight_ratio=1.0, init_product=3200.0, request_base_bug=True)),
        ("Backlit  dark target=0.30 (free)", simulate_ae_loop([rad_d] * 40, target=0.30, beta=0.5, delay=2, highlight_ratio=ratio, init_product=4000.0)),
        ("Backlit  dark target=0.30 (cap) ", simulate_ae_loop([rad_d] * 40, target=0.30, beta=0.5, delay=2, highlight_ratio=ratio, init_product=4000.0, highlight_cap=True)),
    ]:
        m = res["metrics"]
        print(f"  {label}: first={str(m['first_entry_frame']):4s} confirm={str(m['confirm_frame']):4s} tail_err={m['tail5_mean_abs_rel_err']*100:5.2f}% overshoot={m['max_pos_rel_overshoot']*100:5.1f}% hi_clip={m['highlight_clip_fraction']*100:5.1f}%")

    # Quick allocation sanity check
    t_a, g_a, fl = allocate_time_priority(4000.0, t_bounds=(0.034, 10.0), g_bounds=(50.0, 1600.0))
    assert abs(t_a - 10.0) < 1e-9 and abs(g_a - 400.0) < 1e-9 and fl == "ok"
    print("\n[Allocation Check] Time-priority E=4000 under t_max=10 ms -> t=10.0 ms, ISO=400.0: PASSED")


if __name__ == "__main__":
    main()
