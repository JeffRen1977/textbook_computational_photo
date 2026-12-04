# Chapter 04 Real-Device Autofocus & VCM Control Report (`p26`)

- **Device:** `p26 (AEOTS / Qualcomm vienna, Android 16 API 36)` (`4096×3072` `RAW_SENSOR` + `3840×2160` `JPEG`, manual `LENS_FOCUS_DISTANCE` `0.0–10.0 D`)
- **Hardware Auto-AF Converged Position:** `2.62 D` (locked onto closer mid-frame woven fabric plane)
- **Dataset:** 37 frames (`1` auto-AF baseline, `14×2 = 28` focus sweep frames, `8` VCM step-jump frames)

## 1. Real-Device CDAF Search Comparison Across Fixed ROIs (`14` Settled Diopters)

| ROI / Stream | Strategy | Search Obs. | Peak Diopter (D) | Parabolic Vertex (D) | Separability | AF Decision State |
|---|---|---:|---:|---:|---:|---|
| Crosshair (Linear RAW) | Full scan | 14 | 2.02 | 2.21 | 0.738 | `LOCKED` |
| Crosshair (Linear RAW) | Coarse-to-fine | 10 | 2.02 | 2.21 | 0.738 | `LOCKED` |
| Fabric (Linear RAW) | Full scan | 14 | 2.48 | 2.56 | 0.823 | `LOCKED` |
| Fabric (Linear RAW) | Coarse-to-fine | 10 | 2.48 | 2.56 | 0.823 | `LOCKED` |
| White Patch (Linear RAW) | Full scan | 14 | 2.02 | 1.96 | 0.492 | `INSUFFICIENT_EVIDENCE` |
| Crosshair (HW-Sharpened JPEG) | Full scan | 14 | 2.02 | 2.20 | 0.832 | `LOCKED` |

## 2. Real VCM Actuator Lag & Settling Trace (`9.52 D -> 3.00 D` Step Jump)

| Frame | Requested (D) | Returned `LENS_FOCUS_DISTANCE` (D) | `LENS_STATE` | Crosshair Score (×10⁴) | Fabric Score (×10⁴) | Interpretation |
|---:|---:|---:|---:|---:|---:|---|
| F29 | 9.50 | 9.52 | 0 | 0.216 | 0.361 | Settled start at 9.52 D |
| F30 | 3.00 | 9.52 | 1 | 0.379 | 1.319 | **1-frame command lag (`MOVING`) — mid-flight!** |
| F31 | 3.00 | 2.99 | 0 | 0.555 | 1.506 | First `STATIONARY` frame — still settling (~92% sharp) |
| F32 | 3.00 | 2.99 | 0 | 0.576 | 1.593 | Optically settled plateau |
| F33 | 3.00 | 2.99 | 0 | 0.575 | 1.625 | Confirmed settled plateau |
