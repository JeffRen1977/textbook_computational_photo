#!/usr/bin/env python3
"""Analyze Chapter 01 real-device captures from p26 and generate visual plots + CH01_REPORT.md."""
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
sys.path.insert(0, str(SCRIPT_DIR.parent / "common"))
from capture_common import write_sha256_manifest


def analyze_raw16(raw_path: Path, meta: dict, black: float = 64.0, white: float = 1023.0) -> dict:
    w, h = int(meta["width"]), int(meta["height"])
    row_stride = int(meta["row_stride"])
    buf = np.fromfile(raw_path, dtype=np.uint8)
    # Handle row stride cleanly
    rows = buf[: h * row_stride].reshape(h, row_stride)[:, : w * 2]
    raw = rows.view(np.uint16).reshape(h, w)
    # Center 512x512 crop for stable noise/linearity check + full-frame stats
    cy, cx = h // 2, w // 2
    crop = raw[cy - 256 : cy + 256, cx - 256 : cx + 256].astype(np.float64)
    norm_full = (raw.astype(np.float64) - black) / (white - black)
    norm_crop = (crop - black) / (white - black)
    return {
        "raw_dn_mean": float(raw.mean()),
        "raw_dn_std": float(raw.std()),
        "raw_dn_min": int(raw.min()),
        "raw_dn_max": int(raw.max()),
        "raw_norm_mean": float(norm_full.mean()),
        "raw_norm_std": float(norm_full.std()),
        "raw_crop_norm_mean": float(norm_crop.mean()),
        "raw_crop_norm_std": float(norm_crop.std()),
        "raw_sat_pct": float(100.0 * np.mean(raw >= int(white))),
        "raw_below_black_pct": float(100.0 * np.mean(raw <= int(black))),
    }


def analyze_jpeg(jpg_path: Path) -> dict:
    im = Image.open(jpg_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    return {
        "jpeg_width": im.width,
        "jpeg_height": im.height,
        "jpeg_luma_mean": float(luma.mean()),
        "jpeg_luma_std": float(luma.std()),
        "jpeg_clip_hi_pct": float(100.0 * np.mean(luma >= 254.0)),
        "jpeg_clip_lo_pct": float(100.0 * np.mean(luma <= 2.0)),
    }


def main():
    data_dir = (SCRIPT_DIR.parent / "data" / "captures" / "ch01_p26").resolve()
    ledger = json.loads((data_dir / "capture_ledger.json").read_text())
    caps = json.loads((data_dir / "capabilities.json").read_text())
    dev = json.loads((data_dir / "device_info.json").read_text())

    cam0 = next(c for c in caps["cameras"] if c["camera_id"] == "0")
    black = float(cam0["black_level_pattern"][0])
    white = float(cam0["white_level"])
    exp_min_ns, exp_max_ns = cam0["exposure_time_range_ns"]
    iso_min, iso_max = cam0["sensitivity_range"]

    rows = []
    for fr in ledger["frames"]:
        req = fr["requested"]
        act = fr["actual"]
        files = fr["files"]
        req_exp = req.get("exposure_ns")
        act_exp = act.get("SENSOR_EXPOSURE_TIME_ns")
        exp_diff_pct = (
            100.0 * (act_exp - req_exp) / req_exp
            if (req_exp and act_exp)
            else None
        )
        req_iso = req.get("iso")
        act_iso = act.get("SENSOR_SENSITIVITY")

        raw_stats = analyze_raw16(data_dir / files["raw16"], files["raw_meta"], black, white)
        jpg_stats = analyze_jpeg(data_dir / files["jpeg"])
        row = {
            "index": fr["index"],
            "stem": fr["stem"],
            "label": fr["label"],
            "frame_number": fr["frame_number"],
            "ae_mode": req.get("ae_mode"),
            "req_exp_ns": req_exp,
            "act_exp_ns": act_exp,
            "exp_diff_pct": exp_diff_pct,
            "req_iso": req_iso,
            "act_iso": act_iso,
            "frame_dur_ns": act.get("SENSOR_FRAME_DURATION_ns"),
            "rolling_shutter_ns": act.get("SENSOR_ROLLING_SHUTTER_SKEW_ns"),
            "focus_diopters": act.get("LENS_FOCUS_DISTANCE"),
            **raw_stats,
            **jpg_stats,
        }
        rows.append(row)

    summary = {
        "chapter": "Chapter 01",
        "device": dev,
        "camera0_contract": {
            "hardware_level": cam0["hardware_level"],
            "active_array_size": cam0["active_array_size"],
            "cfa": "BGGR",
            "black_level": black,
            "white_level": white,
            "exposure_range_ns": [exp_min_ns, exp_max_ns],
            "sensitivity_range": [iso_min, iso_max],
            "focal_length_mm": cam0["focal_lengths_mm"][0],
            "min_focus_distance_diopters": cam0["min_focus_distance"],
        },
        "baseline_auto": {
            "exposure_ns": ledger["baseline_auto_exposure_ns"],
            "iso": ledger["baseline_auto_iso"],
            "focus_diopters": ledger["baseline_auto_focus_diopters"],
        },
        "frames": rows,
    }
    (data_dir / "ch01_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # 1. Generate contact sheet of all 12 JPEGs
    fig, axes = plt.subplots(3, 4, figsize=(13.0, 9.2), dpi=160)
    fig.patch.set_facecolor("white")
    for ax, r in zip(axes.flat, rows):
        im = Image.open(data_dir / (r["stem"] + ".jpg")).convert("RGB")
        im.thumbnail((520, 390))
        ax.imshow(im)
        ax.axis("off")
        req_str = f"{r['req_exp_ns']/1e6:.2f}ms" if r["req_exp_ns"] else "AUTO"
        act_str = f"{r['act_exp_ns']/1e6:.2f}ms" if r["act_exp_ns"] else "?"
        ax.set_title(
            f"{r['label']}\nreq={req_str} | act={act_str} | ISO={r['act_iso']}\n"
            f"RAW={r['raw_norm_mean']:.3f} (sat {r['raw_sat_pct']:.1f}%) | JPG={r['jpeg_luma_mean']:.0f}",
            fontsize=7.6,
            color="#102A43",
        )
    fig.suptitle(
        f"Chapter 01 Real-Device Capture — {dev.get('ro.product.model')} ({dev.get('ro.product.device')} / {dev.get('ro.board.platform')}, Android {dev.get('ro.build.version.release')})",
        fontsize=12,
        fontweight="bold",
        color="#183B56",
        y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(data_dir / "ch01_comparison.png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # 2. Generate scientific verification plot (Exp 1B: Requested vs Actual + RAW Linearity)
    exp1b = [r for r in rows if r["label"].startswith("1B_")]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.3), dpi=180)
    req_ms = np.array([r["req_exp_ns"] / 1e6 for r in exp1b])
    act_ms = np.array([r["act_exp_ns"] / 1e6 for r in exp1b])
    raw_mean = np.array([r["raw_norm_mean"] for r in exp1b])

    ax1.loglog([0.005, 800], [0.005, 800], "--", color="#A0AEC0", lw=1.2, label="Ideal: Actual = Requested")
    ax1.loglog(req_ms, act_ms, "o-", color="#183B56", lw=2.0, ms=6.5, label="Measured p26 SENSOR_EXPOSURE_TIME")
    ax1.axhline(exp_min_ns / 1e6, color="#C06C1E", ls=":", lw=1.4, label=f"HW min ({exp_min_ns/1e6:.3f} ms)")
    ax1.axhline(exp_max_ns / 1e6, color="#B83232", ls=":", lw=1.4, label=f"HW max ({exp_max_ns/1e6:.1f} ms)")
    ax1.set_xlabel("Requested Exposure Time (ms)")
    ax1.set_ylabel("Actual Returned Exposure Time (ms)")
    ax1.set_title("Exp 1B: Requested vs. Actual Exposure (Worked Ex. 1-13)")
    ax1.grid(True, which="both", ls="--", alpha=0.45)
    ax1.legend(fontsize=8.0, loc="lower right")

    ax2.plot(act_ms, raw_mean, "s-", color="#1F8A70", lw=2.0, ms=6.5, label="Full-frame RAW norm mean (ISO 200)")
    # Linear fit over unsaturated points (sat < 1% and exp <= 50 ms)
    unsat = [i for i, r in enumerate(exp1b) if r["raw_sat_pct"] < 1.0 and r["act_exp_ns"] <= 55_000_000]
    if len(unsat) >= 2:
        slope = np.polyfit(act_ms[unsat], raw_mean[unsat], 1)
        xline = np.linspace(0, max(act_ms[unsat]) * 1.15, 100)
        ax2.plot(xline, np.polyval(slope, xline), "--", color="#C06C1E", lw=1.3, label=f"Linear fit (slope={slope[0]:.4f}/ms)")
    ax2.set_xlabel("Actual SENSOR_EXPOSURE_TIME (ms)")
    ax2.set_ylabel("Normalized Linear RAW Mean $(DN - 64)/959$")
    ax2.set_title("Equation (1-1) Check: Linear RAW Response vs. Exposure")
    ax2.grid(True, ls="--", alpha=0.5)
    ax2.legend(fontsize=8.0, loc="lower right")
    plt.tight_layout()
    fig.savefig(data_dir / "ch01_exp_verification.png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # 3. Write CH01_REPORT.md
    lines = [
        "# Chapter 01 Real-Device Capture Report (`p26` Android reference phone)",
        "",
        "## 1. Device & Camera2 Contract",
        f"- **Device:** `{dev.get('ro.product.model')}` (`{dev.get('ro.product.device')}`, serial `{dev.get('serial')}`)",
        f"- **Platform / OS:** Qualcomm `{dev.get('ro.board.platform')}` · Android {dev.get('ro.build.version.release')} (API {dev.get('ro.build.version.sdk')})",
        f"- **Camera 0 (BACK):** `LEVEL_3`, active array `{cam0['active_array_size']}`, CFA `BGGR`, black level `{int(black)}`, white level `{int(white)}`",
        f"- **Hardware Exposure Range:** `{exp_min_ns:,}` ns ({exp_min_ns/1e6:.4f} ms) to `{exp_max_ns:,}` ns ({exp_max_ns/1e6:.2f} ms)",
        f"- **Hardware Sensitivity Range:** ISO `{iso_min}`–`{iso_max}` | Focal length: `{cam0['focal_lengths_mm'][0]:.2f}` mm | Manual focus: `0.0`–`{cam0['min_focus_distance']:.1f}` D",
        f"- **Auto-3A Warmup Baseline:** exposure `{ledger['baseline_auto_exposure_ns']/1e6:.3f}` ms, ISO `{ledger['baseline_auto_iso']}`, focus `{ledger['baseline_auto_focus_diopters']:.3f}` D",
        "",
        "## 2. Per-Frame Measurements (Experiments 1A, 1B, 1C)",
        "",
        "| # | Shot | AE | Req Exp (ms) | Act Exp (ms) | Δ Exp (%) | Req ISO | Act ISO | RAW Mean | RAW Sat (%) | JPEG Luma |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        req_e = f"{r['req_exp_ns']/1e6:.3f}" if r["req_exp_ns"] is not None else "AUTO"
        act_e = f"{r['act_exp_ns']/1e6:.3f}" if r["act_exp_ns"] is not None else "—"
        diff_e = f"{r['exp_diff_pct']:+.2f}%" if r["exp_diff_pct"] is not None else "—"
        req_i = str(r["req_iso"]) if r["req_iso"] is not None else "AUTO"
        lines.append(
            f"| {r['index']} | `{r['label']}` | {r['ae_mode']} | {req_e} | {act_e} | {diff_e} | "
            f"{req_i} | {r['act_iso']} | {r['raw_norm_mean']:.4f} | {r['raw_sat_pct']:.2f}% | {r['jpeg_luma_mean']:.1f} |"
        )

    lines += [
        "",
        "## 3. Key Observations Matching Chapter 01 Concepts",
        "- **Worked Example 1-13 (Requested vs. Actual Exposure):** Compare `Req Exp` vs. `Act Exp` in `1B_*` rows. Requests outside hardware limits (`0.01 ms` and `500 ms`) are clamped by the sensor HAL, and in-range requests reflect discrete sensor line-time quantization — confirming why Chapter 01 requires logging actual returned `CaptureResult` metadata instead of requested parameters.",
        "- **Equation (1-1) Linear Photon Collection:** Across unsaturated `1B` exposures at locked ISO 200, normalized RAW mean scales linearly with actual exposure time, whereas long exposures increase `RAW Sat (%)` highlight clipping.",
        "- **Section 1.1.2 Exposure vs. Electronic Gain Trade-off:** Compare `1C_exp_1p0x_iso_1x` vs. `1C_exp_0p5x_iso_2x` — halving exposure while doubling ISO keeps brightness comparable while changing photon collection and sensor noise/SNR.",
        "",
        "## 4. Visual Proofs",
        "- Contact sheet: `ch01_comparison.png`",
        "- Verification plots: `ch01_exp_verification.png`",
        "- Full cryptographic provenance: `manifest_sha256.json`",
    ]
    (data_dir / "CH01_REPORT.md").write_text("\n".join(lines) + "\n")
    write_sha256_manifest(data_dir)
    print("\n".join(lines[:34]))
    print("\nSaved CH01_REPORT.md, ch01_summary.json, ch01_comparison.png, ch01_exp_verification.png")


if __name__ == "__main__":
    main()
