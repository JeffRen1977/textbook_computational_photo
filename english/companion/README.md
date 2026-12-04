# Companion Code Package (`english/companion/`)

This directory contains all companion source code for *Mobile Computational Photography: Principles, Algorithms, and Mobile Imaging Practice* — theory/algorithm modules, real-device Android Camera2 capture & analysis scripts, lab harnesses, and integrated project runners — organized into per-chapter folders.

Run any chapter module from the repository root:

```sh
PYTHONPATH=english python3 -m companion.chapter_01.foundations --output /tmp/out
```

Or run standalone chapter capture/lab scripts directly:

```sh
python3 english/companion/chapter_01/capture_ch01.py --serial <DEVICE_SERIAL>
python3 english/companion/chapter_01/run_lab_l01.py --data-dir english/data/captures/ch01_p26
```

## Directory Layout

- `common/` — Shared Android Camera2 capture APK (`android_app/`), build script (`build_apk.sh`), and `adb` host utilities (`capture_common.py`) reused across all device-capture chapters.
- `chapter_01/` .. `chapter_18/` — Per-chapter companion code, real-device capture scripts, and lab runners.
- `projects/` — End-to-end Appendix A project runners (`project_core.py`, `project_systems.py`).

## Classification by Chapter

| Chapter | Folder & Companion File(s) | Core Functions & Purpose |
|---|---|---|
| **Ch 01** — Introduction & Experimental Methods | `chapter_01/foundations.py`, `chapter_01/capture_ch01.py`, `chapter_01/analyze_ch01.py`, `chapter_01/run_lab_l01.py` | Linear operators (`convolve`, `forward`, `solve`, `reconstruct`, `dft`), contract validation, real `p26` Camera2 capture & analysis, and Lab L01 real-RAW runner |
| **Ch 02** — Optics, Image Sensors, and RAW | `chapter_02/sensor.py`, `chapter_02/raw_data.py`, `chapter_02/capture_ch02.py`, `chapter_02/analyze_ch02.py`, `chapter_02/run_lab_l02.py` | RAW black/white normalization (`normalize`), nonnegative shot/read-noise fit (`fit_noise`), 16-bit CFA TIFF/DNG decoder, real `p26` PTC/FPN capture & analysis, and Lab L02 runner |
| **Ch 03** — From RAW to Image: An Interpretable ISP | `chapter_03/isp.py`, `chapter_03/capture_ch03.py`, `chapter_03/analyze_ch03.py`, `chapter_03/run_lab_l03.py` | Bilinear CFA demosaicing (`demosaic`), sRGB encoding (`encode_srgb`), stage-inspectable minimal ISP (`process`), real `p26` multi-stream capture & hardware NR/Edge ablation, and Lab L03 runner |
| **Ch 04** — Autofocus and Imaging Control | `chapter_04/autofocus.py`, `chapter_04/control.py`, `chapter_04/capture_ch04.py`, `chapter_04/analyze_ch04.py`, `chapter_04/run_lab_l04.py` | Gradient-energy CDAF metric (`focus_score`), full/coarse-to-fine search, parabolic vertex, `LENS_STATE` settling gate, real `p26` focus-sweep & VCM step capture/analysis, and Lab L04 runner |
| **Ch 05** — Auto Exposure and Dynamic Scenes | `chapter_04/control.py` | Delayed log-exposure AE controller with step/backlight constraints (`update`, `simulate`, `experiment`) |
| **Ch 06** — Automatic White Balance and Color Science | `chapter_06/color.py` | Linear 3×3 CCM least-squares fitting (`fit_ccm`) and illuminant/scene color transfer |
| **Ch 07** — Image Quality Evaluation & Tuning | `chapter_07/evaluation.py` | Box filtering (`box3`), `mse`, paired scene evaluation, and bootstrap confidence intervals (`paired_interval`) |
| **Ch 08** — HDR Imaging and Tone Mapping | `chapter_08/hdr.py`, `chapter_08/registration.py`, `chapter_08/motion.py` | Linear radiance fusion (`fuse`), invalid-sample masks, reference fallback, tone display (`display`), and shared alignment (`estimate`, `remap`) |
| **Ch 09** — Low-Light Imaging & Multi-Frame Denoising | `chapter_09/burst.py` *(+ `chapter_08/registration.py`, `chapter_08/motion.py`)* | Same-exposure burst reconstruction (`reconstruct`), correlation-limited noise trials (`noise_trials`), bidirectional/tile motion |
| **Ch 10** — Multi-Camera Calibration, Depth & Fusion | `chapter_10/depth.py` *(+ `chapter_08/registration.py`, `chapter_18/data_pack.py`)* | Rectified stereo matching (`match`, `stereo`), left-right consistency, and disparity-to-depth uncertainty (`depth_from_disparity`) |
| **Ch 11** — Portraits, Depth of Field & Bokeh | `chapter_11/portrait.py` | Two-layer alpha-masked background blur (`masked_blur`, `render`), depth-to-radius mapping (`radius_from_depth`), temporal alpha smoothing |
| **Ch 12** — Video Stabilization & Temporal Consistency | `chapter_12/video.py` *(+ `chapter_08/registration.py`, `chapter_08/motion.py`)* | Translation trajectories, causal/noncausal path smoothing (`smooth_path`), largest valid common crop (`common_crop`), and stabilization |
| **Ch 13** — Image and Video Super-Resolution | `chapter_13/sr.py` *(+ `chapter_14/learning.py`, `chapter_18/data_pack.py`)* | 2× forward degradation (`degrade`), patch extraction/assembly (`patches`, `assemble`), linear phase fit (`fit_linear`), and NumPy MLP backprop + Adam |
| **Ch 14** — Learning-Based ISP & Neural Imaging | `chapter_14/learning.py` *(+ `chapter_03/isp.py`, `chapter_02/raw_data.py`)* | Learned nonlinear residual features paired with interpretable baseline ISP stages and verified RAW input contracts |
| **Ch 15** — Qualcomm Imaging Systems & Budgets | `chapter_15/replay.py` *(+ `projects/project_systems.py`)* | Bounded owned-buffer lifecycle (`Buffer`), bounded-queue ledger (`Ledger`), and systems replay timing/memory budgets |
| **Ch 16** — Android Camera2 & Qualcomm Practice | `chapter_15/replay.py`, `common/android_app/` | Out-of-order `CaptureResult`/Image timestamp association (`Ledger`) and the real-device Camera2 capture APK |
| **Ch 17** — Qualcomm Edge AI Deployment | `chapter_17/deployment.py`, `chapter_17/native_conversion.py`, `chapter_17/native_backend.cpp` | Post-training quantization (`quantize_model`), integer-emulated inference (`infer_quantized`), warmed timing, and C++17 native code generation |
| **Ch 18** — Emerging Topics, Research & Integrated Design | `chapter_18/data_pack.py` *(+ `chapter_07/evaluation.py`, `projects/`)* | Versioned reproducible data packs, paired statistical auditing, and end-to-end project runners |

## Classification by Integrated Project (Appendix A)

- **P01 (Explainable Teaching Camera):** `chapter_02/raw_data.py`, `chapter_02/sensor.py`, `chapter_03/isp.py`, `chapter_06/color.py`, `chapter_07/evaluation.py`
- **P02 (HDR or Night-Burst Fusion):** `chapter_08/hdr.py`, `chapter_09/burst.py`, `chapter_08/registration.py`, `chapter_08/motion.py`, `projects/project_core.py`
- **P03 (Camera Application & Edge Inference):** `chapter_15/replay.py`, `chapter_17/deployment.py`, `chapter_17/native_conversion.py`, `chapter_17/native_backend.cpp`, `projects/project_systems.py`, `common/android_app/`
- **P04 (Research Reproduction & Improvement):** `chapter_13/sr.py`, `chapter_14/learning.py`, `chapter_07/evaluation.py`, `chapter_18/data_pack.py`
