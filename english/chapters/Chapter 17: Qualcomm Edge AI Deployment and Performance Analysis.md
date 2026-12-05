# Chapter 17: Qualcomm Edge AI Deployment and Performance Analysis

Model inference falls from 40 ms to 10 ms, yet the complete photography workflow falls only from 100 ms to 70 ms. The acceleration is real, but capture, preprocessing, and display still take time. Deployment can also change numerical results: misordered input channels, quantization saturation, and backend fallback affect outputs. This chapter puts the same task, the same input, numerical comparisons, and stage timing before tool operations. First establish correct execution of the same task, then determine where it becomes faster.

**Learning objectives**

1. Freeze the model, domain, versions, target, and operators, and compare reference, converted, and quantized outputs.
2. Calculate quantization error, organize independent calibration data, and record the actual backend and fallback.
3. Separate model execution, transfer, queuing, and end-to-end time, reporting warmup, repetitions, and resources.

The six theory sections take 15/15/20/15/10/15 minutes, totaling 90 minutes. L17 takes about 4 hours; introductory reading and guidance in week 15 cover the core work, with additional ablations for graduate students. T0 runs an executable host CPU integer-emulation and quantization check without a phone, while T1 deploys real PyTorch-to-ONNX computational photography models (`QuickSRNet-2×` and `LowLightUNet`) directly onto a Qualcomm Android device (`p26`, Snapdragon `VIENNA`, `Adreno 622`, Android 16 API 36) using ONNX Runtime Android `1.29.0` and Qualcomm AI Engine Direct (`QNN Runtime 2.42.0`). Optional cloud profiling via Qualcomm AI Hub requires no account for the core local-device lab.

Prerequisites: Chapter 7 measurement, Chapter 13 model/phase, Chapter 14 RAW boundary and Chapters 15–16 ownership. Allow 60–90 minutes reading and four hours for the combined quantization, native C++17, and live Qualcomm QNN deployment lab. Both host Python/C++17 verification and real on-device Qualcomm `p26` execution (`CPU`, `QNN Adreno 622 GPU`, `W8A8`, `W8A16`, operator-fallback profiling, and 45-second sustained thermal runs) are verified with archived datasets and checksums.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_17/`](../companion/chapter_17/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_17)) — core modules [`deployment.py`](../companion/chapter_17/deployment.py), [`export_imaging_models.py`](../companion/chapter_17/export_imaging_models.py), [`native_backend.cpp`](../companion/chapter_17/native_backend.cpp), [`native_conversion.py`](../companion/chapter_17/native_conversion.py), [`run_qnn_p26.py`](../companion/chapter_17/run_qnn_p26.py); lab runner [`run_lab_l17.py`](../companion/chapter_17/run_lab_l17.py); device capture and analysis [`analyze_ch17.py`](../companion/chapter_17/analyze_ch17.py).
- **Captured data (in this repository):** [`english/data/captures/ch17_p26/`](../data/captures/ch17_p26/) — lightweight summaries, CSVs, and metadata from the Qualcomm `p26` reference phone; read the [Chapter 17 real-device report](../data/captures/ch17_p26/CH17_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 17 dataset folder (`ch17_p26`)](https://drive.google.com/drive/folders/1sUz571wc0aiI8ZkW03UxcY_hYPzKpcaN) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 17.1 The Teaching Model, Input Domain, and Reference Output

### 17.1.1 Fix the task and model source

Determine the task, scale, target instant, and artifact before deployment. L17 reuses L13's trained 40-parameter, four-phase convolution head. It does not retrain or select a larger model during deployment testing. Save weights, inputs, domains, shapes, and output processing. This book's independently generated data establishes the teaching data's provenance; licenses for real model weights require separate checking.

**Worked example 17-1: False acceleration from changing the task.** The original model performs 2× SR, while a new route only denoises at the original resolution. Lower execution time is not acceleration of the same SR task. Input size, output resolution, color, and display must match. If the task is reduced, describe it as another option with a quality/resource tradeoff.

### 17.1.2 RAW, RGB, YUV, and layout

Model inputs have channels, layouts, and normalization. Chapter 14's hybrid RAW route includes the conventional baseline B and features; deploying only output weights W does not complete the task. Fix YUV conversion, RGB range, and four-phase output placement separately. Successful execution does not guarantee correct output semantics.

**Worked example 17-2: Correct dimensions, wrong layout.** Four outputs [0.1, 0.2, 0.3, 0.4] must occupy the top-left, top-right, bottom-left, and bottom-right positions of a 2×2 block. Transposing channels can preserve dimensions and the set of values while changing the pattern. After shape checking, compare points or grids; comparing means is insufficient.

**Reasoning and transfer.** Writing 00, 01, 10, 11 places values 0.1, 0.2, 0.3, 0.4 in row-major 2×2 order. Swapping 01/10 changes spatial output while keeping histogram/mean unchanged. Transfer: use an asymmetric grid and compare coordinates instead of only tensor averages.

### 17.1.3 Numerical and task references

The floating-point reference is the original model's actual output, used to check conversion consistency. The task reference is the corresponding high-resolution target, used to check reconstruction quality. These references differ. Small quantized-versus-float error does not prevent the original model from reconstructing incorrect detail. Deployment consistency is not scene correctness.

**Worked example 17-3: Consistent and jointly wrong.** Both floating-point and quantized models output 0.4 while the true target is 0.7. Inter-model error is 0 and task squared error is 0.09. L17 saves reference outputs and target evaluation separately so both relationships are visible. Python floating point uses double precision on this host; it is not evidence of execution on an FP32 device.

**Reasoning and transfer.** Inter-model difference is 0.4 − 0.4 = 0; each error against target 0.7 is −0.3 and its square is 0.09. Transfer: report numerical fidelity and task quality as separate columns after quantization.

### 17.1.4 Artifacts and reproducible inputs

Input tensors, models, and outputs have checksums. Save color transformations and cropping before and after execution. Start with fixed files before connecting a live camera, avoiding simultaneous changes in capture, model, backend, and display. A live application reuses Chapter 16's frame numbers and actual metadata; outputs cannot be associated arbitrarily by callback order. Figure 17-1 shows how references and deployment artifacts are linked.

![Two different comparisons for a deployed model](../figures-en/ch17/reference.svg)

*Figure 17-1: Two different comparisons for a deployed model. Comparing the quantized output with the floating-point reference checks only conversion and quantization fidelity; comparing an output with the target checks task quality.*

## 17.2 Versions, Targets, Operators, and Conversion

### 17.2.1 What conversion means

Export, conversion, compilation, and execution are different stages. Supported frameworks, formats, shapes, and precisions depend on the converter version. QNN/AI Engine Direct and related QAIRT documentation provide specific workflows; commands and artifacts cannot be guessed across versions. This chapter provides verification steps, with target commands filled in after the environment is frozen.

L17 converts the model into this book's book-sr-v1 JSON artifact, validates its operator list, shape, domain, and scale, then executes it on the CPU using the standard library. This is a reproducible T0 serialization/execution exercise, not QNN, ONNX, or DLC conversion. The target SDK is absent from this environment, and its execution logs have not been fabricated.

### 17.2.2 Version cards and support checks

Record the training/export framework, model format, SDK/converter, runtime, device/system, backend, operators, inputs/outputs, and compiler options. Check dynamic shapes, layouts, quantization, and unsupported operators individually. A shared model name does not make version information unnecessary.

**Worked example 17-4: Successful export is not successful deployment.** A host produces an artifact, but the device lacks the matching runtime or operator. Target execution remains incomplete. Record successful stages and failure conditions, then choose a supported small model or reasonable replacement. After replacement, repeat comparisons on the same inputs rather than inheriting the original numerical results.

### 17.2.3 Unsupported operators and alternatives

Use logs to locate the unsupported operator/shape before deciding what to adjust. Different padding, upsampling, or nonlinearities change outputs. Even when execution becomes possible, verify the complete path. Automatic fallback may complete the task while changing execution resources and cost; record the actual route.

The teaching artifact supports only replicated-boundary 3×3 patches, linear output, and 2× phase placement. Unknown operators or scales immediately cause an error rather than being ignored. This rejection test teaches students to turn gaps into explicit results instead of silently generating incorrect images.

### 17.2.4 Artifact and input consistency

Weight hashes, model schema, conversion configuration, and input hashes form a minimal reproduction chain. L17 reads the committed L13 weights and fixes calibration and test seeds. Reload the artifact and compare it with the original reference. Conversion conclusions require numerical differences for identical inputs and outputs; visual screenshots do not replace array checking.

The target device also requires library/context versions, backend initialization, and execution logs. Downloadable source or tools do not establish target execution. Report success and missing capability separately. P03 should retain the CPU route as an explainable reference, and must not label CPU results as NPU results when the target fails.

## 17.3 Quantization, Calibration, and Error

### 17.3.1 Uniform quantization and rounding

The teaching quantizer explicitly specifies scale, zero-point, integer range, and rounding (Equation (17-1)):

$$
q=\mathrm{clip}(\mathrm{round}(x/s)+z,q_{\min},q_{\max}),\qquad \hat x=s(q-z),\quad s>0.\tag{17-1}
$$

x, s, and the dequantized value occupy the same numerical domain; z and q are integers. This chapter rounds halfway cases away from zero. Real tools may use other conventions, so Python's default round cannot be substituted without checking ties. Clipping follows rounding and the offset; out-of-range error is no longer bounded by half a scale step.

**Worked example 17-5: Ordinary error.** With s = 0.02, z = 128, and uint8 range 0–255, x = 0.134 gives x/s = 6.7, rounds to 7, yields q = 135, and dequantizes to 0.14. Absolute error is 0.006.

**Reasoning and transfer.** Here x/s = 6.7 rounds to 7, adding 128 gives 135, and dequantization gives 0.02 × 7 = 0.14 (error 0.006). Transfer: use x = 0.13 at a half tie and compare legacy away-from-zero with T17 ties-to-even; they select 7 and 6 respectively.

**Worked example 17-6: Saturation.** With the same configuration and x = 3, unclipped q is 278, clipped q is 255, and dequantization gives 2.54, for error 0.46. The half-step of 0.01 is not a bound on saturation error.

**Reasoning and transfer.** Here x/s = 150 and the offset value 278 exceeds 255; clipping yields output 0.02 × 127 = 2.54 (error 0.46). Transfer: count clipped samples and identify whether calibration range or input contract changed.

### 17.3.2 Weight and activation granularity

Per-tensor quantization uses one scale; per-channel quantization must specify the axis and scale shape. L17 uses uint8 activations with zero-point 0 and scale equal to the maximum positive calibration value divided by 255. Weights use symmetric int8 for each of four output channels, range −127–127, zero-point 0, and per-channel maximum absolute value divided by 127. Bias remains floating point, so this is not entirely integer deployment.

**Worked example 17-7: Integer accumulation.** Input q=100 with zero-point 0 and weight q=−10 produce integer product −1000. With activation scale 0.01 and weight scale 0.002, the dequantized product is −0.02, followed by floating-point bias in the same domain. Offsets, scales, and channels cannot be omitted. The maximum magnitude of nine integer products is 9×255×127=291465, theoretically within int32 for this small model; the actual program uses Python integers.

**Reasoning and transfer.** Integer dot product −1000 multiplied by (0.01 × 0.002) gives −0.02. Nine unsigned 8/signed 8 products bound absolute sum at 291465; T17 hidden head 16×127²=258064. Transfer: enlarge the reduction dimension and verify accumulator range before retaining int32.

### 17.3.3 Calibration is not tuning on test data

Calibration uses representative development inputs; tests cannot determine the range. L17 uses independent calibration seeds 401/403/407 and test seeds 307/311/313, with weights from the original training artifact. Although seeds differ, the data share synthetic structure; this does not establish coverage of real camera distributions.

Generate ranges separately from normal calibration and calibration brightness scaled to 0.3, keeping tests unchanged. The latter may clip bright inputs, exposing calibration mismatch. Do not repair it by reading test maxima. Adapting to real illumination requires new development and independent-test protocols; converting old tests into calibration while still calling them independent is invalid.

### 17.3.4 Error, color, and image quality

Record tensor MAE, maximum error, task MSE, and local color/structure separately. A small mean may hide saturation regions, while maximum error may concentrate at a few boundaries. Interpret both with ROIs and valid regions. L17's maximum absolute difference uses the complete output, while MSE uses the common HR region with a two-pixel border removed; explain the different denominators.

Quantization is not always faster; Python integer emulation may be slower. It verifies numerical mechanisms rather than real hardware acceleration. Viewing PNGs are clipped to 0–1, but array errors retain original values. Real RGB color requires fixed domains and display; the scalar model provides no color-difference ground truth. Figure 17-2 illustrates quantization and clipping.

![Uniform quantization, drawn with a coarse step for visibility](../figures-en/ch17/quantization.svg)

*Figure 17-2: Uniform quantization, drawn with a coarse step for visibility. Inside the representable range, the error is at most half a step (s/2); outside it, values are clipped and the error keeps growing.*

Figure 17-3 illustrates calibration and calibration mismatch.

![Why calibration data must be representative](../figures-en/ch17/calibration.svg)

*Figure 17-3: Why calibration data must be representative. Calibrating on dark images (range scaled to 0.3×) clips the bright tail of the test activations, whereas normal calibration (maximum ≈ 0.98) covers it.*

## 17.4 AI Engine Direct/QNN and Available Backends

### 17.4.1 Official tools and environments

Qualcomm's AI Engine Direct (`QNN`) provides a unified runtime across Snapdragon CPU, Adreno GPU (`libQnnGpu.so`), and Hexagon Tensor Processor (`libQnnHtp.so` + architecture-specific Hexagon stubs/skels). In this chapter's T1 companion suite (`english/companion/chapter_17/`), PyTorch imaging models are exported to static-shape ONNX (opset 17), statically quantized into QDQ `W8A8` and `W8A16` graphs, and executed on real Qualcomm `p26` hardware via ONNX Runtime Android QNN (`1.29.0`) paired with the public `com.qualcomm.qti:qnn-runtime:2.42.0` package.

For any target device, first confirm compatibility of runtime libraries, platform permissions, and operators, then compare every candidate backend on identical saved inputs. Never assume that every Snapdragon device exposes every backend to unprivileged applications: as Section 17.6.5 demonstrates on `p26`, `libQnnGpu.so` executes 100% natively on `Adreno 622` inside an unprivileged APK, whereas `libQnnHtp.so` (`Hexagon HTP V81`) hits the Android 16 SELinux `/dev/fastrpc-cdsp` (`system:system`) access boundary and must be logged as unavailable rather than silently relabeled.

### 17.4.2 Requested and actual execution

Save requested_backend and actual_backend, listing initialization failure and automatic fallback separately. Report CPU execution as CPU execution, rather than inheriting the requested label. Partial operator fallback requires actual partition and transfer records; measuring only the accelerated portion is not the complete model cost.

**Worked example 17-8: Performance after fallback.** Requested HTP initialization fails and CPU execution takes 12 ms. The correct conclusion is “CPU fallback: 12 ms; HTP unverified, ” not “HTP inference: 12 ms.” This lab explicitly requests CPU execution and runs Python floating-point inference or integer emulation; the failed-HTP scenario is a separate teaching example. Device fields are empty and hardware logs are not simulated.

### 17.4.3 Comparing backends on identical inputs

Fix model, scale, domain, input, and output processing across backend comparisons. Time initialization, copying, synchronization, and execution separately. Mixed precision introduces numerical differences; retain unsupported configurations as unavailable. If a model changes to make it runnable, reevaluate it as a new artifact.

A target protocol includes conversion commands/versions, output artifacts, device libraries, actual-backend logs, errors, and timing distributions. One successful image does not establish sustained operation. Lifecycle management and error recovery still rely on Chapter 16's basic data flow.

### 17.4.4 Value and limitations of the CPU alternative

The T0 CPU reference covers provenance, input contracts, calibration, errors, synchronous timing, and stage budgets while making capability gaps explicit. It cannot establish QNN conversion or NPU performance. Hardware availability is not itself a reason to add or deduct marks; assess whether tasks and evidence match.

P03 freezes a CPU reference before adding the real target. If the final results cover only CPU, state which project goals were met and which were not. P04 can investigate calibration mismatch without a device. Explicit gaps give subsequent measurements concrete targets.

## 17.5 Optional AI Hub Validation and Local Timing

### 17.5.1 Boundaries of remote tasks

Official AI Hub Workbench inference/profiling material describes model validation in target environments. Remote devices, versions, compilation, and execution conditions differ from a local Camera2 application. Retain task configuration and returned artifacts in reports. Check the terms governing uploaded data and models; this core lab does not require remote services.

**Worked example 17-9: What a remote 3 ms means.** A remote report gives model time of 3 ms; this is not local photography latency of 3 ms. The local application also includes capture, preprocessing, transfers, queues, and display. Network time applies only if the application actually calls a remote service. Put remote profiling and local events in separate tables; the smaller value cannot replace the other measurement boundary.

### 17.5.2 Synchronous completion points

Returning from asynchronous submission does not mean computation has finished. Define the completion event to wait for before timing, or the measurement may cover only command queuing. This chapter's CPU functions return synchronously, with boundaries immediately before and after the call; no device asynchrony is hidden. Initialization, artifact loading, and array generation are excluded from repeated kernel timings.

**Worked example 17-10: Measuring submission only.** Submission takes 0.2 ms and execution/waiting takes 8 ms. Timing only the 0.2 ms return underestimates task cost. If the application supports pipeline overlap, report throughput and responsiveness separately; waiting cannot disappear from every metric. Chapter 15's event model provides the distinction.

### 17.5.3 Warmup and repeated distributions

L17 records the first call separately, then performs 10 warmups and 100 measured calls, saving each sample. The median and nearest-rank P90 use a fixed denominator; reporting only the minimum is insufficient. The first call excludes process startup/model loading, so it is called first-call rather than complete cold start.

**Worked example 17-11: The P90 position.** For 100 sorted times, nearest-rank P90 is the 90th value, not the maximum or the 10th. Interpolated quantile implementations may differ; specify the protocol. CPU temperature is not measured and thermal-state fields are empty. A short 100-call loop does not establish long-term thermal stability.

**Reasoning and transfer.** Nearest-rank P90 of 100 sorted values selects index 89. T17 NumPy interpolates .9 quantile; native 1000-call code uses upper index 900. Transfer: specify these distinct rules or recompute from saved samples before comparing tails.

### 17.5.4 Sustained performance and resources

Sustained execution requires a duration, task frequency, thermal state, power tools, and repetitions. Short kernel timings do not support battery-life or sustained-frame-rate claims. Estimate inputs/outputs, weights, temporaries, and queues separately. Real Python memory requires measurement tools rather than substitution of theoretical float32 payloads.

The program separates timing from deterministic quality files. Quality and artifacts should match across reruns while timings naturally vary. Reports read all samples and retain failures/fallback. Without real devices, leave resource fields empty with a pending-measurement protocol instead of generating attractive numbers.

## 17.6 Camera Integration, Transfer, Pre/Postprocessing, and Resource Tradeoffs

### 17.6.1 Limits on serial acceleration

**Worked example 17-12: The complete workflow.** Capture 20, preprocessing 10, inference 40, and postprocessing/display 30 ms total 100 ms. Reducing inference alone to 10 ms gives 70 ms total, for speedup 100/70≈1.43. Even ideal zero-time inference leaves 60 ms, limiting speedup to 100/60≈1.67. This is a serial teaching budget, not measured camera performance or video throughput.

**Reasoning and transfer.** Fixed cost 20+10+30=60 ms. Fourfold inference acceleration gives 60+10=70 ms and 100/70≈1.42857; zero inference leaves 60 ms and limit 1.66667. Transfer: model overlap/shared resources with Chapter 15 rather than apply this serial formula to video throughput.

$$
S=\frac{T_{\rm fixed}+T_{\rm infer}}{T_{\rm fixed}+T_{\rm infer}/a},\qquad S_{\max}=\frac{T_{\rm fixed}+T_{\rm infer}}{T_{\rm fixed}}.\tag{17-2}
$$

a is the inference speedup factor, with consistent units for T. Pipeline overlap, queuing, and display scheduling change the model and require actual events. A CPU function whose boundary excludes capture cannot be called complete end-to-end photography.

### 17.6.2 Integrating the frame contract

Start with Chapter 16's fixed frames and actual metadata. Save model input tensors and check the CPU reference first, then connect the target backend, and finally handle live queues. Every output retains its source frame number and target instant; asynchronous results cannot be paired by return order. Real drop policies and queue capacities affect responsiveness and content.

Preprocessing, copying/RPC, inference, postprocessing, and display each have events. Faster models may not improve complete response if queues accumulate. Retain closing and failure recovery; omitting resource reclamation for measurement and reporting short-term success is insufficient.

### 17.6.3 Single-factor optimization under quality constraints

Change only calibration, backend, copying, or queue policy at one time while fixing model task and input. Reduced copying requires checking values and ownership; precision changes require error/ROI checks; fewer frames require reevaluation of reconstruction quality. Report full-workflow metrics together with quality, peak memory, and failures.

A faster option that violates a quality threshold is not the best usable option. Freeze thresholds during development instead of relaxing them after testing. An unavailable backend is a result. Specify the scope of the CPU alternative rather than hiding all gaps as “implementation details.”

### 17.6.4 A reproducible deployment card

Deliver model sources, versions, input domains, calibration, conversion, actual backend, errors, distributions, complete events, and resources. Real devices additionally require model/system, libraries, profiler node-provider counts, and sustained thermal conditions — as verified on Qualcomm `p26` in Section 17.6.5 and Lab L17.

### 17.6.5 Live Qualcomm `p26` Edge AI Deployment: `QuickSRNet-2×`, `LowLightUNet`, `W8A16`, Operator-Fallback Surgery, and Thermal Stability

**In plain terms.** Two small image-enhancement networks were run on a real Qualcomm phone to test this chapter's deployment rules. Five results matter most. (1) The Adreno GPU ran the super-resolution model about 3.3× faster than one CPU core, with numerically identical output. (2) 8-bit activations (W8A8) are fast but add visible error, especially in dark regions; 16-bit activations (W8A16) are about 34× more accurate but need the Hexagon NPU to be fast, and an ordinary app could not open the NPU on this phone, which the log records instead of hiding. (3) Calibrating quantization on images that are too dark clips the highlights, and PSNR falls to about 7 dB. (4) Two unsupported operators pushed part of the model back to the CPU and made it slower than the CPU alone; replacing them restored a 3.9× speedup. (5) Because capture and pre- and post-processing take about 70 ms, a 3.3× faster model shortens the whole frame by only about 2.2×. Read Table 17-1 with these five points in mind.

To verify Sections 17.1–17.6 on real Qualcomm silicon, two compact computational photography CNNs were trained and exported from PyTorch `2.8.0` to static-shape ONNX (opset 17) via [`export_imaging_models.py`](../companion/chapter_17/export_imaging_models.py) using the bright real `p26` color-and-grayscale chart (`p26_chart_ref.png`), then executed on Qualcomm `p26` (`Snapdragon VIENNA`, `soc_id = 669`, `Cortex-A78 + 4×A55`, `Adreno 622 v1`, Android 16 API 36) through [`run_qnn_p26.py`](../companion/chapter_17/run_qnn_p26.py) and `QnnBenchActivity.java` bundling ONNX Runtime Android QNN `1.29.0` + Qualcomm QNN Runtime `2.42.0`:

1. **Backend × Precision Matrix (`17A`, `QuickSRNet-2×`, `256×256×3 → 512×512×3`, `41,356` params, `DepthToSpace`):**
   - **ARM64 CPU `FP32`:** `253.49 ms` (1-thread) and `217.54 ms` (4-thread), bit-exact to host PyTorch (`PSNR vs. FP32 = 120.0 dB`, `MAE = 1.93×10⁻⁸`).
   - **Qualcomm QNN Adreno 622 GPU (`libQnnGpu.so`, `100% QNN`):** **`77.36 ms`** median (`80.78 ms` P90, `12.93 fps`) — **`3.28×` faster than CPU 1T** and **`2.81×` faster than CPU 4T FP32**, while preserving bit-exact FP32 fidelity (`PSNR vs. FP32 = 120.0 dB`, `MAE = 2.04×10⁻⁸`, Figure 17-4a). First-session OpenCL kernel compilation cost was `init = 615.7 ms`, illustrating why compilation must be separated from steady-state inference timing.
   - **Quantized `W8A8` vs. `W8A16` and Dark-Calibration Mismatch:** On `p26`, static QDQ `W8A8` (`uint8` activations, per-channel `int8` weights) cut 4-thread CPU latency to **`71.86 ms`** (`3.03×` vs. CPU FP32) at `PSNR vs. FP32 = 56.75 dB` (`MAE = 0.31 DN`, `MaxAbs = 1.35 DN`). Switching to **`W8A16`** (`uint16` activations + `int8` weights) improved numerical fidelity by **`+30.6 dB` (`PSNR vs. FP32 = 87.36 dB`, `MAE = 0.009 DN` — `33.8×` lower error than `W8A8`)**, but ran at `218.74 ms` on ARM64 CPU because general-purpose CPUs lack native `u16×s8` SIMD kernels — demonstrating why imaging pipelines need dedicated Hexagon HTP hardware to execute `W8A16` fast. Calibrating `W8A8` on a `0.25×` dark-scaled set caused severe bright-patch saturation on the normal-brightness `p26` chart, collapsing `PSNR vs. FP32` from **`56.75 dB` to `6.95 dB`** (`MAE = 97 DN`, `MaxAbs = 183 DN`, Figure 17-5a–c).
   - **Explicit Platform Access Boundaries (`QNN HTP V81` and `NNAPI`):** Requesting `NNAPI` failed cleanly (`NNAPI_INIT_FAILED`: binary built without legacy NNAPI). Inspecting `Hexagon HTP` revealed that QNN 2.42 selected `libQnnHtpV81Stub.so` for `VIENNA` (`soc_id 669`), but `/dev/fastrpc-cdsp` is owned by `system:system` (`crw-rw-r--`) under Android 16 SELinux `Enforcing`, preventing unprivileged APKs from opening an `IDspService` CDSP session. Following Section 17.4.2, `QNN_HTP_V81` is logged explicitly as `UNAVAILABLE_PERMISSION_BOUNDARY` rather than silently misreported.
2. **Low-Light Shadow Quantization (`17B`, `LowLightUNet`, `256×256×3 → 256×256×3`, `53,307` params):** On a `0.2×` darkened noisy `p26` chart input, `QNN Adreno 622 GPU` (`88.01 ms`, `100% QNN`) matched PyTorch FP32 (`120.0 dB`). Comparing integer paths, **`W8A16` achieved `68.01 dB` vs. FP32 and `0.054 DN` shadow (`Y < 0.25`) MAE — `7.0×` lower shadow error than `W8A8`** (`54.79 dB`, `0.379 DN` shadow MAE, Figure 17-5d–f), confirming why 16-bit activations are critical for dark computational photography scenes.
3. **Operator-Fallback Surgery on Qualcomm QNN GPU (`17C`):** Replacing `bilinear Resize` and plain `Conv+ReLU` in `QuickSRNet-2×` with `bicubic Resize` + `InstanceNorm2d` (`quicksr_fallback.onnx`) forced ONNX Runtime to split execution into a **hybrid `1 QNN + 1 CPU` partition**, driving median latency to **`317.52 ms`** (`393.26 ms` P90) — **slower than 1-thread CPU (`253.49 ms`)** because of CPU fallback plus host↔GPU copy overhead! Rewriting those two ops back to `bilinear Resize + DepthToSpace` restored **`100% QNN GPU`** execution at **`81.45 ms`** (`84.57 ms` P90) — a **`3.90×` real speedup** from operator surgery alone (Figure 17-4b).
4. **Complete End-to-End Photography Budget (`17D`):** Combining Chapter 16's real `p26` `Camera2` YUV acquisition (`60.48 ms`) with Chapter 17's measured on-device `YUV→NCHW` preprocessing (`2.56 ms`) and `NCHW→ARGB` postprocessing (`7.46 ms`) yields `T_fixed = 70.50 ms`. Accelerating `QuickSRNet-2×` inference by `3.28×` (`253.49 → 77.36 ms` on Adreno 622 GPU) reduces total frame time from **`323.99 ms` to `147.86 ms` (`2.19×`)**, bounded by Equation (17-2)'s Amdahl ceiling of **`70.50 ms` (`4.60×`)** even for zero-time inference (Figure 17-4c).
5. **Sustained 45-Second Thermal Stability (`17E`):** Under 45 seconds of continuous `QuickSRNet-2×` inference on `p26`, **Qualcomm Adreno 622 QNN GPU** completed **`574` frames (`12.76 fps`, `2.42×` higher sustained throughput)** with `gpu-max-virtual` peaking at `38.4 °C`, whereas **4-thread ARM64 CPU** completed only **`237` frames (`5.27 fps`)** while heating `cpu-max-virtual` to **`45.3 °C`** (Figure 17-6).

Table 17-1 summarizes the measured on-device deployment matrix.

*Table 17-1: Real on-device Qualcomm `p26` (`Snapdragon VIENNA`, ORT `1.29.0` + QNN `2.42.0`) computational photography deployment matrix.*

| Experiment & Case | Model / Task | Actual Backend (Profiler Verified) | Median / P90 (ms) | PSNR vs. FP32 (dB) | MAE vs. FP32 (8-bit DN) | Key Deployment Takeaway |
|---|---|---|---|---|---|---|
| **17A** `sr_cpu_1t_fp32` | `QuickSRNet-2×` | `CPU_1T_FP32` (10 CPU nodes) | `253.5 / 269.8` | `120.0` | `<1e-4` | Single-thread FP32 baseline |
| **17A** `sr_cpu_4t_fp32` | `QuickSRNet-2×` | `CPU_4T_FP32` (10 CPU nodes) | `217.5 / 231.6` | `120.0` | `<1e-4` | 4-thread CPU scales modestly (`1.17×`) |
| **17A** `sr_qnn_gpu_adreno622` | `QuickSRNet-2×` | `QNN_GPU_ADRENO622` (**100% QNN**) | **`77.4 / 80.8`** | **`120.0`** | **`<1e-4`** | **`3.28×` vs. CPU 1T, bit-exact FP32** |
| **17A** `sr_cpu_4t_w8a8` | `QuickSRNet-2×` | `CPU_4T_W8A8` (15 CPU nodes) | `71.9 / 72.6` | `56.75` | `0.31` | Fast ARM64 INT8, `0.31 DN` error |
| **17A** `sr_cpu_4t_w8a8_darkcal` | `QuickSRNet-2×` | `CPU_4T_W8A8` (0.25× dark cal) | `70.7 / 71.4` | **`6.95`** | **`97.1`** | Calibration mismatch clips highlights (`MaxAbs 183 DN`) |
| **17A** `sr_cpu_4t_w8a16` | `QuickSRNet-2×` | `CPU_4T_W8A16` (42 CPU nodes) | `218.7 / 224.1` | **`87.36`** | **`0.009`** | `33.8×` lower error than `W8A8`; needs HTP for speed |
| **17A** `sr_qnn_htp_v81` | `QuickSRNet-2×` | `UNAVAILABLE_PERMISSION_BOUNDARY` | `—` | `—` | `—` | `/dev/fastrpc-cdsp` `system:system` (SELinux Enforcing) |
| **17B** `ll_qnn_gpu_fp32` | `LowLightUNet` | `QNN_GPU_FP32` (**100% QNN**) | **`88.0 / 91.7`** | `120.0` | `<1e-4` | `1.63×` faster than CPU 4T (`143.5 ms`) |
| **17B** `ll_cpu_4t_w8a8` / `w8a16` | `LowLightUNet` | `CPU_4T_W8A8` vs. `CPU_4T_W8A16` | `53.9` / `159.8` | `54.8` / **`68.0`** | `0.37` / **`0.08`** | **`W8A16` cuts shadow (`Y<0.25`) MAE `7.0×` (`0.05 DN`)** |
| **17C** Fallback surgery | `QuickSR-Fallback` → `QuickSR` | `HYBRID (1 QNN, 1 CPU)` → `100% QNN` | `317.5` → **`81.5`** | `—` | `—` | **Eliminating CPU fallback yields `3.90×` speedup** |
| **17E** 45 s sustained | `QuickSRNet-2×` | `CPU 4T` vs. `QNN Adreno 622 GPU` | `5.27` vs. **`12.76 fps`** | `—` | `—` | **`2.42×` frames (`574` vs. `237`), GPU peak `38.4 °C`** |

![Real Qualcomm p26 (Snapdragon VIENNA, ORT 1.29.0 + QNN 2.42.0) performance measurements](../figures-en/ch17/ch17_qnn_backends_p26.png)

*Figure 17-4: Real Qualcomm `p26` (`Snapdragon VIENNA`, ORT `1.29.0` + QNN `2.42.0`) performance measurements. (a) `QuickSRNet-2×` median inference across CPU FP32/W8A8/W8A16 and `QNN Adreno 622 GPU`. (b) Operator-fallback surgery: rewriting `bicubic Resize + InstanceNorm2d` (`317.5 ms` hybrid `1 QNN + 1 CPU`) to `bilinear + DepthToSpace` (`81.5 ms`, `100% QNN`) delivers a `3.90×` speedup. (c) Real end-to-end photography latency combining Chapter 16 `Camera2` acquisition (`60.48 ms`) with Chapter 17 pre/infer/post stages, confirming Equation (17-2)'s Amdahl ceiling (`70.5 ms`, `4.60×`).*

![Numerical and visual fidelity verified on pulled on-device p26 float32 output tensors](../figures-en/ch17/ch17_quant_fidelity_p26.png)

*Figure 17-5: Numerical and visual fidelity verified on pulled on-device `p26` float32 output tensors. (a–c) `QuickSRNet-2×`: `QNN Adreno 622 GPU` matches PyTorch FP32 (`120.0 dB`), `W8A16` cuts error `33.8×` vs. `W8A8` (`87.36` vs. `56.75 dB`), and `0.25×` dark calibration visibly clips bright chart patches (`6.95 dB`, `MaxAbs = 183 DN`). (d–f) `LowLightUNet`: `W8A16` recovers the darkened noisy `p26` chart with `7.0×` lower shadow (`Y < 0.25`) error (`0.05 DN`) than `W8A8` (`0.38 DN`).*

![Sustained 45-second QuickSRNet-2× execution on Qualcomm p26](../figures-en/ch17/ch17_thermal_sustained_p26.png)

*Figure 17-6: Sustained 45-second `QuickSRNet-2×` execution on Qualcomm `p26`. (a) `QNN Adreno 622 GPU` sustains `12.76 fps` (`574` frames) versus `5.27 fps` (`237` frames, `2.42×`) on 4-thread ARM64 CPU. (b) On-chip `/sys/class/thermal/` telemetry showing `cpu-max-virtual` reaching `45.3 °C` during CPU inference while `gpu-max-virtual` stays at `34.1–38.4 °C` during GPU offload.*

**Worked example 17-13: Device example—reporting an HTP permission boundary and diagnosing QNN GPU operator fallback on Qualcomm `p26`.** On the real Qualcomm `p26` (`Snapdragon VIENNA`, `soc_id 669`, Android 16 SELinux `Enforcing`), requesting `libQnnHtp.so` selects `libQnnHtpV81Stub.so`, but `/dev/fastrpc-cdsp` is restricted to `system:system` (`crw-rw-r--`), so the deployment card logs `QNN_HTP_V81: UNAVAILABLE_PERMISSION_BOUNDARY` rather than substituting CPU numbers. On the accessible `QNN Adreno 622 GPU` backend (`libQnnGpu.so`), running `quicksr_fallback.onnx` (`bicubic Resize + InstanceNorm2d`) triggers a hybrid `1 QNN + 1 CPU` partition taking `317.52 ms` — slower than 1-thread CPU (`253.49 ms`). Rewriting those two operators to `bilinear Resize + DepthToSpace` achieves `100% QNN` at `81.45 ms` (`3.90×` faster). Combining Chapter 16's `Camera2` YUV acquisition (`60.48 ms`), `2.56 ms` preprocessing, `77.36 ms` `QNN GPU` inference, and `7.46 ms` postprocessing gives `T_fixed = 70.50 ms` and total latency `147.86 ms` (`2.19×` faster than `323.99 ms` on CPU 1T; Amdahl ceiling `323.99 / 70.50 = 4.60×` by Equation 17-2). Classroom question: why did `quicksr_fallback.onnx` run slower on hybrid `QNN GPU + CPU` (`317.5 ms`) than on pure `CPU 1T` (`253.5 ms`), and what single profiler field exposes that root cause? Figure 17-7 summarizes model and workflow acceleration.

![The limit on end-to-end speedup (Worked example 17-12)](../figures-en/ch17/latency.svg)

*Figure 17-7: The limit on end-to-end speedup (Worked example 17-12). With 60 ms of fixed capture, pre-processing, and post-processing, a 4× faster model gives only 1.43× overall, and even zero-time inference caps the speedup at 1.67×.*

Figure 17-8 shows timing and backend evidence.

![A trustworthy timing protocol: record the cold first call separately, run untimed warmups, time 100–1000 calls and report P50 and P90, and record the actual…](../figures-en/ch17/timing.svg)

*Figure 17-8: A trustworthy timing protocol: record the cold first call separately, run untimed warmups, time 100–1000 calls and report P50 and P90, and record the actual backend, scope, SDK version, and hashes. Never report CPU-fallback timings as NPU performance.*

## Chapter Summary and Comprehension Check

Deploying a model starts by freezing what it computes: the task, the input domain and layout, the reference output, and artifact hashes. Export, conversion, compilation, and execution are separate stages, and unsupported operators and silent fallbacks must be found in the logs. Quantization maps values to integers with a scale and a zero-point; error comes from rounding and from clipping outside the calibrated range, so calibration must use representative development data, never test data. Always record both the requested and the actual backend (CPU, GPU, or HTP), time synchronously completed work with warmup and repeated runs, and report distributions and sustained thermal behavior. Inference is only one part of the end-to-end budget, alongside capture, transfer, and pre- and post-processing.

After completing this chapter, answer the following without looking at the text:

1. Given a scale and a zero-point, how large can the rounding error be, and where does clipping error appear?
2. Your app reports that a model "runs on the NPU". What evidence shows which backend actually executed each operator?
3. In Worked example 17-12, why does halving inference time not halve end-to-end latency?

## 17.7 Classroom Exercises and Homework

Classroom activities are interleaved with the 90-minute lecture. Predict first, then check using small arrays or a program. Table 17-2 lists the classroom activities.

*Table 17-2: Chapter 17 classroom activities interleaved with the 90-minute lecture (predict first, then check).*

| Activity | Section | Student activity | Observable artifact |
|---|---|---|---|
| E01 Check the same task | 17.1, 17.2 | Check RGB/RAW, layout, normalization, and output differences | Model contract and version card |
| E02 Quantization by hand | 17.3 | Quantize/dequantize x=0.134 and x=3 and calculate error | Rounding/clipping calculation table |
| E03 Calibration leakage | 17.3 | Replace test-selected ranges with independent calibration | Grouping and calibration checklist |
| E04 Backend evidence | 17.4, 17.5 | Examine claims about conversion success, remote reports, and CPU fallback | Actual-execution/gap card |
| E05 Acceleration limit | 17.6 | Calculate 100→70 ms and the zero-inference limit; mark omitted costs | Stage timing and optimization predictions |

H01–H06 are core homework; H07–H08 are research extensions. Graduate students also provide ablations and evidence. Answer keys are provided to instructors separately. Table 17-3 lists the homework problems.

*Table 17-3: Chapter 17 homework problems (H01–H06 core; H07–H08 research extensions).*

| Question/type | Task | Assessment focus |
|---|---|---|
| H01/Concept | Distinguish task ground truth, floating-point reference, converted model, and quantized model; list input-domain/layout/output consistency conditions. | Reference objects and evidence |
| H02/Calculation | For s=0.02, z=128, uint8, and ties away from zero, calculate q, dequantization, and error for x=0.134 and 3; explain how clipping changes error bounds. | Order, range, and error |
| H03/Calculation | For serial 20/10/40/30 ms stages, calculate total time/speedup with 10 ms and zero-time inference; identify pipeline metrics not directly implied. | Boundaries, limits, and conditions |
| H04/Concept | Explain calibration/test roles, per-channel ranges, and the distinction between conversion success, requested backend, and actual execution. | No leakage and support evidence |
| H05/Diagnosis | For color shifts, quantization saturation, and a fast model in a slow app, list candidate causes and same-input/stage checks. | Domain, calibration, transfer, and queues |
| H06/Design | Freeze model licenses, versions, targets, calibration, error thresholds, warmup, synchronous timing, repetitions, and end-to-end events. | Reproducible deployment protocol |
| H07/Research | Change only calibration scenes or quantization granularity; compare independent-test errors, color, and backend costs, retaining unsupported cases as gaps. | Single-factor ablation and mismatch |
| H08/Research | Fix model and inputs while comparing one copying optimization or available backend; record actual execution, sustained performance, queues, dropped frames, and memory. | The same task, complete cost, and limitations |

### Assigned fidelity and measured CPU deployment

Implement [the deployment student functions](../companion/chapter_17/deployment.py), then compare the trained T15 artifact on identical saved patches. Original L17 serializes the 40-parameter linear L13 head and uses Python integer emulation/ties away from zero. T17 deploys book-tanh-sr-v1 with 10→16 (tanh)→4 residual phases; it uses uint8 input, per-output symmetric int8 weights, float bias/tanh/residual/dequantization and int32 dots. It is a mixed arithmetic path, not entirely integer inference. Chapter 14's 1188-parameter packed-RAW model is a separate artifact and has no conversion here.

T17 calibrates groups 400–404, evaluates 300–304 and uses nearest ties-to-even via NumPy rint. W1 weights 9×16, W2 weights 16×4 exclude bias rows; per-output scales divide maximum absolute weight by 127. Input scale is maximum calibration scalar/255; hidden scale 1/127. Saturation follows rounding. Native C++ nearbyint reproduces default ties-to-even. Dot-product bounds are 291465 and 258064, below int32, for these reduction dimensions only.

Run `PYTHONPATH=english python3 -m companion.chapter_17.deployment --output /tmp/t17-deployment` and optionally `PYTHONPATH=english python3 -m companion.chapter_17.native_conversion --output /tmp/t17-native`. The [reference](../companion/chapter_17/deployment.py) executes actual quantized matrices on NumPy CPU; [native converter](../companion/chapter_17/native_conversion.py) writes validated header constants, compiles g++ C++17/O2 and executes the same graph. Schema/shape/finite/range validation precedes conversion. Model/input/source/compiler hashes and actual backend accompany results; the source must be compared at the same patch/output boundary.

Committed T17 calibrated maximum difference is below 0.0048 versus float; native differences are below 1e−10 versus quantized NumPy. Dark calibration clips valid bright test patches and worsens error. NumPy quantized calls were slower than float in the recorded run; a new host timing can change and cannot prove mobile acceleration. Numerical fidelity and task MSE remain separate.

Timing: original L17 first-call, 10 warmups / 100 samples and nearest-rank P90; T17 uses 10 warmups / 100 calls and NumPy interpolated 0.9 quantile; native uses 10 warmups / 1000 calls and sorted upper index 900. Report these policies explicitly. Kernel return is synchronous; loading, process startup, input capture and file I/O are excluded. Save measurements/environment and do not infer power or phone FPS. P03 composes this CPU route with replay; real Camera2 and accelerators remain separate.

Submit quantizer/fidelity checks, calibration grouping, phase/reload rejection, clipping transfer and measured float/quantized CPU comparison with limits. Optional native conversion retains actual executable logs; QNN/AIHub requires a new versioned conversion/execution record rather than passing the book JSON to a vendor SDK.

## 17.8 Lab L17: Quantization Fidelity, Operator Surgery, and Live Qualcomm QNN Deployment

**Companion code:** Companion package in [`english/companion/chapter_17/`](../companion/chapter_17/__init__.py): [`deployment.py`](../companion/chapter_17/deployment.py) (T0 integer-emulated quantization), [`native_conversion.py`](../companion/chapter_17/native_conversion.py) & [`native_backend.cpp`](../companion/chapter_17/native_backend.cpp) (C++17 native CPU validation), [`export_imaging_models.py`](../companion/chapter_17/export_imaging_models.py) (PyTorch→ONNX training & static QDQ `W8A8`/`W8A16` quantization on real `p26` imagery), [`android_qnn_bench/`](../companion/chapter_17/android_qnn_bench/build_qnn_apk.sh) (signed Android APK bundling ONNX Runtime `1.29.0` + Qualcomm QNN `2.42.0`), [`run_qnn_p26.py`](../companion/chapter_17/run_qnn_p26.py), [`analyze_ch17.py`](../companion/chapter_17/analyze_ch17.py), and [`run_lab_l17.py`](../companion/chapter_17/run_lab_l17.py).

**Live Qualcomm deployment or archived dataset:** Connect a Qualcomm Snapdragon Android device over `adb` and run:

```sh
PYTHONPATH=english python3 -m companion.chapter_17.export_imaging_models --image english/data/captures/ch17_p26/p26_chart_ref.png --out /tmp/ch17_models
bash english/companion/chapter_17/android_qnn_bench/build_qnn_apk.sh
PYTHONPATH=english python3 -m companion.chapter_17.run_qnn_p26 --install-apk --sustained-sec 45 --out english/data/captures/ch17_p26
PYTHONPATH=english python3 -m companion.chapter_17.analyze_ch17 --data english/data/captures/ch17_p26 --models /tmp/ch17_models --figures english/figures-en/ch17
PYTHONPATH=english python3 -m companion.chapter_17.run_lab_l17 --data english/data/captures/ch17_p26 --output /tmp/ch17-l17
```

Without a physical Qualcomm phone, download the complete verified Qualcomm `p26` Chapter 17 dataset (`ch17_p26_dataset.tar.gz`, `28 MB`, containing all 8 exported ONNX models, all 12 pulled on-device output tensors, `ch17_bench.json`, and CSVs) from the textbook Google Drive archive ([`ch17_p26`](https://drive.google.com/drive/folders/1sUz571wc0aiI8ZkW03UxcY_hYPzKpcaN)) or run `run_lab_l17.py` directly against the committed telemetry in `english/data/captures/ch17_p26/`. Table 17-4 summarizes the verified lab host and device deployment contract.

*Table 17-4: The verified Lab L17 host (T0) and Qualcomm `p26` (T1) deployment contract.*

| Item | Verified T0 Host & Live Qualcomm `p26` Implementation |
|---|---|
| Models | T0: `10→16→4` integer-emulated MLP; T1: `QuickSRNet-2×` (`41.4k` params) & `LowLightUNet` (`53.3k` params), PyTorch `2.8.0` → ONNX opset 17 |
| Reference | Host PyTorch FP32 reference output + real `p26` color-chart ground truth (`p26_chart_ref.png`), SHA-256 checksummed |
| Calibration | Independent spatial chart crops; dark-calibration mismatch scales calibration inputs by `0.25×` with test input unchanged |
| Quantization | Static QDQ `W8A8` (`uint8` act, per-channel `int8` wt) vs. `W8A16` (`uint16` act, `int8` wt — `33.8×` lower SR error, `7.0×` lower shadow error) |
| Runtime & Backends | ONNX Runtime Android QNN `1.29.0` + Qualcomm QNN `2.42.0`: `CPU 1T/4T`, `QNN Adreno 622 GPU (100% QNN)`, documented `HTP V81` SELinux boundary |
| Fallback Surgery | `quicksr_fallback.onnx` (`1 QNN + 1 CPU`, `317.5 ms`) vs. `quicksr_fp32.onnx` (`100% QNN`, `81.5 ms`, `3.90×` speedup) |
| End-to-End & Thermal | Ch 16 `Camera2` (`60.48 ms`) + pre/infer/post (`147.9 ms` on GPU vs. `324.0 ms` CPU 1T); 45 s thermal run (`574` vs. `237` frames) |

First run `run_lab_l17.py` to verify T0 integer quantization & dark-calibration clipping alongside the committed Qualcomm `p26` metrics. Next, inspect `ch17-quicksr-matrix.csv`, `ch17-lowlight-fidelity.csv`, `ch17-fallback-surgery.csv`, `ch17-end-to-end-budget.csv`, and `ch17-sustained-thermal.csv` (or re-run on your own Snapdragon device) to confirm: (1) exact FP32 agreement of `QNN Adreno 622 GPU` vs. `W8A8`/`W8A16` quantization error; (2) why `0.25×` dark calibration destroys highlight fidelity (`56.75 → 6.95 dB`); (3) how profiler node-provider counts diagnose and eliminate a `3.90×` CPU fallback bottleneck; and (4) why sustained GPU offload outperforms CPU in both throughput (`2.42×`) and thermal headroom.

Submit 2–3 report pages, model checksums, runtime/backend version card (including any unavailable backend boundaries), quantization error & crop comparison, operator-fallback profiler evidence, complete end-to-end Amdahl budget, and sustained thermal curves. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%.

## 17.9 Project Transfer and Reading

Connect this chapter's "deployment accuracy, fallback, and thermal card" directly to Chapter 16's Qualcomm Camera2 frame contract. On every backend, establish same-task numerical correctness, node-level provider placement, and complete end-to-end stage timing before claiming acceleration — and record platform access boundaries honestly.

## Key Terms

Table 17-5 lists the key terms and abbreviations introduced in this chapter.

*Table 17-5: Key terms and abbreviations in Chapter 17.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| ONNX | Open Neural Network Exchange | Portable model format used for export |
| ORT | ONNX Runtime | Inference engine; it executes on Qualcomm hardware through the QNN execution provider |
| QNN | Qualcomm AI Engine Direct | Qualcomm runtime with CPU, GPU, and HTP backends |
| HTP | Hexagon Tensor Processor | Qualcomm NPU backend |
| Quantization | — | Mapping real values to integers with a scale and zero-point (Equation (17-1)) |
| W8A8 / W8A16 | — | 8-bit weights with 8-bit or 16-bit activations |
| QDQ | Quantize–dequantize | ONNX representation that marks where values are quantized |
| Calibration data | — | Representative development inputs used to set quantization ranges; never test data |
| Per-tensor / per-channel | — | One scale for a whole tensor versus one scale per channel |
| Fallback | — | Operators executed on a different backend than requested |
| Warmup | — | Initial runs excluded from timing statistics |
| P90 | 90th percentile | Latency that 90% of measured runs do not exceed |
| Sustained performance | — | Throughput and temperature over a long run, including thermal throttling |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.
[2] Qualcomm Technologies, Inc. *Qualcomm AI Engine Direct (QNN) SDK & Runtime Documentation (`libQnnGpu`, `libQnnHtp`)*. https://docs.qualcomm.com/
[3] Microsoft ONNX Runtime. *QNN Execution Provider & Static QDQ Quantization Guide*. https://onnxruntime.ai/docs/execution-providers/QNN-ExecutionProvider.html
[4] Qualcomm AI Hub. *On-Device Model Compilation, Quantization, and Profiling Workbench*. https://aihub.qualcomm.com/
