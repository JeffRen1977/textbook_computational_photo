# Chapter 17: Qualcomm Edge AI Deployment and Performance Analysis

Model inference falls from 40 ms to 10 ms, yet the complete photography workflow falls only from 100 ms to 70 ms. The acceleration is real, but capture, preprocessing, and display still take time. Deployment can also change numerical results: misordered input channels, quantization saturation, and backend fallback affect outputs. This chapter puts the same task, the same input, numerical comparisons, and stage timing before tool operations. First establish correct execution of the same task, then determine where it becomes faster.

**Learning objectives**

1. Freeze the model, domain, versions, target, and operators, and compare reference, converted, and quantized outputs.
2. Calculate quantization error, organize independent calibration data, and record the actual backend and fallback.
3. Separate model execution, transfer, queuing, and end-to-end time, reporting warmup, repetitions, and resources.

The six theory sections take 15/15/20/15/10/15 minutes, totaling 90 minutes. L17 takes about 4 hours; introductory reading and guidance in week 15 cover the core work, with additional ablations for graduate students. T0 uses an executable standard-library CPU reference and integer emulation. T1 requires a matching device/SDK. Toolchains and AI Hub are optional; accounts, online services, and uploads are not required.

Prerequisites: CH07 measurement, CH13 model/phase, CH14 RAW boundary and CH15–CH16 ownership. Allow 60–90 minutes reading and four hours core quantization/fidelity lab plus one hour optional native conversion. Estimates await student trials. Actual host NumPy/native CPU routes are available; QNN/HTP/AI Hub/device execution are optional and unverified.

## 17.1 The Teaching Model, Input Domain, and Reference Output

### 17.1.1 Fix the task and model source

Determine the task, scale, target instant, and artifact before deployment. L17 reuses L13's trained 40-parameter, four-phase convolution head. It does not retrain or select a larger model during deployment testing. Save weights, inputs, domains, shapes, and output processing. This book's independently generated data establishes the teaching data's provenance; licenses for real model weights require separate checking.

**Worked example 17-1: False acceleration from changing the task.** The original model performs 2× SR, while a new route only denoises at the original resolution. Lower execution time is not acceleration of the same SR task. Input size, output resolution, color, and display must match. If the task is reduced, describe it as another option with a quality/resource tradeoff.

### 17.1.2 RAW, RGB, YUV, and layout

Model inputs have channels, layouts, and normalization. CH14's hybrid RAW route includes the conventional baseline B and features; deploying only output weights W does not complete the task. Fix YUV conversion, RGB range, and four-phase output placement separately. Successful execution does not guarantee correct output semantics.

**Worked example 17-2: Correct dimensions, wrong layout.** Four outputs [0.1, 0.2, 0.3, 0.4] must occupy the top-left, top-right, bottom-left, and bottom-right positions of a 2×2 block. Transposing channels can preserve dimensions and the set of values while changing the pattern. After shape checking, compare points or grids; comparing means is insufficient.

**Reasoning and transfer.** Writing 00, 01, 10, 11 places values 0.1, 0.2, 0.3, 0.4 in row-major 2×2 order. Swapping 01/10 changes spatial output while keeping histogram/mean unchanged. Transfer: use an asymmetric grid and compare coordinates instead of only tensor averages.

### 17.1.3 Numerical and task references

The floating-point reference is the original model's actual output, used to check conversion consistency. The task reference is the corresponding high-resolution target, used to check reconstruction quality. These references differ. Small quantized-versus-float error does not prevent the original model from reconstructing incorrect detail. Deployment consistency is not scene correctness.

**Worked example 17-3: Consistent and jointly wrong.** Both floating-point and quantized models output 0.4 while the true target is 0.7. Inter-model error is 0 and task squared error is 0.09. L17 saves reference outputs and target evaluation separately so both relationships are visible. Python floating point uses double precision on this host; it is not evidence of execution on an FP32 device.

**Reasoning and transfer.** Inter-model difference is 0.4 − 0.4 = 0; each error against target 0.7 is −0.3 and its square is 0.09. Transfer: report numerical fidelity and task quality as separate columns after quantization.

### 17.1.4 Artifacts and reproducible inputs

Input tensors, models, and outputs have checksums. Save color transformations and cropping before and after execution. Start with fixed files before connecting a live camera, avoiding simultaneous changes in capture, model, backend, and display. A live application reuses CH16's frame numbers and actual metadata; outputs cannot be associated arbitrarily by callback order.

![Figure 17-1: References and artifacts](../figures-en/ch17/reference.svg)

*Figure 17-1: References and artifacts.*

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

The teaching quantizer explicitly specifies scale, zero-point, integer range, and rounding:

<!-- equation-source
$$
q=\mathrm{clip}(\mathrm{round}(x/s)+z,q_{\min},q_{\max}),\qquad \hat x=s(q-z),\quad s>0.\tag{17-1}
$$
-->
<img src="../figures/equations/ch17-17-1.png" width="585" height="38" alt="Equation (17-1): q=\mathrm{clip}(\mathrm{round}(x/s)+z, q_{\min}, q_{\max}),\qquad \hat x=s(q-z),\quad s&gt;0.">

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

Quantization is not always faster; Python integer emulation may be slower. It verifies numerical mechanisms rather than real hardware acceleration. Viewing PNGs are clipped to 0–1, but array errors retain original values. Real RGB color requires fixed domains and display; the scalar model provides no color-difference ground truth.

![Figure 17-2: Quantization and clipping](../figures-en/ch17/quantization.svg)

*Figure 17-2: Quantization and clipping.*

![Figure 17-3: Calibration and mismatch](../figures-en/ch17/calibration.svg)

*Figure 17-3: Calibration and mismatch.*

## 17.4 AI Engine Direct/QNN and Available Backends

### 17.4.1 Official tools and environments

Qualcomm's official material describes AI Engine Direct's unified AI interface and associated accelerators. QNN conversion/quantization and profiling documents provide version-specific workflows. This chapter checks public intended uses only; the SDK is not installed. The book's JSON artifact is not a QNN graph.

For a device route, first confirm compatibility of tools, runtime libraries, and device, then convert a supported fixed model and compare identical inputs/outputs. Query or run each candidate backend, such as CPU, GPU, or HTP. Do not assume every Snapdragon phone supports every backend and operator.

### 17.4.2 Requested and actual execution

Save requested_backend and actual_backend, listing initialization failure and automatic fallback separately. Report CPU execution as CPU execution, rather than inheriting the requested label. Partial operator fallback requires actual partition and transfer records; measuring only the accelerated portion is not the complete model cost.

**Worked example 17-8: Performance after fallback.** Requested HTP initialization fails and CPU execution takes 12 ms. The correct conclusion is “CPU fallback: 12 ms; HTP unverified, ” not “HTP inference: 12 ms.” This lab explicitly requests CPU execution and runs Python floating-point inference or integer emulation; the failed-HTP scenario is a separate teaching example. Device fields are empty and hardware logs are not simulated.

### 17.4.3 Comparing backends on identical inputs

Fix model, scale, domain, input, and output processing across backend comparisons. Time initialization, copying, synchronization, and execution separately. Mixed precision introduces numerical differences; retain unsupported configurations as unavailable. If a model changes to make it runnable, reevaluate it as a new artifact.

A target protocol includes conversion commands/versions, output artifacts, device libraries, actual-backend logs, errors, and timing distributions. One successful image does not establish sustained operation. Lifecycle management and error recovery still rely on CH16's basic data flow.

### 17.4.4 Value and limitations of the CPU alternative

The T0 CPU reference covers provenance, input contracts, calibration, errors, synchronous timing, and stage budgets while making capability gaps explicit. It cannot establish QNN conversion or NPU performance. Hardware availability is not itself a reason to add or deduct marks; assess whether tasks and evidence match.

P03 freezes a CPU reference before adding the real target. If the final results cover only CPU, state which project goals were met and which were not. P04 can investigate calibration mismatch without a device. Explicit gaps give subsequent measurements concrete targets.

## 17.5 Optional AI Hub Validation and Local Timing

### 17.5.1 Boundaries of remote tasks

Official AI Hub Workbench inference/profiling material describes model validation in target environments. Remote devices, versions, compilation, and execution conditions differ from a local Camera2 application. Retain task configuration and returned artifacts in reports. Check the terms governing uploaded data and models; this core lab does not require remote services.

**Worked example 17-9: What a remote 3 ms means.** A remote report gives model time of 3 ms; this is not local photography latency of 3 ms. The local application also includes capture, preprocessing, transfers, queues, and display. Network time applies only if the application actually calls a remote service. Put remote profiling and local events in separate tables; the smaller value cannot replace the other measurement boundary.

### 17.5.2 Synchronous completion points

Returning from asynchronous submission does not mean computation has finished. Define the completion event to wait for before timing, or the measurement may cover only command queuing. This chapter's CPU functions return synchronously, with boundaries immediately before and after the call; no device asynchrony is hidden. Initialization, artifact loading, and array generation are excluded from repeated kernel timings.

**Worked example 17-10: Measuring submission only.** Submission takes 0.2 ms and execution/waiting takes 8 ms. Timing only the 0.2 ms return underestimates task cost. If the application supports pipeline overlap, report throughput and responsiveness separately; waiting cannot disappear from every metric. CH15's event model provides the distinction.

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

**Reasoning and transfer.** Fixed cost 20+10+30=60 ms. Fourfold inference acceleration gives 60+10=70 ms and 100/70≈1.42857; zero inference leaves 60 ms and limit 1.66667. Transfer: model overlap/shared resources with CH15 rather than apply this serial formula to video throughput.

<!-- equation-source
$$
S=\frac{T_{\rm fixed}+T_{\rm infer}}{T_{\rm fixed}+T_{\rm infer}/a},\qquad S_{\max}=\frac{T_{\rm fixed}+T_{\rm infer}}{T_{\rm fixed}}.\tag{17-2}
$$
-->
<img src="../figures/equations/ch17-17-2.png" width="480" height="62" alt="Equation (17-2): S=\frac{T_{\rm fixed}+T_{\rm infer}}{T_{\rm fixed}+T_{\rm infer}/a},\qquad S_{\max}=\frac{T_{\rm fixed}+T_{\rm infer}}{T_{\rm fixed}}.">

a is the inference speedup factor, with consistent units for T. Pipeline overlap, queuing, and display scheduling change the model and require actual events. A CPU function whose boundary excludes capture cannot be called complete end-to-end photography.

### 17.6.2 Integrating the frame contract

Start with CH16's fixed frames and actual metadata. Save model input tensors and check the CPU reference first, then connect the target backend, and finally handle live queues. Every output retains its source frame number and target instant; asynchronous results cannot be paired by return order. Real drop policies and queue capacities affect responsiveness and content.

Preprocessing, copying/RPC, inference, postprocessing, and display each have events. Faster models may not improve complete response if queues accumulate. Retain closing and failure recovery; omitting resource reclamation for measurement and reporting short-term success is insufficient.

### 17.6.3 Single-factor optimization under quality constraints

Change only calibration, backend, copying, or queue policy at one time while fixing model task and input. Reduced copying requires checking values and ownership; precision changes require error/ROI checks; fewer frames require reevaluation of reconstruction quality. Report full-workflow metrics together with quality, peak memory, and failures.

A faster option that violates a quality threshold is not the best usable option. Freeze thresholds during development instead of relaxing them after testing. An unavailable backend is a result. Specify the scope of the CPU alternative rather than hiding all gaps as “implementation details.”

### 17.6.4 A reproducible deployment card

Deliver model sources, versions, input domains, calibration, conversion, actual backend, errors, distributions, complete events, and resources. Real devices additionally require model/system, libraries, and sustained conditions. This lab requests and runs the CPU reference directly; no failed accelerator request is involved. QNN and AI Hub execution remain unverified.

**Worked example 17-13: Device example—reporting CPU fallback after an HTP request fails.** [Public documentation] R1's Hexagon NPU is requested through the HTP backend of AI Engine Direct/QNN; backend availability is checked per device, and requested versus actual execution is recorded separately. Set [Teaching example values]: HTP initialization on R1 fails, CPU inference completes, and capture, preprocessing, CPU inference, and postprocessing/display take 22, 8, 25, and 35 ms. By Equation (17-2), T_fixed=22+8+35=65 and total time is 65+25=90 ms. Following example 17-8, report “CPU fallback inference: 25 ms; HTP unverified, ” not “HTP inference: 25 ms.” For the same-input quantization check [Teaching example values], activation s=0.05, z=0, uint8, and x=1.23 give x/s=24.6, rounding away from zero at ties yields 25, q=25, dequantization gives 1.25, and absolute error is 0.02. Measurement boundaries: these milliseconds and quantization values are teaching examples. Real R1 timing and fallback logs require T1-device capture under the 17.4–17.5 protocol; remote profiling does not replace local timing. Classroom question: if some operators remain on CPU, how should total time be decomposed?

![Figure 17-4: Model and workflow acceleration](../figures-en/ch17/latency.svg)

*Figure 17-4: Model and workflow acceleration.*

![Figure 17-5: Timing and backend evidence](../figures-en/ch17/timing.svg)

*Figure 17-5: Timing and backend evidence.*

## 17.7 Classroom Exercises and Homework

Classroom activities are interleaved with the 90-minute lecture. Predict first, then check using small arrays or a program.

| Activity | Section | Student activity | Observable artifact |
|---|---|---|---|
| E01 Check the same task | 17.1, 17.2 | Check RGB/RAW, layout, normalization, and output differences | Model contract and version card |
| E02 Quantization by hand | 17.3 | Quantize/dequantize x=0.134 and x=3 and calculate error | Rounding/clipping calculation table |
| E03 Calibration leakage | 17.3 | Replace test-selected ranges with independent calibration | Grouping and calibration checklist |
| E04 Backend evidence | 17.4, 17.5 | Examine claims about conversion success, remote reports, and CPU fallback | Actual-execution/gap card |
| E05 Acceleration limit | 17.6 | Calculate 100→70 ms and the zero-inference limit; mark omitted costs | Stage timing and optimization predictions |

H01–H06 are core homework; H07–H08 are research extensions. Graduate students also provide ablations and evidence. Teacher answers are maintained separately from the student chapter.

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

Implement [the deployment student functions](../companion/chapter_17/deployment.py), then compare the trained T15 artifact on identical saved patches. Original L17 serializes the 40-parameter linear L13 head and uses Python integer emulation/ties away from zero. T17 deploys book-tanh-sr-v1 with 10→16 (tanh)→4 residual phases; it uses uint8 input, per-output symmetric int8 weights, float bias/tanh/residual/dequantization and int32 dots. It is a mixed arithmetic path, not entirely integer inference. CH14's 1188-parameter packed-RAW model is a separate artifact and has no conversion here.

T17 calibrates groups 400–404, evaluates 300–304 and uses nearest ties-to-even via NumPy rint. W1 weights 9×16, W2 weights 16×4 exclude bias rows; per-output scales divide maximum absolute weight by 127. Input scale is maximum calibration scalar/255; hidden scale 1/127. Saturation follows rounding. Native C++ nearbyint reproduces default ties-to-even. Dot-product bounds are 291465 and 258064, below int32, for these reduction dimensions only.

Run `PYTHONPATH=english python3 -m companion.chapter_17.deployment --output /tmp/t17-deployment` and optionally `PYTHONPATH=english python3 -m companion.chapter_17.native_conversion --output /tmp/t17-native`. The [reference](../companion/chapter_17/deployment.py) executes actual quantized matrices on NumPy CPU; [native converter](../companion/chapter_17/native_conversion.py) writes validated header constants, compiles g++ C++17/O2 and executes the same graph. Schema/shape/finite/range validation precedes conversion. Model/input/source/compiler hashes and actual backend accompany results; the source must be compared at the same patch/output boundary.

Committed T17 calibrated maximum difference is below 0.0048 versus float; native differences are below 1e−10 versus quantized NumPy. Dark calibration clips valid bright test patches and worsens error. NumPy quantized calls were slower than float in the recorded run; a new host timing can change and cannot prove mobile acceleration. Numerical fidelity and task MSE remain separate.

Timing: original L17 first-call, 10 warmups / 100 samples and nearest-rank P90; T17 uses 10 warmups / 100 calls and NumPy interpolated 0.9 quantile; native uses 10 warmups / 1000 calls and sorted upper index 900. Report these policies explicitly. Kernel return is synchronous; loading, process startup, input capture and file I/O are excluded. Save measurements/environment and do not infer power or phone FPS. P03 composes this CPU route with replay; real Camera2 and accelerators remain separate.

Submit quantizer/fidelity checks, calibration grouping, phase/reload rejection, clipping transfer and measured float/quantized CPU comparison with limits. Optional native conversion retains actual executable logs; QNN/AIHub requires a new versioned conversion/execution record rather than passing the book JSON to a vendor SDK.

## 17.8 Lab L17: Calibration, Integer Emulation, and Timing

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 17: [`deployment.py`](../companion/chapter_17/deployment.py) (T17 post-training quantization, integer-emulated inference, and warmed timing), [`native_conversion.py`](../companion/chapter_17/native_conversion.py), and [`native_backend.cpp`](../companion/chapter_17/native_backend.cpp) (C++17 native CPU validation). Run: `PYTHONPATH=english python3 -m companion.chapter_17.deployment --output /tmp/ch17-deploy`.

Approximately 4 hours, with 30/45/60/65/40 minutes for the task, artifact, quantization, execution/timing, and integration protocol.

```sh
python book/tools/labs/l17_deploy.py --output /tmp/ch17-l17-v1
python -m unittest discover -s book/tools/tests -v
```

*Table 17-1: The actual CPU route contract.*

| Item | Actual implementation/gap |
|---|---|
| Artifact | Committed L13 weights, 10×4; book-sr-v1 JSON with schema/op/scale rejection checks |
| Reference | Python floating-point output for identical input; separate MSE against the high-resolution task reference |
| Calibration | Development seeds 401/403/407; tests 307/311/313 are not read for calibration |
| Quantization | uint8 activations, zero-point 0; per-output int8 weights, zero-point 0; floating-point bias; ties away from zero |
| Mismatch | Multiply calibration sample amplitude by 0.3 only; unchanged tests |
| Timing | Synchronous CPU calls; first-call separate; 10 warmups/100 repetitions; save each method's samples |
| Backend | Actual CPU-Python/CPU integer emulation; no QNN/device/AI Hub |
| Complete budget | 100→70 ms is a serial teaching table only, separate from CPU measurements |

Check artifact agreement with the original reference first, then compare activation clipping and output error for normal/dark calibration. Quantization error and task MSE are separate columns; full-output maximum differences and interior MSE use different boundaries. Save all original arrays; PNGs provide common eight-bit viewing only. Do not repair ranges using test extrema.

Outputs include float-model, quant-models, inputs, reference, stages, config, metrics, timings, timing-summary, and latency-budget: nine accuracy rows and 300 CPU timing rows. Configuration records Python version, original weight/input hashes, calibration/test groups, and actual backend. Theoretical integer products are not real target-SDK operators, and integer emulation is not NPU acceleration.

For T1, freeze the environment, then use the corresponding official version to export a supported model, convert/quantize, deploy, and check actual backend and identical inputs. Commands, artifacts, logs, and errors are new deliverables. Passing this book's JSON directly to an SDK does not establish compatibility. Camera2 integration additionally requires conversion and end-to-end events.

Submit 2–3 report pages, model licenses/checksums, versions and actual backend, input/calibration contracts, errors/clipping, individual/stage timings, resource gaps, and rerun instructions. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%.

## 17.9 Project Transfer and Reading

Connect the “deployment accuracy and timing card” to CH16's frame contract. P03 implements a complete application; P04 investigates calibration or one copying optimization. Primary tool sources and this run's scope are in the [source card](../editorial/ch17-source-card.md). On every backend, establish same-task numerical correctness before reporting speed. Simulation cannot fill real capability gaps.
