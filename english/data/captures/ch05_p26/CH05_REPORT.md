# Chapter 05 Real-Device Auto Exposure & Dynamic Scene Report (`p26`)

- **Device:** `p26 (AEOTS / Qualcomm vienna, Android 16 API 36)` (`28` full-resolution `RAW_SENSOR` + `JPEG` frames via standard Camera2 AE controls)
- **Auto-AE & AE-Lock (`5A`):** Converged at `10.00 ms / ISO 50` with `SENSOR_FRAME_DURATION = 33.3 ms` (`CONTROL_AE_STATE: 2 -> 3`, `CONTROL_AE_LOCK = 1`, `raw` constant at `0.0146`).
- **Measured Scene Radiance Ratio (`5B`):** Bright white card is `4.65×` brighter than dark target square; overhead ceiling lamp clips starting at `10 ms` (`4.8%`) and reaches `38.0%` saturation at `250 ms` while the white card hits `100%` saturation at `250 ms`.

## 1. Equal Exposure Product Allocation (`5C`, `E = 4000 ms·ISO`)

| Setting | Exposure (ms) | Frame Duration (ms) | ISO | Full RAW Mean | Full JPEG Luma | White Patch Noise σ (DN) |
|---|---:|---:|---:|---:|---:|---:|
| `5B_iso100_040ms` | 40.0 | 40.1 | 100 | 0.1114 | 0.497 | 13.47 |
| `5C_alloc_10ms_iso400` | 10.0 | 33.3 | 400 | 0.1118 | 0.496 | 17.35 |
| `5C_alloc_5ms_iso800` | 5.0 | 33.3 | 800 | 0.1100 | 0.499 | 21.37 |

## 2. Closed-Loop Delayed AE Controller on Real `p26` Radiances (`delay = 2`, Table 5-3)

| Controller Configuration | First Entry | Confirm Frame | Tail-5 Mean |Err| | Max +Overshoot | Highlight Clip (%) |
|---|---:|---:|---:|---:|---:|
| `smoothed_b0p5_delay2` | 23 | 25 | 0.22% | 0.0% | 0.0% |
| `direct_b1p0_delay2` | 11 | 13 | 0.00% | 0.0% | 0.0% |
| `bug_request_base_delay2` | 12 | None | 20.85% | 183.0% | 0.0% |
| `backlit_dark_target_0p18` | 15 | 17 | 0.03% | 0.0% | 0.0% |
| `backlit_dark_target_0p30` | 18 | 20 | 0.05% | 0.0% | 96.9% |
