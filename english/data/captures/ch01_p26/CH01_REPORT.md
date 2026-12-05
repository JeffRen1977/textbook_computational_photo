# Chapter 01 Real-Device Capture Report (`p26` Android reference phone)

## 1. Device & Camera2 Contract
- **Device:** `AEOTS` (`p26`, serial `G0B68K0263540013`)
- **Platform / OS:** Qualcomm `vienna` · Android 16 (API 36)
- **Camera 0 (BACK):** `LEVEL_3`, active array `[16, 16, 4112, 3088]`, CFA `BGGR`, black level `64`, white level `1023`
- **Hardware Exposure Range:** `34,016` ns (0.0340 ms) to `278,527,260` ns (278.53 ms)
- **Hardware Sensitivity Range:** ISO `50`–`3100` | Focal length: `3.98` mm | Manual focus: `0.0`–`10.0` D
- **Auto-3A Warmup Baseline:** exposure `10.000` ms, ISO `50`, focus `3.268` D

## 2. Per-Frame Measurements (Experiments 1A, 1B, 1C)

| # | Shot | AE | Req Exp (ms) | Act Exp (ms) | Δ Exp (%) | Req ISO | Act ISO | RAW Mean | RAW Sat (%) | JPEG Luma |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `1A_auto_baseline` | AUTO | AUTO | 10.000 | — | AUTO | 50 | 0.0104 | 0.00% | 44.9 |
| 2 | `1B_req_0p01ms_clamp_lo` | OFF | 0.010 | 0.034 | +240.08% | 200 | 200 | 0.0003 | 0.00% | 5.0 |
| 3 | `1B_req_1ms_iso200` | OFF | 1.000 | 1.000 | +0.00% | 200 | 200 | 0.0040 | 0.00% | 30.3 |
| 4 | `1B_req_5ms_iso200` | OFF | 5.000 | 5.000 | +0.00% | 200 | 200 | 0.0203 | 0.00% | 56.8 |
| 5 | `1B_req_10ms_iso200` | OFF | 10.000 | 10.000 | +0.00% | 200 | 200 | 0.0407 | 0.00% | 79.6 |
| 6 | `1B_req_20ms_iso200` | OFF | 20.000 | 20.000 | +0.00% | 200 | 200 | 0.0820 | 0.00% | 114.1 |
| 7 | `1B_req_50ms_iso200` | OFF | 50.000 | 50.000 | +0.00% | 200 | 200 | 0.2059 | 0.00% | 164.7 |
| 8 | `1B_req_500ms_clamp_hi` | OFF | 500.000 | 278.508 | -44.30% | 200 | 200 | 0.7006 | 49.75% | 237.3 |
| 9 | `1C_exp_0p5x_iso_1x` | OFF | 5.000 | 5.000 | +0.00% | 50 | 50 | 0.0052 | 0.00% | 34.5 |
| 10 | `1C_exp_1p0x_iso_1x` | OFF | 10.000 | 10.000 | +0.00% | 50 | 50 | 0.0104 | 0.00% | 45.0 |
| 11 | `1C_exp_2p0x_iso_1x` | OFF | 20.000 | 20.000 | +0.00% | 50 | 50 | 0.0207 | 0.00% | 57.3 |
| 12 | `1C_exp_0p5x_iso_2x` | OFF | 5.000 | 5.000 | +0.00% | 100 | 100 | 0.0102 | 0.00% | 44.4 |

## 3. Key Observations Matching Chapter 01 Concepts
- **Worked Example 1-13 (Requested vs. Actual Exposure):** Compare `Req Exp` vs. `Act Exp` in `1B_*` rows. Requests outside hardware limits (`0.01 ms` and `500 ms`) are clamped by the sensor HAL, and in-range requests reflect discrete sensor line-time quantization — confirming why Chapter 01 requires logging actual returned `CaptureResult` metadata instead of requested parameters.
- **Equation (1-1) Linear Photon Collection:** Across unsaturated `1B` exposures at locked ISO 200, normalized RAW mean scales linearly with actual exposure time, whereas long exposures increase `RAW Sat (%)` highlight clipping.
- **Section 1.1.2 Exposure vs. Electronic Gain Trade-off:** Compare `1C_exp_1p0x_iso_1x` vs. `1C_exp_0p5x_iso_2x` — halving exposure while doubling ISO keeps brightness comparable while changing photon collection and sensor noise/SNR.

## 4. Visual Proofs
- Contact sheet: `ch01_comparison.png`
- Verification plots: `ch01_exp_verification.png`
- Full cryptographic provenance: `manifest_sha256.json`
