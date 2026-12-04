# Chapter 02 Real-Device Sensor & Noise Characterization Report (`p26`)

- **Device:** `p26 (AEOTS / Qualcomm vienna, Android 16 API 36)` (`4096×3072`, `10-bit BGGR`, `black=64`, `white=1023`, `W=959 DN`)
- **Optics & Readout:** `f = 3.9800000190734863 mm`, `f/1.850000023841858`, rolling-shutter skew `= 13.06 ms` (`4.25 µs/row` across 3072 rows)
- **Dataset:** 33 full-resolution `RAW_SENSOR` frames (temporal pairs at ISO 100 & ISO 400, same-brightness triad up to ISO 1600, and an `N=8` FPN burst)

## 1. Photon Transfer Curve (PTC) — Measured vs. HAL `SENSOR_NOISE_PROFILE` (`Gb` phase)

| ISO | Clean ROIs | Measured K (DN/e⁻) | Read σ_r (DN / e⁻) | Est. FWC (e⁻) | Est. DR (dB) | Measured S / O (norm.) | HAL S / O (norm.) | Biased K w/ Clipped |
|---:|---:|---:|---:|---:|---:|---|---|---:|
| 100 | 33 | 0.1797 | 0.93 / 5.17 | 5337 | 60.3 | `1.87e-04` / `9.37e-07` | `5.59e-05` / `0.0e+00` | 0.0774 |
| 400 | 28 | 0.6810 | 2.56 / 3.75 | 1408 | 51.5 | `7.10e-04` / `7.10e-06` | `1.14e-04` / `0.0e+00` | 0.0966 |

## 2. Same-Brightness, Different-Capture Triad (`white_patch`, `Gb` phase)

| Setting | Exposure (ms) | ISO | Mean − Black (DN) | Temporal σ (DN) | SNR (linear) | SNR (dB) |
|---|---:|---:|---:|---:|---:|---:|
| `2B_iso100_40ms` | 40.00 | 100 | 167.89 | 5.364 | 31.30 | 29.91 |
| `2B_iso400_10ms` | 10.00 | 400 | 168.92 | 10.987 | 15.38 | 23.74 |
| `2C_iso1600_2p5ms` | 2.50 | 1600 | 163.15 | 21.698 | 7.52 | 17.52 |

## 3. Fixed-Pattern Noise vs. Random Temporal Noise (`ISO 400 @ 10 ms`, `N = 1, 2, 4, 8`)

| Frames Averaged (N) | Detrended Spatial Var (DN²) | Predicted σ²_temporal / N (DN²) | Residual FPN Var Floor (DN²) | Est. σ_FPN (DN) |
|---:|---:|---:|---:|---:|
| 1 | 130.364 | 119.521 | 10.842 | 3.293 |
| 2 | 71.333 | 59.761 | 11.572 | 3.402 |
| 4 | 41.070 | 29.880 | 11.190 | 3.345 |
| 8 | 26.482 | 14.940 | 11.541 | 3.397 |
