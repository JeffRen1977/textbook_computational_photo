#!/usr/bin/env python3
"""Offline & real-device Lab L14 verification runner for Chapter 14.

Verifies all Chapter 14 contracts on the Google Pixel 11 Pro XL (kodiak) paired
12-bit GBRG RAW + Teacher JPEG dataset (14A_primary) without requiring the ~319 MB
raw .raw16 / .jpg binaries (runs purely on lightweight CSVs, JSON summaries, and
ch14_kodiak_compact.npz).

Usage:
  PYTHONPATH=english python3 -m companion.chapter_14.run_lab_l14 \
      --data-dir english/data/captures/ch14_kodiak
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
import numpy as np

from companion.chapter_03.isp import encode_srgb
from companion.chapter_14.analyze_ch14 import (
    demosaic_gbrg,
    extract_l14_features,
    pack_gbrg,
    packed_mlp_loss_grad,
    pred_packed_lin,
    pred_packed_mlp,
    eval_rgb_metrics,
)


def run_lab(data_dir: Path) -> bool:
    summary = json.loads((data_dir / "ch14_summary.json").read_text())
    compact = np.load(data_dir / "ch14_kodiak_compact.npz")
    cmp_rows = list(csv.DictReader((data_dir / "ch14_model_comparison.csv").open()))
    con_rows = list(csv.DictReader((data_dir / "ch14_contract_and_transfer.csv").open()))

    checks: list[tuple[str, bool, str]] = []

    # 1. Analytical Worked Examples (14-1, 14-3, 14-4, 14-6, 14-7, 14-10, 14-13)
    ex1_srgb = encode_srgb(np.array([0.1, 0.2, 0.3]))
    ex1_ok = bool(np.all(ex1_srgb > np.array([0.3, 0.45, 0.55])))
    u_ok = abs((544 - 64) / (1024 - 64) - 0.5) < 1e-12 and abs((544 - 64) / 1024 - 0.46875) < 1e-12
    tgt_p = np.array([0.2, 0.4, 0.6]); pr_p = np.array([0.3, 0.4, 0.5])
    ex7_ok = abs(float(np.mean(np.abs(pr_p - tgt_p))) - 1.0 / 15.0) < 1e-12 and abs(float(np.mean((pr_p - tgt_p) ** 2)) - 1.0 / 150.0) < 1e-12
    mb = summary["memory_budget"]
    ex10_13_ok = (
        mb["hybrid45_weights_bytes"] == 180
        and mb["hybrid_total101_weights_bytes"] == 404
        and mb["packed_mlp1188_weights_bytes"] == 4752
        and abs(mb["output_3ch_f32_mb"] - 150.01) < 0.1
        and abs(mb["conv64ch_f32_mb"] - 3200.29) < 0.5
    )
    checks.append((
        "1. Analytical contracts (Ex. 14-1/4/6/7/10/13)",
        ex1_ok and u_ok and ex7_ok and ex10_13_ok,
        f"u=0.500 vs 0.46875, MAE=1/15 MSE=1/150, weights=180 B vs 12.5MP 3ch={mb['output_3ch_f32_mb']} MB / 64ch={mb['conv64ch_f32_mb']} MB",
    ))

    # 2. Real kodiak RAW contract & zero-saturation exposure linearity
    rc = summary["raw_contract"]
    shots = rc["shots"]
    lin_errs = [abs(v["ev_ratio_empirical"] - v["ev_ratio_meta"]) / v["ev_ratio_meta"] for v in shots.values()]
    raw_ok = (
        rc["cfa"] == "GBRG"
        and rc["width"] == 4080
        and rc["height"] == 3064
        and rc["clean_ref_saturated_fraction"] == 0.0
        and max(lin_errs) < 0.03
    )
    checks.append((
        "2. Real kodiak 12-bit GBRG RAW contract & EV linearity",
        raw_ok,
        f"4080x3064 GBRG, bl={rc['black_level']}, wl={rc['white_level']}, sat=0.0%, max EV linearity err={max(lin_errs)*100:.2f}%",
    ))

    # 3. Live ISO 3200 reconstruction on compact real RAW crops (Hybrid-45 & Full Packed-RAW MLP-1188)
    wb_rgb = compact["wb_rgb"]
    scale_lin = float(compact["scale_lin"][0])
    ev_3200 = float(compact["ev_3200"][0])
    W_hid = compact["W_hid"]
    W_base = compact["W_base"]
    W_pack_lin = compact["W_pack_lin"]
    mlp_full = {"W1": compact["mlp_W1"], "W2": compact["mlp_W2"]}
    mlp_frz = {"W1": compact["frz_W1"], "W2": compact["frz_W2"]}

    def run_B_local(cfa: np.ndarray, ev_r: float) -> np.ndarray:
        return (demosaic_gbrg(cfa.astype(np.float64)) * wb_rgb[None, None, :]) / (ev_r * scale_lin)

    tgt_chk = run_B_local(compact["clean_checker_edges"], 1.0)
    raw_chk_32 = compact["iso3200_checker_edges"].astype(np.float64)
    b_chk = run_B_local(raw_chk_32, ev_3200)
    hyb_chk = b_chk + extract_l14_features(b_chk, W_hid) @ W_base
    p4_chk = pack_gbrg(raw_chk_32, ev_3200, wb_rgb, scale_lin)
    plin_chk = pred_packed_lin(p4_chk, W_pack_lin)
    pmlp_chk = pred_packed_mlp(p4_chk, mlp_full)
    pfrz_chk = pred_packed_mlp(p4_chk, mlp_frz)

    p_b = eval_rgb_metrics(b_chk, tgt_chk)["psnr_db"]
    p_h = eval_rgb_metrics(hyb_chk, tgt_chk)["psnr_db"]
    p_l = eval_rgb_metrics(plin_chk, tgt_chk)["psnr_db"]
    p_m = eval_rgb_metrics(pmlp_chk, tgt_chk)["psnr_db"]
    p_f = eval_rgb_metrics(pfrz_chk, tgt_chk)["psnr_db"]
    iso_ok = (p_h > p_b + 5.5) and (p_m > p_b + 8.0) and (p_m > p_l + 0.5) and (p_m > p_f + 5.0)
    checks.append((
        "3. Live ISO 3200 RAW->RGB: Trad B vs Hybrid-45 vs Packed MLP-1188",
        iso_ok,
        f"checker_edges: B={p_b:.2f} -> Hybrid45={p_h:.2f} -> PackLin37={p_l:.2f} -> PackMLP={p_m:.2f} dB (FrozenW1={p_f:.2f})",
    ))

    # 4. L14-RAW validation selection & Frozen-W1 ablation
    tr_full = summary["training"]["packed_mlp_full"]
    tr_frz = summary["training"]["packed_mlp_frozen"]
    frz_ok = (
        tr_full["feature_weight_change_l2"] > 1.0
        and tr_frz["feature_weight_change_l2"] == 0.0
        and tr_full["val_mse"] < 0.3 * tr_frz["val_mse"]
    )
    checks.append((
        "4. L14-RAW validation selection & Frozen-W1 feature-learning proof",
        frz_ok,
        f"Full ep={tr_full['selected_epoch']} val_mse={tr_full['val_mse']:.6f} ||dW1||={tr_full['feature_weight_change_l2']:.3f} vs Frozen val_mse={tr_frz['val_mse']:.6f}",
    ))

    # 5. Two independent Hybrid-45 ablations (Sec. 14.5.2 & Ex. 14-11)
    def g_cmp(shot: str, roi: str, meth: str) -> float:
        for r in cmp_rows:
            if r["eval_shot"] == shot and r["roi"] == roi and r["method"] == meth:
                return float(r["psnr_db"])
        raise KeyError((shot, roi, meth))

    rois = ["color_patches", "neutral_gray", "checker_edges", "woven_fabric"]
    noaug_drops = [g_cmp("14A_noisy_iso3200", r, "hybrid_base") - g_cmp("14A_noisy_iso3200", r, "hybrid_no_aug") for r in rois]
    noedge_diffs = [abs(g_cmp("14A_noisy_iso3200", r, "hybrid_base") - g_cmp("14A_noisy_iso3200", r, "hybrid_no_edge")) for r in rois]
    ab_ok = min(noaug_drops) > 1.0 and max(noedge_diffs) < 0.3
    checks.append((
        "5. Two independent Hybrid-45 ablations on ISO 3200 (Ex. 14-11)",
        ab_ok,
        f"No-Exp-Aug drop range: {min(noaug_drops):.2f}..{max(noaug_drops):.2f} dB | No-Edge-Loss max |delta|={max(noedge_diffs):.2f} dB",
    ))

    # 6. Live RAW contract failures (+1 px phase shift, black=0) & cross-illumination audit
    c_by = {r["case_id"]: r for r in con_rows}
    # Also verify live +1 px shift on compact exp0p7_color_pad
    ev_07 = float(compact["ev_0p7"][0])
    tgt_col = run_B_local(compact["clean_color_patches"], 1.0)
    raw_pad = compact["exp0p7_color_pad"].astype(np.float64)
    p_match_live = eval_rgb_metrics(pred_packed_mlp(pack_gbrg(raw_pad[:, :128], ev_07, wb_rgb, scale_lin), mlp_full), tgt_col)["psnr_db"]
    p_phase_live = eval_rgb_metrics(pred_packed_mlp(pack_gbrg(raw_pad[:, 1:129], ev_07, wb_rgb, scale_lin), mlp_full), tgt_col)["psnr_db"]
    con_ok = (
        p_match_live > 34.0
        and (p_match_live - p_phase_live) > 15.0
        and float(c_by["wrong_black_level"]["psnr_db"]) < 10.0
        and float(c_by["new_illum_no_meta"]["psnr_db"]) < 19.0
        and float(c_by["new_illum_with_meta"]["psnr_db"]) > 32.0
    )
    checks.append((
        "6. RAW contract violations (+1px phase, b=0) & cross-illumination (Ex. 14-3/4/12)",
        con_ok,
        f"live match={p_match_live:.1f} vs +1px={p_phase_live:.1f} dB | b=0={c_by['wrong_black_level']['psnr_db']} dB | new_light meta={c_by['new_illum_with_meta']['psnr_db']} vs no_meta={c_by['new_illum_no_meta']['psnr_db']} dB",
    ))

    # 7. Target domain comparison (Linear RAW vs Standard sRGB vs Phone Teacher ISP JPEG)
    gt = summary["gray_tone_comparison"]
    mid = [g for g in gt if g["patch"] == "middle"][0]
    wht = [g for g in gt if g["patch"] == "white"][0]
    tone_ok = (
        mid["standard_srgb_from_lin"] > mid["linear_rgb_mean"] + 0.15
        and abs(mid["phone_teacher_jpeg_mean"] - mid["standard_srgb_from_lin"]) > 0.15
        and wht["phone_teacher_jpeg_mean"] > wht["linear_rgb_mean"] + 0.20
    )
    checks.append((
        "7. Supervision target domain audit: Linear RAW vs. Teacher ISP JPEG (Ex. 14-1)",
        tone_ok,
        f"middle gray: linear={mid['linear_rgb_mean']:.3f}, std_sRGB={mid['standard_srgb_from_lin']:.3f}, Teacher_JPEG={mid['phone_teacher_jpeg_mean']:.3f} (LSC+S-curve)",
    ))

    # 8. Finite-difference backpropagation check on Packed-RAW MLP (W1 & W2)
    rng = np.random.default_rng(1414)
    x_fd = rng.normal(size=(8, 37)); x_fd[:, -1] = 1.0
    b_fd = rng.normal(size=(8, 12))
    y_fd = rng.normal(size=(8, 12))
    m_fd = {"W1": rng.normal(0, 0.1, (37, 8)), "W2": rng.normal(0, 0.1, (9, 12))}
    _, grads = packed_mlp_loss_grad(x_fd, b_fd, y_fd, m_fd)
    eps = 1e-6
    max_err = 0.0
    for key in ("W1", "W2"):
        for ri in range(3):
            for ci in range(3):
                orig = m_fd[key][ri, ci]
                m_fd[key][ri, ci] = orig + eps
                lp, _ = packed_mlp_loss_grad(x_fd, b_fd, y_fd, m_fd)
                m_fd[key][ri, ci] = orig - eps
                lm, _ = packed_mlp_loss_grad(x_fd, b_fd, y_fd, m_fd)
                m_fd[key][ri, ci] = orig
                max_err = max(max_err, abs((lp - lm) / (2 * eps) - grads[key][ri, ci]))
    fd_ok = max_err < 1e-8
    checks.append((
        "8. Packed-RAW MLP two-layer backpropagation finite-difference check",
        fd_ok,
        f"max |grad_analytic - grad_fd| across W1 & W2 = {max_err:.2e}",
    ))

    all_ok = True
    print("\n=== Lab L14 Verification Summary (kodiak real-device + L14-RAW offline) ===")
    for title, ok, detail in checks:
        tag = "[PASS]" if ok else "[FAIL]"
        all_ok = all_ok and ok
        print(f"  {tag} {title}\n         {detail}")
    print(f"\nOverall Lab L14 status: {'ALL PASS' if all_ok else 'FAILED'} ({sum(1 for _, ok, _ in checks if ok)}/{len(checks)})")
    return all_ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Run offline Lab L14 verification on kodiak dataset.")
    parser.add_argument("--data-dir", type=Path, default=Path("english/data/captures/ch14_kodiak"))
    args = parser.parse_args()
    return 0 if run_lab(args.data_dir) else 1


if __name__ == "__main__":
    sys.exit(main())
