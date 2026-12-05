#!/usr/bin/env python3
"""Offline & real-device Lab L13 verification runner for Chapter 13.

Verifies all Chapter 13 contracts on the Google Pixel 11 Pro XL (kodiak) dataset
(13A linear RAW + Wide/Tele optical pair, 13B handheld sub-pixel burst) without
requiring the ~215 MB raw .raw16 / I420 .bin files (runs purely on lightweight
CSVs, JSON summaries, and ch13_kodiak_compact.npz).

Usage:
  PYTHONPATH=english python3 -m companion.chapter_13.run_lab_l13 \
      --data-dir english/data/captures/ch13_kodiak
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile
import numpy as np

from companion.chapter_13.sr import degrade, patches, targets, assemble, fit_linear, bilinear, experiment as run_t14_experiment
from companion.chapter_14.learning import forward, loss_grad, initialize
from companion.chapter_13.analyze_ch13 import keys_bicubic_2x, interior_metrics


def run_lab(data_dir: Path) -> bool:
    summary = json.loads((data_dir / "ch13_summary.json").read_text())
    compact = np.load(data_dir / "ch13_kodiak_compact.npz")
    si_rows = list(csv.DictReader((data_dir / "ch13_single_image_sr.csv").open()))
    mf_rows = list(csv.DictReader((data_dir / "ch13_multiframe_sr.csv").open()))

    checks: list[tuple[str, bool, str]] = []

    # 1. Analytical Worked Examples (13-1, 13-2, 13-3, 13-7, 13-12, 13-13)
    s1 = np.array([0.0, 1.0, 0.0, 1.0])
    s2 = np.array([0.5, 0.5, 0.5, 0.5])
    s3 = np.array([0.2, 0.8, 0.8, 0.2])
    ex1_ok = np.allclose(s1.reshape(2, 2).mean(1), [0.5, 0.5]) and np.allclose(s2.reshape(2, 2).mean(1), [0.5, 0.5]) and np.allclose(s3.reshape(2, 2).mean(1), [0.5, 0.5])
    sig = np.array([0.0, 0.0, 1.0, 1.0, 0.0, 0.0])
    ex2_ok = np.allclose(sig.reshape(3, 2).mean(1), [0.0, 1.0, 0.0]) and np.allclose(sig[1:5].reshape(2, 2).mean(1), [0.5, 0.5])
    ex3_err = float(np.max(np.abs(keys_bicubic_2x(np.full((12, 12), 0.4)) - 0.4)))
    ex7_arr = assemble(np.array([[0.1, 0.2, 0.3, 0.4]]), (1, 1))
    ex7_ok = np.allclose(ex7_arr, [[0.1, 0.2], [0.3, 0.4]])
    cb = summary["compute_budget"]
    ex12_13_ok = (
        abs(cb["input_rgb_f32_mib"] - 10.546875) < 1e-5
        and abs(cb["output_rgb_f32_mib"] - 42.1875) < 1e-5
        and cb["linear40_total_macs"] == 33177600
        and cb["scale4x_linear_total_macs"] == 132710400
    )
    checks.append((
        "1. Analytical contracts (Ex. 13-1/2/3/7/12/13)",
        bool(ex1_ok and ex2_ok and ex3_err < 1e-12 and ex7_ok and ex12_13_ok),
        f"const_err={ex3_err:.1e}, mem={cb['input_rgb_f32_mib']:.2f}->{cb['output_rgb_f32_mib']:.2f} MiB, MACs={cb['linear40_total_macs']:,} (4x={cb['scale4x_linear_total_macs']:,})",
    ))

    # 2. Live single-image 2x SR on real kodiak linear-RAW test ROIs (matched blur p00)
    W_lin = compact["W_lin"]
    mlp = {"W1": compact["mlp_W1"], "W2": compact["mlp_W2"]}
    text_hr = compact["text_hr"].astype(np.float64)
    tex_hr = compact["texture_hr"].astype(np.float64)
    flat_hr = compact["flat_hr"].astype(np.float64)

    lr_t = degrade(text_hr, (0, 0), True)
    lr_x = degrade(tex_hr, (0, 0), True)
    _, p_bic_t, _ = interior_metrics(keys_bicubic_2x(lr_t), text_hr)
    _, p_lin_t, _ = interior_metrics(assemble(patches(lr_t) @ W_lin, lr_t.shape), text_hr)
    _, p_mlp_t, _ = interior_metrics(assemble(forward(patches(lr_t), mlp)[0], lr_t.shape), text_hr)
    _, p_bic_x, _ = interior_metrics(keys_bicubic_2x(lr_x), tex_hr)
    _, p_lin_x, _ = interior_metrics(assemble(patches(lr_x) @ W_lin, lr_x.shape), tex_hr)
    in_domain_ok = (p_lin_t > p_bic_t + 0.8) and (p_lin_x > p_bic_x + 2.0) and (abs(p_mlp_t - p_lin_t) < 0.3)
    checks.append((
        "2. Real kodiak Linear-RAW in-domain 2x SR (sr.py & learning.py)",
        in_domain_ok,
        f"text: bic={p_bic_t:.2f} lin40={p_lin_t:.2f} mlp={p_mlp_t:.2f} dB | fabric: bic={p_bic_x:.2f} lin40={p_lin_x:.2f} dB (+{p_lin_x-p_bic_x:.2f})",
    ))

    # 3. Single-factor degradation mismatch (wrong phase p11 & no-blur alias, Ex. 13-2 & Sec. 13.6.1)
    lr_t_p11 = degrade(text_hr, (1, 1), True)
    _, p_near_p11, _ = interior_metrics(np.repeat(np.repeat(lr_t_p11, 2, 0), 2, 1), text_hr)
    _, p_lin_p11, _ = interior_metrics(assemble(patches(lr_t_p11) @ W_lin, lr_t_p11.shape), text_hr)
    lr_t_nb = degrade(text_hr, (0, 0), False)
    _, p_bic_nb, _ = interior_metrics(keys_bicubic_2x(lr_t_nb), text_hr)
    _, p_lin_nb, _ = interior_metrics(assemble(patches(lr_t_nb) @ W_lin, lr_t_nb.shape), text_hr)
    lr_f_nb = degrade(flat_hr, (0, 0), False)
    _, _, oor_lin_nb = interior_metrics(assemble(patches(lr_f_nb) @ W_lin, lr_f_nb.shape), flat_hr)
    mismatch_ok = (p_lin_p11 < p_lin_t - 5.0) and (p_lin_p11 < p_near_p11) and (p_lin_nb < p_bic_nb - 3.5) and (oor_lin_nb >= 50)
    checks.append((
        "3. Single-factor phase & blur mismatch + OOR overshoot (Ex. 13-2/Sec. 13.6.1)",
        mismatch_ok,
        f"p11: lin40={p_lin_p11:.2f} (< nearest {p_near_p11:.2f}) | no_blur: lin40={p_lin_nb:.2f} (< bic {p_bic_nb:.2f}), flat OOR={oor_lin_nb}",
    ))

    # 4. Cross-domain Linear-RAW vs ISP sRGB JPEG transfer
    W_jpg = compact["W_lin_jpg"]
    tex_j = compact["texture_jpg"].astype(np.float64)
    lr_tj = degrade(tex_j, (0, 0), True)
    _, p_bil_j, _ = interior_metrics(bilinear(lr_tj), tex_j)
    _, p_raw_j, _ = interior_metrics(assemble(patches(lr_tj) @ W_lin, lr_tj.shape), tex_j)
    _, p_jpg_j, _ = interior_metrics(assemble(patches(lr_tj) @ W_jpg, lr_tj.shape), tex_j)
    cross_ok = p_jpg_j > p_raw_j > p_bil_j
    checks.append((
        "4. Cross-domain Linear-RAW vs. ISP sRGB JPEG transfer (fine texture)",
        cross_ok,
        f"bilinear={p_bil_j:.2f} < RAW-trained={p_raw_j:.2f} < JPEG-trained={p_jpg_j:.2f} dB",
    ))

    # 5. Simultaneous Wide + Telephoto optical reference caveat (Sec. 13.1.4)
    wt = summary["wide_tele_13a"]
    wt_ok = wt["optical_mag_ratio"] > 2.5 and wt["exp_ratio"] > 2.5 and wt["timestamp_skew_ms"] > 5.0
    checks.append((
        "5. Optical high-res caveat: simultaneous Wide+Tele exposure & sync skew",
        wt_ok,
        f"mag={wt['optical_mag_ratio']}x, exp={wt['wide_exp_ms']} vs {wt['tele_exp_ms']} ms ({wt['exp_ratio']}x), skew={wt['timestamp_skew_ms']} ms",
    ))

    # 6. 13B Handheld Multi-Frame Sub-Pixel SR (Ex. 13-5 & Transfer)
    pt_bil = [float(r["blind_psnr_db"]) for r in mf_rows if r["degradation"] == "point_sampled_alias" and r["method"] == "single_bilinear"][0]
    pt_mf4_b = [float(r["blind_psnr_db"]) for r in mf_rows if r["degradation"] == "point_sampled_alias" and r["method"] == "multiframe_splat" and int(r["N_frames"]) == 4][0]
    pt_mf4_o = [float(r["oracle_psnr_db"]) for r in mf_rows if r["degradation"] == "point_sampled_alias" and r["method"] == "multiframe_splat" and int(r["N_frames"]) == 4][0]
    bl_bil = [float(r["blind_psnr_db"]) for r in mf_rows if r["degradation"] == "blurred_box3" and r["method"] == "single_bilinear"][0]
    bl_mf4_b = [float(r["blind_psnr_db"]) for r in mf_rows if r["degradation"] == "blurred_box3" and r["method"] == "multiframe_splat" and int(r["N_frames"]) == 4][0]
    quads = int([r["quadrants"] for r in mf_rows if r["degradation"] == "point_sampled_alias" and int(r["N_frames"]) == 16][0])
    mf_ok = (quads == 4) and (pt_mf4_b > pt_bil + 2.5) and (pt_mf4_o > pt_mf4_b + 1.5) and ((bl_mf4_b - bl_bil) < 1.0)
    checks.append((
        "6. 13B real handheld multi-frame SR & pre-blur transfer (Ex. 13-5)",
        mf_ok,
        f"quads={quads}/4 | point: +{pt_mf4_b-pt_bil:.2f} dB blind / +{pt_mf4_o-pt_bil:.2f} dB oracle | pre-blur: +{bl_mf4_b-bl_bil:.2f} dB",
    ))

    # 7. Video SR temporal consistency & frozen-cheat detection (Ex. 13-9 & 13-10)
    t_by = {r["method"]: r for r in summary["temporal_consistency"]}
    vid_ok = (
        t_by["centered_5f_67ms"]["mean_psnr_db"] > t_by["causal_4f_0ms"]["mean_psnr_db"] > t_by["single_bilinear"]["mean_psnr_db"]
        and t_by["centered_5f_67ms"]["mc_flicker_rmse"] < t_by["single_bilinear"]["mc_flicker_rmse"]
        and t_by["frozen_cheat"]["raw_frame_diff_rmse"] == 0.0
        and t_by["frozen_cheat"]["mean_psnr_db"] < t_by["single_bilinear"]["mean_psnr_db"] - 4.0
    )
    checks.append((
        "7. 13B video SR quality vs. MC flicker, lookahead & frozen cheat (Ex. 13-9/10)",
        vid_ok,
        f"centered(66.7ms)={t_by['centered_5f_67ms']['mean_psnr_db']:.2f}dB (flk={t_by['centered_5f_67ms']['mc_flicker_rmse']:.4f}) > single={t_by['single_bilinear']['mean_psnr_db']:.2f}dB | cheat={t_by['frozen_cheat']['mean_psnr_db']:.2f}dB",
    ))

    # 8. Companion T14 (sr.py) regression + T15 (learning.py) finite-difference gradient check
    with tempfile.TemporaryDirectory() as tmp:
        out_p = Path(tmp) / "t14"
        run_t14_experiment(out_p)
        t14 = json.loads((out_p / "sr.json").read_text())
    rng = np.random.default_rng(1313)
    x_fd = rng.normal(size=(8, 10)); x_fd[:, -1] = 1.0
    y_fd = rng.normal(size=(8, 4))
    m_fd = initialize(seed=1505, hidden=8)
    _, grads = loss_grad(x_fd, y_fd, m_fd)
    eps = 1e-6
    max_fd_err = 0.0
    for key in ("W1", "W2"):
        for r_i in range(min(3, m_fd[key].shape[0])):
            for c_i in range(min(3, m_fd[key].shape[1])):
                orig = m_fd[key][r_i, c_i]
                m_fd[key][r_i, c_i] = orig + eps
                lp, _ = loss_grad(x_fd, y_fd, m_fd)
                m_fd[key][r_i, c_i] = orig - eps
                lm, _ = loss_grad(x_fd, y_fd, m_fd)
                m_fd[key][r_i, c_i] = orig
                fd = (lp - lm) / (2 * eps)
                max_fd_err = max(max_fd_err, abs(fd - grads[key][r_i, c_i]))
    reg_ok = len(t14["rows"]) == 45 and max_fd_err < 1e-7
    checks.append((
        "8. Companion sr.py T14 regression & learning.py T15 finite-diff backprop",
        reg_ok,
        f"T14 rows={len(t14['rows'])}, max backprop finite-diff err={max_fd_err:.2e}",
    ))

    all_ok = True
    print("\n=== Lab L13 Verification Summary (kodiak real-device + T14/T15 offline) ===")
    for title, ok, detail in checks:
        tag = "[PASS]" if ok else "[FAIL]"
        all_ok = all_ok and ok
        print(f"  {tag} {title}\n         {detail}")
    print(f"\nOverall Lab L13 status: {'ALL PASS' if all_ok else 'FAILED'} ({sum(1 for _, ok, _ in checks if ok)}/{len(checks)})")
    return all_ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Run offline Lab L13 verification on kodiak dataset.")
    parser.add_argument("--data-dir", type=Path, default=Path("english/data/captures/ch13_kodiak"))
    args = parser.parse_args()
    return 0 if run_lab(args.data_dir) else 1


if __name__ == "__main__":
    sys.exit(main())
