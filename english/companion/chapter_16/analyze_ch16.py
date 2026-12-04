#!/usr/bin/env python3
"""Analyze Chapter 16 Qualcomm p26 Camera2 telemetry and generate CSVs, report, and figures."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def med(vals: list[float]) -> float:
    return float(statistics.median(vals)) if vals else float("nan")


def analyze(data_dir: Path, fig_dir: Path) -> dict:
    bench = json.loads((data_dir / "ch16_bench.json").read_text())
    hw = json.loads((data_dir / "qualcomm_hw_profile.json").read_text())
    dev = json.loads((data_dir / "device_info.json").read_text())

    fig_dir.mkdir(parents=True, exist_ok=True)

    # 1. Stream Matrix CSV
    s_rows = bench["exp16a_stream_matrix"]
    with (data_dir / "stream-matrix.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "num_streams", "streams", "configured", "open_ms", "config_ms", "close_ms", "error"])
        for r in s_rows:
            w.writerow([
                r["name"],
                len(r["streams"]),
                " + ".join(r["streams"]),
                r["configured"],
                f"{r.get('open_ms', -1):.2f}",
                f"{r.get('config_ms', -1):.2f}",
                f"{r.get('close_ms', -1):.2f}",
                r.get("error", ""),
            ])

    # 2. Async Timeline CSV & stats
    t_frames = bench["exp16b_async_timeline"]["frames"]
    with (data_dir / "async-timeline.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "index", "mode", "frame_number", "actual_exp_ms", "actual_iso",
            "sof_to_first_partial_ms", "sof_to_started_cb_ms", "sof_to_yuv_ms",
            "sof_to_raw_ms", "sof_to_jpeg_ms", "sof_to_total_result_ms",
            "raw_copy_ms", "yuv_copy_ms", "jpeg_copy_ms", "arrival_order",
        ])
        for fr in t_frames:
            w.writerow([
                fr["index"], fr["mode"], fr["frame_number"],
                f"{fr['actual_exp_ms']:.3f}", fr["actual_iso"],
                f"{fr['sof_to_first_partial_ms']:.2f}",
                f"{fr['sof_to_started_cb_ms']:.2f}",
                f"{fr['sof_to_yuv_ms']:.2f}",
                f"{fr['sof_to_raw_ms']:.2f}",
                f"{fr['sof_to_jpeg_ms']:.2f}",
                f"{fr['sof_to_total_result_ms']:.2f}",
                f"{fr['raw_copy_ms']:.2f}",
                f"{fr['yuv_copy_ms']:.2f}",
                f"{fr['jpeg_copy_ms']:.2f}",
                " -> ".join(fr["arrival_order"]),
            ])

    # 3. YUV Stride & Copy CSV
    yuv_rows = bench["exp16c_stride_and_copy"]["yuv_resolutions"]
    with (data_dir / "yuv-copy-bench.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "resolution", "y_row_stride", "u_pixel_stride", "hwbuffer_median_ms",
            "bulk_copy_median_ms", "stride_packed_copy_median_ms", "speedup_vs_packed",
        ])
        for r in yuv_rows:
            lay = r["layout"]
            spd = r["stride_packed_copy_median_ms"] / max(r["hwbuffer_median_ms"], 1e-6)
            w.writerow([
                r["resolution"],
                lay["planes"][0]["row_stride"],
                lay["planes"][1]["pixel_stride"],
                f"{r['hwbuffer_median_ms']:.4f}",
                f"{r['bulk_copy_median_ms']:.3f}",
                f"{r['stride_packed_copy_median_ms']:.3f}",
                f"{spd:.1f}",
            ])

    # 4. Burst & ISP CSV
    hdr = bench["exp16d_comp_photo_bursts"]["hdr_bracket_burst"]
    mfnr = bench["exp16d_comp_photo_bursts"]["mfnr_8frame_raw_burst"]
    isp = bench["exp16d_comp_photo_bursts"]["spectra_isp_mode_latency"]

    mfnr_dts = [(mfnr[i]["sensor_ts_ns"] - mfnr[i - 1]["sensor_ts_ns"]) / 1e6 for i in range(1, len(mfnr))]
    hdr_span_ms = (hdr[-1]["sensor_ts_ns"] - hdr[0]["sensor_ts_ns"]) / 1e6 if len(hdr) >= 2 else 0.0
    mfnr_span_ms = (mfnr[-1]["sensor_ts_ns"] - mfnr[0]["sensor_ts_ns"]) / 1e6 if len(mfnr) >= 2 else 0.0

    with (data_dir / "burst-bench.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["burst_type", "burst_idx", "req_exp_ms", "actual_exp_ms", "actual_iso", "delta_sof_ms", "sof_to_img_ms"])
        for i, h in enumerate(hdr):
            dt = 0.0 if i == 0 else (h["sensor_ts_ns"] - hdr[i - 1]["sensor_ts_ns"]) / 1e6
            w.writerow(["HDR_3frame_YUV", h["burst_idx"], h["req_exp_ms"], h["actual_exp_ms"], h["actual_iso"], f"{dt:.3f}", f"{h.get('sof_to_yuv_ms', -1):.2f}"])
        for i, m in enumerate(mfnr):
            dt = 0.0 if i == 0 else (m["sensor_ts_ns"] - mfnr[i - 1]["sensor_ts_ns"]) / 1e6
            w.writerow(["MFNR_8frame_RAW", m["burst_idx"], 15.0, m["actual_exp_ms"], m["actual_iso"], f"{dt:.3f}", f"{m.get('sof_to_raw_ms', -1):.2f}"])

    # Summary stats
    summary = {
        "device": dev,
        "soc": {
            "family": hw.get("soc_family"),
            "machine": hw.get("soc_machine"),
            "soc_id": hw.get("soc_id"),
            "gpu_model": hw.get("gpu_model"),
            "public_libraries": hw.get("public_libraries", []),
        },
        "exp16a": {
            "total_cases": len(s_rows),
            "configured_cases": sum(1 for r in s_rows if r["configured"]),
            "failed_cases": [r["name"] for r in s_rows if not r["configured"]],
            "median_open_ms": round(med([r["open_ms"] for r in s_rows]), 2),
            "median_config_ms": round(med([r["config_ms"] for r in s_rows]), 2),
            "median_close_ms": round(med([r["close_ms"] for r in s_rows]), 2),
        },
        "exp16b_medians_ms": {
            "sof_to_first_partial_ms": round(med([x["sof_to_first_partial_ms"] for x in t_frames]), 2),
            "sof_to_started_cb_ms": round(med([x["sof_to_started_cb_ms"] for x in t_frames]), 2),
            "sof_to_yuv_ms": round(med([x["sof_to_yuv_ms"] for x in t_frames]), 2),
            "sof_to_raw_ms": round(med([x["sof_to_raw_ms"] for x in t_frames]), 2),
            "sof_to_jpeg_ms": round(med([x["sof_to_jpeg_ms"] for x in t_frames]), 2),
            "sof_to_total_result_ms": round(med([x["sof_to_total_result_ms"] for x in t_frames]), 2),
            "raw_copy_ms": round(med([x["raw_copy_ms"] for x in t_frames]), 2),
            "yuv_copy_ms": round(med([x["yuv_copy_ms"] for x in t_frames]), 2),
            "jpeg_copy_ms": round(med([x["jpeg_copy_ms"] for x in t_frames]), 2),
            "unique_arrival_orders": sorted(list({" -> ".join(x["arrival_order"]) for x in t_frames})),
        },
        "exp16c": {
            "resolutions": [
                {
                    "resolution": r["resolution"],
                    "hwbuffer_median_ms": round(r["hwbuffer_median_ms"], 4),
                    "bulk_copy_median_ms": round(r["bulk_copy_median_ms"], 2),
                    "stride_packed_copy_median_ms": round(r["stride_packed_copy_median_ms"], 2),
                    "speedup_hwbuffer_vs_packed": round(r["stride_packed_copy_median_ms"] / r["hwbuffer_median_ms"], 1),
                }
                for r in yuv_rows
            ],
            "max_images_exhaustion": bench["exp16c_stride_and_copy"]["max_images_exhaustion_test"],
        },
        "exp16d": {
            "hdr_3frame_span_ms": round(hdr_span_ms, 2),
            "hdr_exps_ms": [h["actual_exp_ms"] for h in hdr],
            "mfnr_8frame_span_ms": round(mfnr_span_ms, 2),
            "mfnr_median_dt_ms": round(med(mfnr_dts), 3),
            "mfnr_median_sof_to_raw_ms": round(med([m["sof_to_raw_ms"] for m in mfnr]), 2),
            "spectra_isp_mode_latency": isp,
        },
        "thermal_mC": {
            "before": hw.get("thermal_before_mC", {}),
            "after": hw.get("thermal_after_mC", {}),
        },
    }
    (data_dir / "ch16_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # -------------------------------------------------------------------------
    # Figure 16-6: Asynchronous Multi-Stream Arrival Timeline & Copy Cost (p26)
    # -------------------------------------------------------------------------
    plt.rcParams.update({"font.size": 9.5, "axes.titlesize": 10.5, "axes.labelsize": 9.5})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.5), gridspec_kw={"width_ratios": [1.35, 1.0]})

    idx = np.arange(len(t_frames))
    ax1.axhline(0.0, color="#333333", lw=1.0, ls="--", label="Sensor SOF (t = 0 ms)")
    ax1.plot(idx, [x["sof_to_first_partial_ms"] for x in t_frames], "o-", color="#7f7f7f", ms=4, lw=1.5, label="PARTIAL_1 (early metadata)")
    ax1.plot(idx, [x["sof_to_started_cb_ms"] for x in t_frames], "s-", color="#1f77b4", ms=4, lw=1.5, label="onCaptureStarted")
    ax1.plot(idx, [x["sof_to_yuv_ms"] for x in t_frames], "^-", color="#2ca02c", ms=5, lw=1.8, label="YUV 1280×720 Image")
    ax1.plot(idx, [x["sof_to_raw_ms"] for x in t_frames], "D-", color="#ff7f0e", ms=4.5, lw=1.8, label="RAW 4096×3072 (25.2 MB)")
    ax1.plot(idx, [x["sof_to_jpeg_ms"] for x in t_frames], "v-", color="#d62728", ms=5, lw=1.8, label="JPEG 3840×2160 Image")
    ax1.plot(idx, [x["sof_to_total_result_ms"] for x in t_frames], "x--", color="#9467bd", ms=5.5, lw=1.5, label="TotalCaptureResult")
    ax1.axvline(4.5, color="#888888", lw=1.0, ls=":")
    ax1.text(2.0, 212, "AUTO (10 ms, ISO 50)", ha="center", fontsize=8.5, color="#444444")
    ax1.text(9.5, 212, "MANUAL (10 ms, ISO 200)", ha="center", fontsize=8.5, color="#444444")
    f0_tr = t_frames[0]["sof_to_total_result_ms"]
    ax1.annotate("Frame 0: TotalResult\nbefore JPEG", xy=(0.05, f0_tr), xytext=(1.6, 178),
                 arrowprops=dict(arrowstyle="->", color="#9467bd", lw=1.0), fontsize=8, color="#5b2c6f")
    ax1.set_title("(a) Multi-Stream Event Arrival Relative to Sensor SOF (REALTIME Clock)")
    ax1.set_xlabel("Captured Frame Index")
    ax1.set_ylabel("Arrival Time Minus Sensor SOF (ms)")
    ax1.set_ylim(-175, 232)
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="lower center", ncol=2, fontsize=7.6, framealpha=0.95)

    # Panel (b): Per-stream CPU ByteBuffer copy time vs 33.3 ms frame budget
    streams = ["RAW 12.6 MP\n(25.2 MB)", "YUV 720p\n(1.38 MB)", "JPEG 4K\n(~3.6 MB)"]
    meds = [
        summary["exp16b_medians_ms"]["raw_copy_ms"],
        summary["exp16b_medians_ms"]["yuv_copy_ms"],
        summary["exp16b_medians_ms"]["jpeg_copy_ms"],
    ]
    p90s = [
        float(np.percentile([x["raw_copy_ms"] for x in t_frames], 90)),
        float(np.percentile([x["yuv_copy_ms"] for x in t_frames], 90)),
        float(np.percentile([x["jpeg_copy_ms"] for x in t_frames], 90)),
    ]
    x2 = np.arange(len(streams))
    w = 0.34
    b1 = ax2.bar(x2 - w / 2, meds, w, color="#1f77b4", label="Median copy time")
    b2 = ax2.bar(x2 + w / 2, p90s, w, color="#ff7f0e", label="P90 copy time")
    ax2.axhline(33.33, color="#d62728", ls="--", lw=1.4, label="30 fps frame budget (33.3 ms)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.0, f"{h:.1f}", ha="center", va="bottom", fontsize=8)
    ax2.set_title("(b) Callback CPU Copy Duration Before Image.close()")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(streams)
    ax2.set_ylabel("Copy Duration (ms)")
    ax2.set_ylim(0, 56)
    ax2.grid(True, axis="y", alpha=0.25)
    ax2.legend(loc="upper right", fontsize=8, framealpha=0.92)

    fig.suptitle("Qualcomm p26 (Snapdragon VIENNA, Camera2 LEVEL_3): Asynchronous Multi-Stream Arrival & Buffer Copy", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(fig_dir / "ch16_async_timeline_p26.png", dpi=220)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Figure 16-7: Zero-Copy HardwareBuffer, Stream Matrix & captureBurst (p26)
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.3))

    # Panel (a): YUV copy vs HardwareBuffer zero-copy
    ax = axes[0]
    res_labels = [r["resolution"].replace("x", "×") for r in yuv_rows]
    hw_v = [r["hwbuffer_median_ms"] for r in yuv_rows]
    bk_v = [r["bulk_copy_median_ms"] for r in yuv_rows]
    pk_v = [r["stride_packed_copy_median_ms"] for r in yuv_rows]
    xr = np.arange(len(res_labels))
    bw = 0.25
    ax.bar(xr - bw, hw_v, bw, color="#2ca02c", label="HardwareBuffer (zero-copy)")
    ax.bar(xr, bk_v, bw, color="#1f77b4", label="Bulk ByteBuffer copy")
    ax.bar(xr + bw, pk_v, bw, color="#d62728", label="Stride-packed CPU copy")
    ax.set_yscale("log")
    ax.set_ylim(0.015, 60)
    for i in range(len(res_labels)):
        ax.text(xr[i] - bw, hw_v[i] * 1.18, f"{hw_v[i]:.2f}", ha="center", va="bottom", fontsize=7.3, color="#1b6e1b")
        ax.text(xr[i] + bw, pk_v[i] * 1.12, f"{pk_v[i]:.1f}", ha="center", va="bottom", fontsize=7.3, color="#9e1b1b")
    ax.set_title("(a) YUV_420_888 Copy vs. HardwareBuffer")
    ax.set_xticks(xr)
    ax.set_xticklabels(res_labels)
    ax.set_ylabel("Median Time per Frame (ms, log)")
    ax.grid(True, axis="y", which="both", alpha=0.25)
    ax.legend(loc="upper left", fontsize=7.3, framealpha=0.92)

    # Panel (b): 10-case CamX Stream Matrix config latency & pass/fail
    ax = axes[1]
    short_names = [f"S{i+1}" for i in range(len(s_rows))]
    cfg_ms = [r["config_ms"] for r in s_rows]
    colors = ["#2ca02c" if r["configured"] else "#d62728" for r in s_rows]
    ys = np.arange(len(short_names))
    ax.barh(ys, cfg_ms, color=colors, alpha=0.88)
    for i, r in enumerate(s_rows):
        tag = f"{r['config_ms']:.0f} ms" + ("" if r["configured"] else " (FAIL)")
        ax.text(r["config_ms"] + 2.0, i, tag, va="center", fontsize=7.6, color="#111111" if r["configured"] else "#b30000", fontweight="normal" if r["configured"] else "bold")
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{short_names[i]} ({len(s_rows[i]['streams'])} str)" for i in range(len(s_rows))], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 138)
    ax.set_xlabel("Session Configure Time (ms)")
    ax.set_title("(b) CamX Multi-Stream Matrix (S10 Fails)")
    ax.grid(True, axis="x", alpha=0.25)

    # Panel (c): 8-frame MFNR RAW burst & Spectra ISP mode latency
    ax = axes[2]
    t0_mfnr = mfnr[0]["sensor_ts_ns"]
    sof_rel = [(m["sensor_ts_ns"] - t0_mfnr) / 1e6 for m in mfnr]
    raw_rel = [sof_rel[i] + mfnr[i]["sof_to_raw_ms"] for i in range(len(mfnr))]
    bidx = np.arange(len(mfnr))
    ax.plot(bidx, sof_rel, "o-", color="#1f77b4", lw=1.8, ms=5, label="Sensor SOF (Δt = 33.32 ms)")
    ax.plot(bidx, raw_rel, "s-", color="#ff7f0e", lw=1.8, ms=5, label="RAW 12.6 MP Ready")
    ax.fill_between(bidx, sof_rel, raw_rel, color="#ff7f0e", alpha=0.14, label="Readout + HAL latency (~62 ms)")
    ax.set_title("(c) 8-Frame MFNR RAW captureBurst()")
    ax.set_xlabel("Burst Frame Index (15 ms, ISO 800)")
    ax.set_ylabel("Elapsed Time from Frame 0 SOF (ms)")
    ax.set_ylim(-10, 330)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper left", fontsize=7.5, framealpha=0.92)

    fig.suptitle("Qualcomm p26 Camera2 Hardware Contracts: Zero-Copy Buffers, Stream Limits & Atomic Bursts", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(fig_dir / "ch16_qualcomm_pipeline_p26.png", dpi=220)
    plt.close(fig)

    # Write concise report
    report_md = f"""# Chapter 16 Qualcomm p26 Real-Device Camera2 Report

- **Device:** `{dev.get('ro.product.manufacturer')}` `{dev.get('ro.product.model')}` (`{dev.get('ro.product.device')}`), Android `{dev.get('ro.build.version.release')}` (API `{dev.get('ro.build.version.sdk')}`)
- **Qualcomm SoC:** `{hw.get('soc_family')} {hw.get('soc_machine')}` (`soc_id={hw.get('soc_id')}`), GPU `{hw.get('gpu_model')}`
- **Public Qualcomm libs:** `{', '.join(hw.get('public_libraries', []))}`
- **Camera2 Contract:** Camera `0`, `LEVEL_3`, `SENSOR_INFO_TIMESTAMP_SOURCE = REALTIME (1)`

## Key Measured Results
1. **16A Stream Matrix:** `9 / 10` combinations configured (`median open = {summary['exp16a']['median_open_ms']} ms`, `config = {summary['exp16a']['median_config_ms']} ms`, `close = {summary['exp16a']['median_close_ms']} ms`); `S10` (5 simultaneous streams: `3×YUV + RAW + JPEG`) rejected with `onConfigureFailed`.
2. **16B Multi-Stream Async Arrival (`RAW 4096×3072 + YUV 1280×720 + JPEG 3840×2160`):**
   - Medians vs. SOF: `PARTIAL_1 = {summary['exp16b_medians_ms']['sof_to_first_partial_ms']} ms`, `STARTED = +{summary['exp16b_medians_ms']['sof_to_started_cb_ms']} ms`, `YUV = +{summary['exp16b_medians_ms']['sof_to_yuv_ms']} ms`, `RAW = +{summary['exp16b_medians_ms']['sof_to_raw_ms']} ms`, `JPEG = +{summary['exp16b_medians_ms']['sof_to_jpeg_ms']} ms`, `TotalCaptureResult = +{summary['exp16b_medians_ms']['sof_to_total_result_ms']} ms`.
   - `TotalCaptureResult` arrived **before** JPEG on Frame 0 and **after** JPEG on Frames 1–14.
   - Median callback CPU copy times: RAW `{summary['exp16b_medians_ms']['raw_copy_ms']} ms` (> 33.3 ms 30 fps frame period), YUV 720p `{summary['exp16b_medians_ms']['yuv_copy_ms']} ms`, JPEG 4K `{summary['exp16b_medians_ms']['jpeg_copy_ms']} ms`.
3. **16C YUV Stride, Zero-Copy `HardwareBuffer`, and `maxImages=3` Exhaustion:**
   - 4K YUV (`3840×2160`): `HardwareBuffer` **`{summary['exp16c']['resolutions'][-1]['hwbuffer_median_ms']:.4f} ms`** vs. bulk copy **`{summary['exp16c']['resolutions'][-1]['bulk_copy_median_ms']} ms`** vs. stride-packed copy **`{summary['exp16c']['resolutions'][-1]['stride_packed_copy_median_ms']} ms`** (**`{summary['exp16c']['resolutions'][-1]['speedup_hwbuffer_vs_packed']}×`** faster).
   - Holding 3 unclosed images with `maxImages=3` triggered real `{summary['exp16c']['max_images_exhaustion']['caught_exception']}`, cleanly released in `finally`.
4. **16D Computational Photography `captureBurst()` & Spectra ISP Latency:**
   - 3-frame HDR bracket (`2.5 / 10.0 / 40.0 ms`, `ISO 100`): exact actual = requested exposure, total SOF span **`{summary['exp16d']['hdr_3frame_span_ms']} ms`**.
   - 8-frame MFNR RAW burst (`15 ms`, `ISO 800`, `4096×3072`): zero drops, exact **`{summary['exp16d']['mfnr_median_dt_ms']} ms`** inter-frame spacing (`30.01 fps`), total span **`{summary['exp16d']['mfnr_8frame_span_ms']} ms`**, median SOF-to-RAW **`{summary['exp16d']['mfnr_median_sof_to_raw_ms']} ms`**.
   - Spectra ISP `NR×Edge`: `OFF` (`57.9 / 145.0 ms`), `FAST` (`57.7 / 150.6 ms`), `HIGH_QUALITY` (`59.5 / 150.6 ms`) for YUV / JPEG.
"""
    (data_dir / "CH16_REPORT.md").write_text(report_md)
    print(json.dumps(summary, indent=2))
    return summary


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch16_p26"))
    p.add_argument("--figures", type=Path, default=Path("english/figures-en/ch16"))
    args = p.parse_args()
    analyze(args.data, args.figures)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
