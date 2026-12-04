#!/usr/bin/env python3
"""Lab L17 end-to-end verification runner (T0 quantization unit check + Qualcomm p26 QNN telemetry)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np

from .deployment import infer_quantized, quantize_model
from ..chapter_13.sr import degrade, patches, scene
from ..chapter_14.learning import forward


def run_host_quant_check(out_dir: Path) -> dict:
    """Self-contained T0 integer-emulated quantization & dark-calibration mismatch check."""
    rng = np.random.default_rng(17)
    model = {
        "W1": rng.normal(0.0, 0.25, size=(10, 16)),
        "W2": rng.normal(0.0, 0.15, size=(17, 4)),
    }
    cal = np.concatenate([patches(degrade(scene(s))) for s in range(400, 405)])
    normal_q = quantize_model(model, cal)
    dark_q = quantize_model(model, cal * 0.3)

    x_test = patches(degrade(scene(300)))
    ref_out = forward(x_test, model)[0]
    norm_out, norm_clip = infer_quantized(x_test, normal_q)
    dark_out, dark_clip = infer_quantized(x_test, dark_q)

    norm_max = float(np.max(np.abs(norm_out - ref_out)))
    dark_max = float(np.max(np.abs(dark_out - ref_out)))
    assert dark_clip > 0, "Dark calibration must clip bright test inputs"
    assert dark_max > norm_max, "Dark calibration mismatch must worsen max error"

    res = {
        "normal_cal_max_abs": round(norm_max, 6),
        "normal_cal_clipped": norm_clip,
        "dark_cal_max_abs": round(dark_max, 6),
        "dark_cal_clipped": dark_clip,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "t0_quant_check.json").write_text(json.dumps(res, indent=2) + "\n")
    return res


def main() -> int:
    p = argparse.ArgumentParser(description="Run Lab L17 host quantization checks and Qualcomm p26 QNN verification.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch17_p26"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch17-l17"))
    args = p.parse_args()

    t0 = run_host_quant_check(args.output / "t0_quant")
    print("T0 host quantization check:", json.dumps(t0))

    summary_file = args.data / "ch17_summary.json"
    if summary_file.exists():
        s = json.loads(summary_file.read_text())
        fb = s["fallback_surgery"]
        assert fb["speedup"] > 2.5, f"Expected >2.5x speedup from eliminating CPU fallback, got {fb['speedup']}"
        assert s["sustained_45s"]["sustained_throughput_ratio"] > 2.0
        assert s["htp_access_boundary"]["actual_backend"] == "UNAVAILABLE_PERMISSION_BOUNDARY"
        print("[PASS] Lab L17 host quantization + Qualcomm p26 QNN verification PASSED.")
    else:
        print(f"[WARN] {summary_file} not found; ran T0 host quantization only. Run run_qnn_p26.py or download ch17_p26 from Google Drive.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
