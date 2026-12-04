# Chapter 03 Real-Device Interpretable ISP & Hardware Ablation Report (`p26`)

- **Device:** `p26 (AEOTS / Qualcomm vienna, Android 16 API 36)` (`4096×3072` `10-bit BGGR` `RAW_SENSOR` + `DNG` + `3840×2160` `JPEG` + `1280×720` `YUV_420_888`)
- **Locked Camera2 Color Contract:** `WB gains (R, G, B) = [1.458, 1.0, 1.5322]`, `CCM row sums = [1.0, 1.0, 0.9922]`

## 1. Teaching ISP Single-Setting Fault Diagnosis (Real `p26` RAW Crop)

| Fault Condition | First Difference Stage | Normalized RAW MAE | Camera RGB MAE | Balanced RGB MAE | Linear CCM MAE | Display sRGB MAE |
|---|---|---:|---:|---:|---:|---:|
| `wrong_black_128` | `normalized_mosaic` | 0.06441 | 0.06487 | 0.08661 | 0.11023 | 0.18469 |
| `wrong_phase_RGGB` | `camera_rgb` | 0.00000 | 0.01045 | 0.01562 | 0.04156 | 0.05831 |
| `skip_wb_ccm` | `balanced_rgb` | 0.00000 | 0.00000 | 0.02616 | 0.02667 | 0.04138 |
| `skip_srgb_gamma` | `display_rgb` | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 0.22075 |

## 2. Qualcomm Hardware ISP `NR` × `Edge` Ablation (`25 ms`, `ISO 200`, Locked WB/CCM)

| Condition | NR Mode | Edge Mode | Flat-Patch σ (DN) | Max Edge Grad (DN/px) | Overshoot (DN) | Undershoot (DN) | Texture σ (DN) | JPEG (KiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `3B_nr_off_edge_off` | 0 | 0 | 1.63 | 22.07 | 0.47 | 3.78 | 20.00 | 4683.2 |
| `3B_nr_hq_edge_off` | 2 | 0 | 2.09 | 31.04 | 0.54 | 2.11 | 34.67 | 4220.2 |
| `3B_nr_off_edge_hq` | 0 | 2 | 6.75 | 44.87 | 3.50 | 3.25 | 41.29 | 6683.4 |
| `3B_nr_hq_edge_hq` | 2 | 2 | 4.56 | 49.01 | 3.15 | 3.03 | 41.31 | 6138.6 |

## 3. RAW Saturation vs. Linear Processing Over-Range (`ISO 200`)

| Shot | Exp (ms) | RAW Saturated (%) | WB Over-1 (%) | CCM Over-1 (%) | RAW-Valid Yet Over-1 (%) | CCM Negative (%) |
|---|---:|---:|---:|---:|---:|---:|
| `3C_iso200_30ms_clean` | 30.0 | 0.00% | 0.00% | 0.00% | 0.00% | 0.21% |
| `3C_iso200_180ms_overrange` | 180.0 | 33.87% | 42.47% | 42.63% | 8.76% | 0.00% |
