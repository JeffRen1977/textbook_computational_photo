#!/usr/bin/env python3
"""Analyze Chapter 04 real-device AF sweep & VCM step response from p26 and generate figures, CSVs, and CH04_REPORT.md."""
from __future__ import annotations
import csv
import json
import os
from pathlib import Path
import sys
import numpy as np
from PIL import Image

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SCRIPT_DIR = Path(__file__).resolve().parent
ENG_DIR = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(ENG_DIR))
sys.path.insert(0, str(SCRIPT_DIR.parent / "common"))
from companion.chapter_04.autofocus import focus_score, full_scan, coarse_to_fine
from capture_common import write_sha256_manifest

BLACK = 64.0
WHITE = 1023.0
W_SPAN = WHITE - BLACK

# Half-res (1536x2048) linear Gb ROIs matching distinct depth planes & weak-texture target
RAW_ROIS = {
    "crosshair": (100, 420, 300, 750),   # printed crosshair & text (farther plane)
    "fabric":    (620, 860, 700, 1100),  # woven fabric mid-frame (closer plane)
    "reflect":   (1000, 1300, 300, 750), # lower target reflection
    "white":     (150, 270, 1390, 1590), # uniform white paper (weak texture)
}

# Matching ROIs in 3840x2160 hardware-sharpened JPEG (16:9 center crop of 4:3 RAW)
JPEG_ROIS = {
    "crosshair": (40, 460, 620, 1450),
    "fabric":    (850, 1300, 1350, 2150),
    "white":     (60, 220, 2600, 2960),
}


def load_raw_gb(data_dir: Path, frame_rec: dict) -> np.ndarray:
    meta = frame_rec["files"]["raw_meta"]
    w, h, stride = int(meta["width"]), int(meta["height"]), int(meta["row_stride"])
    raw = np.fromfile(data_dir / frame_rec["files"]["raw16"], dtype=np.uint8)[: h * stride].reshape(h, stride)[:, : w * 2].view(np.uint16).reshape(h, w)
    return (raw[0::2, 1::2].astype(np.float64) - BLACK) / W_SPAN


def load_jpeg_luma(data_dir: Path, frame_rec: dict) -> np.ndarray:
    im = np.asarray(Image.open(data_dir / frame_rec["files"]["jpeg"]), dtype=np.float64) / 255.0
    return 0.299 * im[:, :, 0] + 0.587 * im[:, :, 1] + 0.114 * im[:, :, 2]


def analyze(data_dir: Path, fig_out_dir: Path | None = None) -> dict:
    ledger = json.loads((data_dir / "capture_ledger.json").read_text())
    frames = ledger["frames"]
    t0_ns = frames[0]["actual"]["SENSOR_TIMESTAMP_ns"]
    auto_af_d = float(ledger.get("baseline_auto_focus_diopters") or frames[0]["actual"]["LENS_FOCUS_DISTANCE"])

    all_trace = []
    for f in frames:
        a = f["actual"]
        gb = load_raw_gb(data_dir, f)
        jl = load_jpeg_luma(data_dir, f)
        rec = {
            "index": f["index"],
            "label": f["label"],
            "requested_diopters": round(float(f["requested"].get("focus_diopters", -1.0)), 3),
            "actual_diopters": round(float(a.get("LENS_FOCUS_DISTANCE", -1.0)), 4),
            "lens_state": int(a.get("LENS_STATE", -1)),
            "af_state": int(a.get("CONTROL_AF_STATE", -1)),
            "dt_ms": round((a["SENSOR_TIMESTAMP_ns"] - t0_ns) / 1e6, 1),
            "crosshair_raw": round(focus_score(gb[100:420, 300:750]) * 1e4, 5),
            "fabric_raw": round(focus_score(gb[620:860, 700:1100]) * 1e4, 5),
            "reflect_raw": round(focus_score(gb[1000:1300, 300:750]) * 1e4, 5),
            "white_raw": round(focus_score(gb[150:270, 1390:1590]) * 1e4, 5),
            "crosshair_jpeg": round(focus_score(jl[40:460, 620:1450]) * 1e4, 5),
            "fabric_jpeg": round(focus_score(jl[850:1300, 1350:2150]) * 1e4, 5),
            "white_jpeg": round(focus_score(jl[60:220, 2600:2960]) * 1e4, 5),
        }
        all_trace.append(rec)

    # Settled sweep frames (4B_*, LENS_STATE == 0)
    sweep_settled = [r for r in all_trace if r["label"].startswith("4B_") and r["lens_state"] == 0]
    sweep_unsettled = [r for r in all_trace if r["label"].startswith("4B_") and r["lens_state"] != 0]
    step_rows = [r for r in all_trace if r["index"] >= 29]  # frame 29 (settled 9.5D) + 4C step jumps

    with (data_dir / "af-sweep.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sweep_settled[0].keys()))
        w.writeheader()
        w.writerows(sweep_settled)

    with (data_dir / "vcm-step-response.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_trace[0].keys()))
        w.writeheader()
        w.writerows(all_trace)

    # Run CDAF search algorithms on settled real sweep
    pos = [r["actual_diopters"] for r in sweep_settled]
    search_results = {}
    for roi_key in ("crosshair_raw", "fabric_raw", "white_raw", "crosshair_jpeg"):
        sc = [r[roi_key] for r in sweep_settled]
        search_results[roi_key] = {
            "full_scan": full_scan(pos, sc, sep_threshold=0.55),
            "coarse_to_fine": coarse_to_fine(pos, sc, sep_threshold=0.55),
        }

    # Check what happens if a buggy controller attributes unsettled (LENS_STATE=1) frame 1 to requested diopter!
    req_pos_bug = [r["requested_diopters"] for r in sweep_unsettled]
    bug_cross = full_scan(req_pos_bug, [r["crosshair_raw"] for r in sweep_unsettled], sep_threshold=0.55)
    bug_fab = full_scan(req_pos_bug, [r["fabric_raw"] for r in sweep_unsettled], sep_threshold=0.55)

    # Plot Figure 4-4: Real p26 CDAF Curves (Dual-Depth + Weak Texture + Coarse-to-Fine) & VCM Step Settling
    plt.rcParams.update({"font.size": 9.2, "axes.edgecolor": "#334E68", "axes.linewidth": 0.9})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.4), dpi=200)

    c_raw = np.array([r["crosshair_raw"] for r in sweep_settled])
    f_raw = np.array([r["fabric_raw"] for r in sweep_settled])
    w_raw = np.array([r["white_raw"] for r in sweep_settled])
    c_jpg = np.array([r["crosshair_jpeg"] for r in sweep_settled])
    pos_arr = np.array(pos)

    ax1.plot(pos_arr, c_raw / c_raw.max(), "o-", color="#1B6CA8", lw=2.1, ms=5.5,
             label=f"Crosshair ROI — RAW (peak {search_results['crosshair_raw']['full_scan']['best_position']:.2f} D, vertex {search_results['crosshair_raw']['full_scan']['parabolic_vertex']:.2f} D)")
    ax1.plot(pos_arr, f_raw / f_raw.max(), "s-", color="#D97706", lw=2.1, ms=5.5,
             label=f"Fabric ROI — RAW (peak {search_results['fabric_raw']['full_scan']['best_position']:.2f} D, vertex {search_results['fabric_raw']['full_scan']['parabolic_vertex']:.2f} D)")
    ax1.plot(pos_arr, w_raw / c_raw.max(), "^:", color="#64748B", lw=1.7, ms=5.0,
             label="White patch ROI — RAW (weak texture, scaled to crosshair)")
    ax1.plot(pos_arr, c_jpg / c_jpg.max(), "--", color="#2B7A78", lw=1.5, alpha=0.85,
             label=f"Crosshair ROI — HW-sharpened JPEG (peak {search_results['crosshair_jpeg']['full_scan']['best_position']:.2f} D)")
    ax1.axvline(auto_af_d, color="#C53030", ls="-.", lw=1.4, label=f"p26 Auto-AF lock ({auto_af_d:.2f} D, favors fabric)")
    ax1.set_xlabel("Returned LENS_FOCUS_DISTANCE (diopters, 1/m)")
    ax1.set_ylabel("Normalized gradient-energy focus score (Eq. 4-2)")
    ax1.set_title("A. Real p26 CDAF Curves: Dual-Depth & Weak Texture")
    ax1.set_xlim(-0.1, 10.0)
    ax1.set_ylim(0, 1.15)
    ax1.grid(True, ls=":", alpha=0.55)
    ax1.legend(loc="upper right", fontsize=7.1, frameon=True, framealpha=0.93)

    # Panel B: VCM Step Response (9.52 D -> 3.00 D -> 9.52 D, frames 29..37)
    step_k = np.arange(len(step_rows))
    req_s = [r["requested_diopters"] for r in step_rows]
    act_s = [r["actual_diopters"] for r in step_rows]
    ls_s = [r["lens_state"] for r in step_rows]
    sharp_s = [r["fabric_raw"] for r in step_rows]

    ax2_r = ax2.twinx()
    ax2.step(step_k, req_s, where="post", color="#64748B", ls="--", lw=1.7, label="Requested focus_diopters (D)")
    ax2.plot(step_k, act_s, "o-", color="#1B6CA8", lw=2.2, ms=6.5, label="Returned LENS_FOCUS_DISTANCE (D)")
    # Highlight LENS_STATE=MOVING frames
    mov_idx = [k for k, s in zip(step_k, ls_s) if s == 1]
    mov_val = [act_s[k] for k in mov_idx]
    ax2.scatter(mov_idx, mov_val, s=130, facecolors="none", edgecolors="#C53030", linewidths=2.0, zorder=6,
                label="LENS_STATE = MOVING (1) — lag frame!")
    ax2_r.plot(step_k, sharp_s, "s-.", color="#D97706", lw=1.8, ms=5.5, label="Fabric RAW focus score ×10⁴ (right)")
    ax2.set_xticks(step_k)
    ax2.set_xticklabels([f"F{r['index']}" for r in step_rows], fontsize=8.0)
    ax2.set_xlabel("Consecutive Camera2 capture frames (~235 ms/frame)")
    ax2.set_ylabel("Focus position (diopters)", color="#1B6CA8")
    ax2_r.set_ylabel("Linear RAW focus score (×10⁴)", color="#B45309")
    ax2.set_ylim(-0.5, 14.2)
    ax2_r.set_ylim(0, 2.35)
    ax2.set_title("B. Real VCM Actuator Lag & Mechanical Settling (p26)")
    ax2.grid(True, ls=":", alpha=0.55)
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=7.0, frameon=True, framealpha=0.95)

    fig.tight_layout(pad=1.3)
    curves_fig = data_dir / "ch04_af_curves_p26.png"
    fig.savefig(curves_fig, dpi=200, facecolor="white")
    plt.close(fig)

    # Plot Figure 4-5: Visual Focus Stack Crops (Crosshair vs. Fabric across 4 Diopters)
    # Pick settled frames at 0.29 D (idx 3), 2.02 D (idx 11), 2.48 D (idx 13), 7.04 D (idx 27)
    pick_indices = [3, 11, 13, 27]
    fig2, axes = plt.subplots(2, 4, figsize=(11.4, 5.2), dpi=200)
    for col, f_idx in enumerate(pick_indices):
        f_rec = frames[f_idx - 1]
        t_rec = all_trace[f_idx - 1]
        gb = load_raw_gb(data_dir, f_rec)
        d_val = t_rec["actual_diopters"]
        # Crosshair crop (sharp text + cross: y=140..380, x=360..660 in half-res Gb)
        c_crop = np.clip(gb[140:380, 360:660] * 4.5, 0, 1) ** (1 / 2.2)
        # Fabric crop (y=640..840, x=750..1050 in half-res Gb)
        f_crop = np.clip(gb[640:840, 750:1050] * 4.5, 0, 1) ** (1 / 2.2)

        axes[0, col].imshow(c_crop, cmap="gray", vmin=0, vmax=1)
        tag_c = " ★ PEAK" if f_idx == 11 else ""
        axes[0, col].set_title(f"{d_val:.2f} D{tag_c}\nCrosshair score={t_rec['crosshair_raw']:.3f}", fontsize=8.4,
                               fontweight="bold" if f_idx == 11 else "normal",
                               color="#1B6CA8" if f_idx == 11 else "#102A43")
        axes[0, col].set_xticks([]); axes[0, col].set_yticks([])

        axes[1, col].imshow(f_crop, cmap="gray", vmin=0, vmax=1)
        tag_f = " ★ PEAK" if f_idx == 13 else ""
        axes[1, col].set_title(f"{d_val:.2f} D{tag_f}\nFabric score={t_rec['fabric_raw']:.3f}", fontsize=8.4,
                               fontweight="bold" if f_idx == 13 else "normal",
                               color="#B45309" if f_idx == 13 else "#102A43")
        axes[1, col].set_xticks([]); axes[1, col].set_yticks([])

    axes[0, 0].set_ylabel("Upper Target ROI\n(farther plane)", fontsize=8.8, fontweight="bold")
    axes[1, 0].set_ylabel("Mid-Frame ROI\n(closer fabric/text)", fontsize=8.8, fontweight="bold")
    fig2.suptitle("Real p26 Linear RAW Focus Stack: Dual-Depth Peak Separation (2.02 D vs. 2.48 D)", fontsize=10.3, fontweight="bold", y=0.98)
    fig2.subplots_adjust(left=0.06, right=0.99, top=0.86, bottom=0.03, wspace=0.08, hspace=0.34)
    crops_fig = data_dir / "ch04_af_crops_p26.png"
    fig2.savefig(crops_fig, dpi=200, facecolor="white")
    plt.close(fig2)

    if fig_out_dir is not None:
        fig_out_dir.mkdir(parents=True, exist_ok=True)
        for p in (curves_fig, crops_fig):
            (fig_out_dir / p.name).write_bytes(p.read_bytes())

    summary = {
        "device": "p26 (AEOTS / Qualcomm vienna, Android 16 API 36)",
        "frames_captured": len(frames),
        "baseline_auto_af_diopters": round(auto_af_d, 4),
        "settled_sweep_positions": len(sweep_settled),
        "search_results": search_results,
        "unsettled_attribution_bug": {
            "crosshair_apparent_peak_D": bug_cross["best_position"],
            "fabric_apparent_peak_D": bug_fab["best_position"],
            "note": "Attributing LENS_STATE=1 frames to requested_diopters shifts apparent peak by +0.25 to +0.50 D!",
        },
        "vcm_step_9p5_to_3p0": [r for r in step_rows if r["index"] in (29, 30, 31, 32, 33)],
    }
    (data_dir / "ch04_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    cr_fs = search_results["crosshair_raw"]["full_scan"]
    cr_cf = search_results["crosshair_raw"]["coarse_to_fine"]
    fb_fs = search_results["fabric_raw"]["full_scan"]
    fb_cf = search_results["fabric_raw"]["coarse_to_fine"]
    wh_fs = search_results["white_raw"]["full_scan"]
    cj_fs = search_results["crosshair_jpeg"]["full_scan"]

    report_lines = [
        "# Chapter 04 Real-Device Autofocus & VCM Control Report (`p26`)",
        "",
        f"- **Device:** `{summary['device']}` (`4096×3072` `RAW_SENSOR` + `3840×2160` `JPEG`, manual `LENS_FOCUS_DISTANCE` `0.0–10.0 D`)",
        f"- **Hardware Auto-AF Converged Position:** `{auto_af_d:.2f} D` (locked onto closer mid-frame woven fabric plane)",
        f"- **Dataset:** {len(frames)} frames (`1` auto-AF baseline, `14×2 = 28` focus sweep frames, `8` VCM step-jump frames)",
        "",
        "## 1. Real-Device CDAF Search Comparison Across Fixed ROIs (`14` Settled Diopters)",
        "",
        "| ROI / Stream | Strategy | Search Obs. | Peak Diopter (D) | Parabolic Vertex (D) | Separability | AF Decision State |",
        "|---|---|---:|---:|---:|---:|---|",
        f"| Crosshair (Linear RAW) | Full scan | {cr_fs['search_observations']} | {cr_fs['best_position']:.2f} | {cr_fs['parabolic_vertex']:.2f} | {cr_fs['separability']:.3f} | `{cr_fs['state']}` |",
        f"| Crosshair (Linear RAW) | Coarse-to-fine | {cr_cf['search_observations']} | {cr_cf['best_position']:.2f} | {cr_cf['parabolic_vertex']:.2f} | {cr_cf['separability']:.3f} | `{cr_cf['state']}` |",
        f"| Fabric (Linear RAW) | Full scan | {fb_fs['search_observations']} | {fb_fs['best_position']:.2f} | {fb_fs['parabolic_vertex']:.2f} | {fb_fs['separability']:.3f} | `{fb_fs['state']}` |",
        f"| Fabric (Linear RAW) | Coarse-to-fine | {fb_cf['search_observations']} | {fb_cf['best_position']:.2f} | {fb_cf['parabolic_vertex']:.2f} | {fb_cf['separability']:.3f} | `{fb_cf['state']}` |",
        f"| White Patch (Linear RAW) | Full scan | {wh_fs['search_observations']} | {wh_fs['best_position']:.2f} | {wh_fs['parabolic_vertex']:.2f} | {wh_fs['separability']:.3f} | `{wh_fs['state']}` |",
        f"| Crosshair (HW-Sharpened JPEG) | Full scan | {cj_fs['search_observations']} | {cj_fs['best_position']:.2f} | {cj_fs['parabolic_vertex']:.2f} | {cj_fs['separability']:.3f} | `{cj_fs['state']}` |",
        "",
        "## 2. Real VCM Actuator Lag & Settling Trace (`9.52 D -> 3.00 D` Step Jump)",
        "",
        "| Frame | Requested (D) | Returned `LENS_FOCUS_DISTANCE` (D) | `LENS_STATE` | Crosshair Score (×10⁴) | Fabric Score (×10⁴) | Interpretation |",
        "|---:|---:|---:|---:|---:|---:|---|",
    ]
    notes = {
        29: "Settled start at 9.52 D",
        30: "**1-frame command lag (`MOVING`) — mid-flight!**",
        31: "First `STATIONARY` frame — still settling (~92% sharp)",
        32: "Optically settled plateau",
        33: "Confirmed settled plateau",
    }
    for r in summary["vcm_step_9p5_to_3p0"]:
        report_lines.append(
            f"| F{r['index']} | {r['requested_diopters']:.2f} | {r['actual_diopters']:.2f} | {r['lens_state']} | {r['crosshair_raw']:.3f} | {r['fabric_raw']:.3f} | {notes.get(r['index'], '')} |"
        )
    (data_dir / "CH04_REPORT.md").write_text("\n".join(report_lines) + "\n")
    write_sha256_manifest(data_dir)
    print("Chapter 04 analysis complete ->", data_dir)
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    analyze(ENG_DIR / "data" / "captures" / "ch04_p26", ENG_DIR / "figures-en" / "ch04")
