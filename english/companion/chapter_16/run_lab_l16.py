#!/usr/bin/env python3
"""Lab L16 end-to-end verification runner (offline replay + Qualcomm p26 telemetry verification)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..chapter_15.replay import experiment as run_replay
from .analyze_ch16 import analyze


def main() -> int:
    p = argparse.ArgumentParser(description="Run Lab L16 offline frame-contract replay and p26 telemetry checks.")
    p.add_argument("--data", type=Path, default=Path("english/data/captures/ch16_p26"))
    p.add_argument("--output", type=Path, default=Path("/tmp/ch16-l16"))
    args = p.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    # 1. Deterministic bounded replay contract (T0)
    run_replay(args.output / "replay")
    replay_report = json.loads((args.output / "replay" / "replay.json").read_text())
    assert all(c == 1 for c in replay_report["close_counts"]), "Every buffer must be released exactly once"

    # 2. Real Qualcomm p26 Camera2 telemetry verification (T1)
    bench_file = args.data / "ch16_bench.json"
    if bench_file.exists():
        summary = analyze(args.data, args.output / "figures")
        assert summary["exp16a"]["configured_cases"] >= 8
        assert "S10_FIVE_STREAMS_3YUV_RAW_JPEG" in summary["exp16a"]["failed_cases"]
        assert "IllegalStateException" in summary["exp16c"]["max_images_exhaustion"]["caught_exception"]
        assert summary["exp16c"]["max_images_exhaustion"]["released_in_finally"] == 3
        assert len(summary["exp16d"]["hdr_exps_ms"]) == 3
        assert summary["exp16d"]["mfnr_median_dt_ms"] > 30.0
        print("\n[PASS] Lab L16 offline replay + real Qualcomm p26 Camera2 verification PASSED.")
    else:
        print(f"\n[WARN] {bench_file} not found; ran T0 replay only. Capture via capture_ch16.py or download ch16_p26 from Google Drive.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
