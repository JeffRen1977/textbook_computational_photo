# Companion Code Package (`english/companion/`)

This directory contains all 23 companion source files (22 Python modules and 1 C++17 native inference backend) for *Mobile Computational Photography: Principles, Algorithms, and Mobile Imaging Practice*, organized and classified by textbook chapter and project.

Run any module from the repository root with `PYTHONPATH=english`:

```sh
PYTHONPATH=english python3 -m companion.<module> --output /tmp/out
```

## Classification by Chapter

| Chapter | Companion File(s) | Core Functions & Purpose |
|---|---|---|
| **Ch 01** — Introduction & Experimental Methods | `foundations.py` *(+ `../capture/capture_ch01.py`, `../capture/run_lab_l01.py`)* | Explicit linear operators (`convolve`, `forward`, `solve`, `reconstruct`, `dft`), contract validation (`validate_contract`, `crop_phase`) |
| **Ch 02** — Optics, Image Sensors, and RAW | `sensor.py`, `raw_data.py` | RAW black/white normalization (`normalize`), nonnegative shot/read-noise fit (`fit_noise`), 16-bit CFA TIFF/DNG decoder & metadata validator (`decode`, `metadata`) |
| **Ch 03** — From RAW to Image: An Interpretable ISP | `isp.py` | Bilinear CFA demosaicing (`demosaic`), sRGB transfer encoding (`encode_srgb`), stage-inspectable minimal ISP (`process`) |
| **Ch 04** — Autofocus and Imaging Control | `control.py` | Closed-loop control update and delayed-response simulation (`update`, `simulate`) |
| **Ch 05** — Auto Exposure and Dynamic Scenes | `control.py` | Delayed log-exposure AE controller with step/backlight constraints (`update`, `simulate`, `experiment`) |
| **Ch 06** — Automatic White Balance and Color Science | `color.py` | Linear 3×3 CCM least-squares fitting (`fit_ccm`) and illuminant/scene color transfer |
| **Ch 07** — Image Quality Evaluation & Tuning | `evaluation.py` | Box filtering (`box3`), `mse`, paired scene evaluation, and bootstrap confidence intervals (`paired_interval`) |
| **Ch 08** — HDR Imaging and Tone Mapping | `hdr.py`, `registration.py`, `motion.py` | Linear radiance fusion (`fuse`), invalid-sample masks, reference fallback, tone display (`display`), and shared alignment (`estimate`, `remap`) |
| **Ch 09** — Low-Light Imaging & Multi-Frame Denoising | `burst.py`, `registration.py`, `motion.py` | Same-exposure burst reconstruction (`reconstruct`), correlation-limited noise trials (`noise_trials`), bidirectional/tile motion (`bidirectional`, `tile_motion`) |
| **Ch 10** — Multi-Camera Calibration, Depth & Fusion | `depth.py`, `registration.py`, `data_pack.py` | Rectified stereo matching (`match`, `stereo`), left-right consistency, and disparity-to-depth uncertainty (`depth_from_disparity`) |
| **Ch 11** — Portraits, Depth of Field & Bokeh | `portrait.py` | Two-layer alpha-masked background blur (`masked_blur`, `render`), depth-to-radius mapping (`radius_from_depth`, `render_depth`), temporal alpha smoothing (`smooth_alpha`) |
| **Ch 12** — Video Stabilization & Temporal Consistency | `video.py`, `registration.py`, `motion.py` | Translation trajectories, causal/noncausal path smoothing (`smooth_path`), largest valid common crop (`common_crop`), and stabilization (`stabilize`) |
| **Ch 13** — Image and Video Super-Resolution | `sr.py`, `learning.py`, `data_pack.py` | 2× forward degradation (`degrade`), patch extraction/assembly (`patches`, `assemble`), linear phase fit (`fit_linear`), and NumPy MLP backprop + Adam (`forward`, `loss_grad`, `train`) |
| **Ch 14** — Learning-Based ISP & Neural Imaging | `learning.py`, `isp.py`, `raw_data.py` | Learned nonlinear residual features paired with interpretable baseline ISP stages and verified RAW input contracts |
| **Ch 15** — Qualcomm Imaging Systems & Budgets | `replay.py`, `project_systems.py` | Bounded owned-buffer lifecycle (`Buffer`), bounded-queue ledger (`Ledger`), and systems replay timing/memory budgets |
| **Ch 16** — Android Camera2 & Qualcomm Practice | `replay.py` *(+ `../capture/android_app/`)* | Out-of-order `CaptureResult`/Image timestamp association (`Ledger.image`, `Ledger.result`, `expire`, `reset`) and explicit plane-copying ownership |
| **Ch 17** — Qualcomm Edge AI Deployment | `deployment.py`, `native_conversion.py`, `native_backend.cpp` | Post-training quantization (`quantize_model`), integer-emulated inference (`infer_quantized`), warmed timing (`timing`), and C++17 native code generation & validation |
| **Ch 18** — Emerging Topics, Research & Integrated Design | `project_core.py`, `project_systems.py`, `evaluation.py`, `data_pack.py` | End-to-end project runners, reproducible versioned data packs (`data_pack.py`), and paired statistical auditing |

## Classification by Integrated Project (Appendix A)

- **P01 (Explainable Teaching Camera):** `raw_data.py`, `sensor.py`, `isp.py`, `color.py`, `evaluation.py`
- **P02 (HDR or Night-Burst Fusion):** `hdr.py`, `burst.py`, `registration.py`, `motion.py`, `project_core.py`
- **P03 (Camera Application & Edge Inference):** `replay.py`, `deployment.py`, `native_conversion.py`, `native_backend.cpp`, `project_systems.py`
- **P04 (Research Reproduction & Improvement):** `sr.py`, `learning.py`, `evaluation.py`, `data_pack.py`

## Filename Fixes Applied During Organization

- Renamed `vidoe.py` → `video.py` (fixing broken `from .video import experiment` in `data_pack.py`).
- Renamed `native_conversation.py` → `native_conversion.py` (matching Chapter 17 references).
- Renamed `native_backend.py` → `native_backend.cpp` (it contains C++17 source compiled by `native_conversion.py`).
