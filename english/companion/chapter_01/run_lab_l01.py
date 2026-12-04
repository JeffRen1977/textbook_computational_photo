#!/usr/bin/env python3
"""Lab L01 starter & evaluation harness for real Android Camera2 RAW captures.

Works with either:
  - Route A: live captures produced by `python3 english/companion/chapter_01/capture_ch01.py --serial <SERIAL>`
  - Route B: the extracted Google Drive archive `ch01_p26_dataset.tar.gz`

Usage:
    python3 english/companion/chapter_01/run_lab_l01.py --data-dir english/data/captures/ch01_p26
"""
import argparse
import json
from pathlib import Path
import numpy as np


def box_average_1d(values: np.ndarray, radius: int) -> np.ndarray:
    """Endpoint-replicated 1D moving average of window size (2 * radius + 1)."""
    if radius < 0:
        raise ValueError("radius must be nonnegative")
    arr = np.asarray(values, dtype=np.float64)
    if radius == 0:
        return arr.copy()
    padded = np.pad(arr, pad_width=radius, mode="edge")
    kernel = np.ones(2 * radius + 1, dtype=np.float64) / (2 * radius + 1)
    return np.convolve(padded, kernel, mode="valid")


def region_mae(output: np.ndarray, reference: np.ndarray, positions: list[int]) -> float:
    """Mean absolute error over zero-based index positions (Equation 1-7)."""
    if len(output) != len(reference):
        raise ValueError("output and reference must have identical length")
    if not positions:
        raise ValueError("positions must be nonempty")
    idx = np.asarray(positions, dtype=int)
    return float(np.mean(np.abs(output[idx] - reference[idx])))


def load_linear_g1(raw_path: Path, meta: dict, black: float, white: float) -> np.ndarray:
    """Load unpacked 16-bit Bayer RAW and return normalized linear G1 sub-channel (BGGR: rows 0::2, cols 1::2)."""
    w, h = int(meta["width"]), int(meta["height"])
    row_stride = int(meta["row_stride"])
    buf = np.fromfile(raw_path, dtype=np.uint8)
    rows = buf[: h * row_stride].reshape(h, row_stride)[:, : w * 2]
    raw = rows.view(np.uint16).reshape(h, w).astype(np.float64)
    g1 = raw[0::2, 1::2]
    return (g1 - black) / (white - black)


def find_step_scanline(ref_g1: np.ndarray, row_frac: float = 0.25, width: int = 128) -> tuple[int, int]:
    """Locate a strong dark-to-light step boundary along a horizontal G1 scanline."""
    row = int(ref_g1.shape[0] * row_frac)
    line = ref_g1[row, :]
    # Smooth slightly to locate the strongest real chart boundary without noise triggers
    sm = box_average_1d(line, radius=4)
    grad = np.abs(np.diff(sm))
    margin = width // 2 + 8
    center = int(np.argmax(grad[margin:-margin]) + margin)
    start_col = center - width // 2
    return row, start_col


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="Extracted ch01_p26 capture directory")
    parser.add_argument("--input-shot", default="1B_req_1ms_iso200", help="Noisier short-exposure shot label")
    parser.add_argument("--ref-shot", default="1B_req_50ms_iso200", help="High-SNR unsaturated reference shot label")
    parser.add_argument("--row-frac", type=float, default=0.25, help="Vertical fraction for scanline selection")
    parser.add_argument("--width", type=int, default=128, help="Number of G1 pixels in 1D scanline")
    args = parser.parse_args()

    data_dir = args.data_dir.resolve()
    ledger = json.loads((data_dir / "capture_ledger.json").read_text())
    caps = json.loads((data_dir / "capabilities.json").read_text())
    cam0 = next(c for c in caps["cameras"] if c["camera_id"] == "0")
    black = float(cam0["black_level_pattern"][0])
    white = float(cam0["white_level"])

    by_label = {fr["label"]: fr for fr in ledger["frames"]}
    fr_in = by_label[args.input_shot]
    fr_ref = by_label[args.ref_shot]

    in_raw = data_dir / fr_in["files"]["raw16"]
    ref_raw = data_dir / fr_ref["files"]["raw16"]
    if not in_raw.is_file() or not ref_raw.is_file():
        raise FileNotFoundError(
            f"RAW files missing in {data_dir}. Capture via capture_ch01.py or extract ch01_p26_dataset.tar.gz from Google Drive first."
        )

    g1_in = load_linear_g1(in_raw, fr_in["files"]["raw_meta"], black, white)
    g1_ref = load_linear_g1(ref_raw, fr_ref["files"]["raw_meta"], black, white)

    t_in = fr_in["actual"]["SENSOR_EXPOSURE_TIME_ns"]
    t_ref = fr_ref["actual"]["SENSOR_EXPOSURE_TIME_ns"]
    scale = float(t_in) / float(t_ref)

    row, col0 = find_step_scanline(g1_ref, row_frac=args.row_frac, width=args.width)
    A = g1_in[row, col0 : col0 + args.width]
    X = g1_ref[row, col0 : col0 + args.width] * scale

    B = box_average_1d(A, radius=1)  # 3-sample average (Eq 1-5)
    C = box_average_1d(A, radius=2)  # 5-sample average (Eq 1-6)

    mid = args.width // 2
    omega_f = list(range(0, mid - 12)) + list(range(mid + 12, args.width))
    omega_e = list(range(mid - 6, mid + 6))
    omega_all = list(range(args.width))

    print(f"Dataset dir: {data_dir}")
    print(f"Input shot:  {args.input_shot} (actual {t_in/1e6:.3f} ms, ISO {fr_in['actual']['SENSOR_SENSITIVITY']})")
    print(f"Ref shot:    {args.ref_shot} (actual {t_ref/1e6:.3f} ms, ISO {fr_ref['actual']['SENSOR_SENSITIVITY']}, scale={scale:.5f})")
    print(f"G1 scanline: row={row}, cols=[{col0}, {col0 + args.width}), |Omega_f|={len(omega_f)}, |Omega_e|={len(omega_e)}\n")
    print(f"{'Method':24s} | {'Flat MAE':>10s} | {'Edge MAE':>10s} | {'All MAE':>10s} | {'Flat Std':>10s}")
    print("-" * 74)
    for name, Z in [("Input A (raw)", A), ("3-sample avg B (Eq 1-5)", B), ("5-sample avg C (Eq 1-6)", C)]:
        print(
            f"{name:24s} | {region_mae(Z, X, omega_f):10.6f} | {region_mae(Z, X, omega_e):10.6f} | "
            f"{region_mae(Z, X, omega_all):10.6f} | {float(np.std(Z[omega_f] - X[omega_f])):10.6f}"
        )


if __name__ == "__main__":
    main()
