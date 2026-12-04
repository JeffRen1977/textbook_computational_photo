# Chapter 13: Image and Video Super-Resolution

A small piece of text is enlarged; its edges become sharper, but a box-shaped glyph acquires an unsupported internal horizontal stroke. The observer sees new lines, but whether the input ever provided those lines is another question. Super-resolution (SR) maps low-resolution observations to a denser grid; it can use complementary sampling from other frames, or use a prior to select a plausible high-resolution interpretation. Evaluation must clarify which observations were used, which instant is the target, and whether the added details are supported by evidence.

**Learning objectives**

1. Explain non-uniqueness, sampling phase, and priors using a degradation model and small arrays.
2. Compare interpolation, reconstruction, and lightweight learning methods with scale, signal domain, scene split, and crop held fixed.
3. For video, define the target frame, alignment, occlusion, and available frames; jointly evaluate detail, flicker, and resource use.

Theory allocation: 20/15/15/15/15/10 minutes, for a total of 90 minutes; Lab L13 takes approximately 4 hours. In undergraduate week 12, allocate 45 minutes each to selected topics from this chapter and CH14; the full training/video extension should be scheduled separately. The reference implementation in this chapter uses only the Python standard library and actually trains an inspectable single-layer convolutional head; it does not reproduce large-scale deep SR or real camera degradation.

Prerequisites: CH01/CH07 evaluation, CH08 motion and CH09 statistics. Allow 60–90 minutes reading, four hours core interpolation/fitting, and two additional hours for NumPy backpropagation/ablations. Estimates await student trials. The original standard-library L13 is fixed-feature fitting; advanced T15 trains both feature and output weights. Video learning remains a research extension.

## 13.1 Blur, Downsampling, Noise, and Inverse Problems

### 13.1.1 First Establish the Forward Problem

Before restoration, first ask how the high-resolution image became the current input. The teaching convention is to blur first, downsample with a fixed phase, and then add low-resolution noise:

<!-- equation-source
$$
y=D_s(Hx)+n.\tag{13-1}
$$
-->
<img src="../figures/equations/ch13-13-1.png" width="236" height="38" alt="Equation (13-1): y=D_s(Hx)+n.">

x is the high-resolution normalized signal, H is a fixed blur operator, D_s is sampling at scale s, and y and n are both on the low-resolution grid. Placing additive noise last is a modeling choice; real sensor noise, demosaicing, sharpening, and compression may occur at other stages. A different ordering changes the statistics, so this model cannot explain every phone photo.

**Worked example 13-1: Different sources for the same observation.** Averaging adjacent pairs turns both [0, 1, 0, 1] and [0.5, 0.5, 0.5, 0.5] into [0.5, 0.5]. The first set has high-frequency variation, while the second does not; the input cannot distinguish them. The third set [0.2, 0.8, 0.8, 0.2] gives the same result as well. This is not a failure of the model's computation, but an insufficiency of the observation itself.

**Reasoning and transfer.** Each pair has sum 1 and mean .5. The observation fixes two sums, not four values. Transfer: add a phase-shifted observation and count independent constraints before claiming recovered detail.

### 13.1.2 Kernels, Boundaries, and Phase Are All Part of the Model

A blur kernel needs a normalization and support range, and the boundary rule must specify replication, reflection, or another method. Downsampling is not simply “shrinking by a factor of two”; the sampling coordinates must also be specified. L13 uses non-overlapping 2×2 block averaging, with output grid points corresponding to block centers; the mismatched group first adds 3×3 replicated-boundary box blur, then averages. The two groups share the same high-resolution reference and differ in only one degradation factor.

**Worked example 13-2: Sampling phase changes the observation.** For the one-dimensional signal [0, 0, 1, 1, 0, 0], the two-point average is [0, 1, 0] when the grouping starts at 0; when it starts at 1 and only complete groups are retained, the result is [0.5, 0.5]. The length, boundary, and positions all differ. Computing errors by treating these arrays directly as aligned images of the same size would mix errors in the sampling convention into the restoration evaluation.

![Figure 13-1 Different high-resolution solutions and the same observation](../figures-en/ch13/nonunique.svg)

*Figure 13-1 Different high-resolution solutions and the same observation.*

### 13.1.3 Non-uniqueness and Instability

Non-uniqueness means that multiple high-resolution solutions satisfy the same input; instability means that a small change in the input may cause a large change in the restoration. Enhancing high frequencies may also amplify noise. A prior restricts the available solutions to those near smooth, sparse, edge-based, or learned distributions, but “considered common by the prior” does not mean “actually present in this instance.” Being able to degrade back to the input is one necessary model check, but it does not prove unique authenticity.

We can add the constraint “keep adjacent values as close as possible” to a two-point average; it will favor [0.5, 0.5]. If the true signal is [0, 1], this choice is still wrong; a sharpness prior might instead select a jump out of thin air. Different tasks allow different tradeoffs. For identity-document text, measurement marks, and scientific records in particular, preserve the input and the scope of generation; do not infer content solely from the restored image.

### 13.1.4 What Synthetic and Real Data Can Support

For synthetic inputs, the high-resolution image, kernel, and phase are known, so errors can be computed in the specified domain. For real low-resolution images without an aligned reference, evaluation is limited to fixed-display inspection, task annotations, or limited consistency analysis. Real high-resolution photos may also differ in exposure, viewpoint, and ISP; alignment does not automatically make them precise corresponding ground truth.

Training and testing should record whether the signal is linear RGB, encoded RGB, or luminance. The small arrays in this chapter are normalized scalar teaching signals; when displayed as PNG, they are mapped directly from 0–1 to eight-bit values, with no implicit gamma. Calling this signal a real RAW radiometric response would go beyond the evidence; subsequent real-world experiments need to add an acquisition and color contract.

## 13.2 Interpolation and Regularization Baselines

### 13.2.1 Denser Grids and New Information

Nearest-neighbor interpolation duplicates samples, bilinear interpolation weights nearby samples, and bicubic interpolation uses a cubic kernel over a larger neighborhood. These can improve enlarged displays but do not add independent observations. A baseline must specify its implementation and coordinates; methods all called “bicubic” may use different kernel parameters, anti-aliasing, and boundaries, so results cannot be inferred from the name alone.

L13 uses a Keys-type cubic kernel, parameter a=−0.5, half-pixel mapping, and replicated boundaries. Output pixel x corresponds to input coordinate (x+0.5)/2−0.5; four neighboring samples are taken in each of the horizontal and vertical directions, and the separable weights are multiplied. Enlargement uses no additional anti-aliasing filter; filtering of the input during downsampling is specified explicitly by the degradation.

### 13.2.2 Interpolation Weights and Ringing

A cubic kernel may have negative weights at some positions, so the output may exceed the input range. Do not silently clip before computing errors without recording it; the display can be clipped to 0–1, but numerical evaluation retains the unclipped output and reports the number of out-of-range values. Overshoot caused by negative weights differs from details generated by a network; diagnosis should first consider the location and method.

**Worked example 13-3: Constant-signal check.** A constant input of 0.4 should remain 0.4 after bicubic interpolation in this chapter, including at replicated boundaries. If the result differs, first check the weight sum, coordinates, and boundary. This check verifies only constant reproduction; it does not prove that sharp edges have no ringing or that the grid contains new information.

### 13.2.3 Data Consistency Plus a Regularization Term

Constrained restoration can be written as an explicit objective:

<!-- equation-source
$$
\hat x=\arg\min_x\left(\|D_sHx-y\|_2^2+\lambda\|Lx\|_2^2\right),\qquad\lambda\geq0.\tag{13-2}
$$
-->
<img src="../figures/equations/ch13-13-2.png" width="494" height="48" alt="Equation (13-2): \hat x=\arg\min_x\left(\|D_sHx-y\|_2^2+\lambda\|Lx\|_2^2\right),\qquad\lambda\geq0.">

L can be a fixed difference operator, and the second term favors a particular smoothness property. The sum of squares, normalization, boundary, weights, and stopping condition are all part of the algorithm. If only the formula is given without a solver, it cannot be called implemented; L13 provides a bicubic baseline and trained convolution, while regularized restoration is a separate hand-calculation and research entry point.

**Worked example 13-4: A prior selects a solution.** For observation y=0.5 and constraint (x₀+x₁)/2=0.5, minimizing (x₁−x₀)² selects [0.5, 0.5], whose difference term is zero. [0, 1] satisfies the data term equally well, but its smoothness cost is 1. Stating which solution a prior favors makes the method easier to evaluate than claiming that it “restores more detail.”

**Reasoning and transfer.** Under x1 = 1 − x0, the penalty is (1 − 2x0)², minimized at x0 = 0.5. Its derivative is −4(1 − 2x0). Transfer: change the true signal to [0, 1] and explain why exact data consistency still permits an incorrect smooth solution.

### 13.2.4 Same Crop and Same-Domain Evaluation

Compare all methods on the same high-resolution grid. L13 removes a two-pixel border around the full region and also provides fixed stroke and texture regions; save the pixel counts and denominators for different ROIs. PSNR uses MAX=1 and arrays that have not been quantized for display. Lower error may result from smoothing away unrecoverable fine texture; it does not mean the text is correct.

**Classroom exercise E02:** Compare A's luminance PSNR, B's RGB PSNR, and their respective crops; explain why they cannot be ranked. Rewrite the comparison using a common domain, common boundary, and common MAX. For groups without references, do not fill in reference-based scores; list degradation consistency separately, and do not use a method's own output as its reference.

## 13.3 Complementary Sampling Across Multiple Frames

### 13.3.1 What Different Frames Can Provide

Multiple frames can add spatial information only if they contain different effective samples. Repeatedly reading the same frame does not add optical detail; independent noise in repeated frames can improve the estimate, but correlated noise may not decrease with the number of frames. Subpixel motion places the scene at different sampling phases; after accurate alignment, information can be combined, but otherwise incorrect positions may be fused into false structures.

![Figure 13-2 Sampling, phase, and effective coverage](../figures-en/ch13/sampling.svg)

*Figure 13-2 Sampling, phase, and effective coverage.*

**Worked example 13-5: Complementary versus repeated samples.** The ideal high-resolution grid is [0.1, 0.4, 0.7, 0.2]; with point sampling and no blur, A samples even positions to obtain [0.1, 0.7], while B samples odd positions to obtain [0.4, 0.2]. Given the phase, the four points can be interleaved; two copies of A still lack the odd points. This point-sampling upper bound differs from the block averaging in L13 and cannot be presented as actual multi-frame restoration.

**Reasoning and transfer.** Even/odd observations supply disjoint positions only under the declared point sampler and known phase. Repeating A improves independent noise estimates but supplies no odd values. Transfer: blur before sampling and explain why direct interleaving ceases to invert the forward model.

### 13.3.2 Coordinates, Exposure, and a Shared Scene

A multi-frame model can add a motion operator mapping to the target instant in Equation (13-1). It must specify the direction of each frame's forward imaging and the output's inverse sampling, and state whether exposure scale, blur, and color are consistent. Camera motion, subject motion, and depth disparity may require different models; a single global translation does not guarantee that all regions share the same scene.

A known-displacement pipeline can verify an upper bound, but a real method must estimate displacement and account for its error and cost. Interpolation during alignment changes noise and coverage; filling invalid points must not be treated as observations. CH09's aligned average can serve as a denoising reference; SR must also define the high-resolution grid and multi-phase reconstruction, and the target must not be confused.

### 13.3.3 Occlusion and Invalid Coverage

Background newly revealed at one instant may be completely invisible in other frames. Cross-frame weights need a basis for validity; occlusion, saturation, and mismatch should be listed separately. When there is no support, fall back to a single frame rather than taking colors from hidden ground truth. If scoring uses a generated mask, that mask should also be kept separate from the method's estimated mask to prevent labels from entering the restoration.

**Worked example 13-6: Coverage is not pixel filling.** Only three of four high-resolution target points are supported by valid observations, so coverage is 75%. Interpolating the fourth point yields four values, but supported coverage remains 75%. Reports should distinguish visible support, output range, and full-target error; fill rate cannot substitute for information coverage.

### 13.3.4 A Diagnostic Path for Mismatch

First verify phase and direction on a sequence with known translation, a static scene, and no noise; then add one factor at a time: noise, a moving subject, or estimation error. Alignment errors may appear as double edges, prior errors as distorted characters, and exposure mismatch as flicker. Use the same input, vary one factor at a time, and inspect fixed local regions to distinguish causes.

L13 actually runs single-image training and mismatch experiments as a baseline; it does not implement a complete video network. The video extension must retain the target instant, motion estimation, validity mask, and resources, and be completed in P04 or a special-topic course; the mechanisms and examples presented in the main text do not mean that this extension has been deployed.

The following closed-form fitting description belongs to original L13. The assigned trainable T15 route below uses validation checkpoint selection and two learned layers; its scalar blur/sampling contract differs from original L13 block averaging.

## 13.4 Lightweight Learning Models and Losses

### 13.4.1 A Convolutional Head That Can Be Fully Inspected

The original L13 fixed-feature model reads a low-resolution 3×3 neighborhood, adds a bias, and outputs four high-resolution phase values. The same weights are shared across all low-resolution positions, making this a single-layer convolutional mapping; the four channels are written back to the 2×2 grid in the order top-left, top-right, bottom-left, bottom-right. There is no hidden layer, nonlinearity, or externally pretrained weights, so the limitations of the learned distribution are easy to see.

<!-- equation-source
$$
\hat x_{2j+r,2i+t}=w_{r,t}^{\mathsf T}\phi(y,i,j),\quad r,t\in\{0,1\}.\tag{13-3}
$$
-->
<img src="../figures/equations/ch13-13-3.png" width="406" height="43" alt="Equation (13-3): \hat x_{2j+r,2i+t}=w_{r, t}^{\mathsf T}\phi(y, i, j),\quad r, t\in\{0,1\}.">

φ contains nine neighborhood values arranged by row and a constant 1; the weights have dimensions 10×4, for a total of 40 parameters. Coordinates i/j are the low-resolution horizontal/vertical positions, and r/t are the high-resolution row/column phases.

**Worked example 13-7: Writing back phases.** The output [0.1, 0.2, 0.3, 0.4] should become the top row [0.1, 0.2] and the bottom row [0.3, 0.4]; misordered channels can produce a regular checkerboard pattern.

**Reasoning and transfer.** The linear head writes phases 00, 01, 10, 11 into the four corresponding positions. For the nonlinear extension, a single feature h=tanh(wx), output z = v·h and loss (z − y)² give dL/dw = 2(z − y)v(1 − h²)x. With x = 1, w = 0, v = 0.2, y = 0.1, the derivative is −0.04; a gradient step of 0.1 changes w to 0.004. Transfer: check the finite difference before replacing this scalar demonstration with matrix backprop.

### 13.4.2 How Training Is Performed

Training uses only the complete high-resolution references for three training scenes and extracts samples from interior low-resolution positions. The targets are the corresponding 2×2 high-resolution values. The loss is squared error plus an L2 weight penalty with a positive regularization coefficient; the bias is regularized as well. Closed-form training solves the normal equations using elimination with pivoting; here, “training” means supervised fitting and does not rely on a backpropagation framework.

<!-- equation-source
$$
(X^{\mathsf T}X+\lambda I)W=X^{\mathsf T}Y,\qquad\lambda=0.01.\tag{13-4}
$$
-->
<img src="../figures/equations/ch13-13-4.png" width="395" height="41" alt="Equation (13-4): (X^{\mathsf T}X+\lambda I)W=X^{\mathsf T}Y,\qquad\lambda=0.01.">

Each row of X has ten features, and each row of Y has four phase targets; λ is a fixed teaching configuration for this experiment. The sum of squared errors is not divided by the number of samples, so changing the sample count changes the relative strength of λ and must be documented. The source code can be inspected for the weights and each step’s predictions; the normal equations are sensitive to ill-conditioned features, and regularization and pivoting are not training methods suitable for every large model.

### 13.4.3 Pixel Targets and Perceptual Targets

Squared error tends toward the conditional mean, so different high-frequency details that cannot be determined from a blurred input may be averaged away. Perceptual or generative objectives may favor textures that look more like a certain class of images, but lines unsupported by the input may still be wrong. The learned mapping in SRCNN, the perceptual-distortion tradeoff, and the video organization of BasicVSR are suggested as original reading directions; this book’s small model does not reproduce those architectures or paper results. See this chapter’s source card.

**Worked example 13-8: The average solution can also be reasonable.** If the same input corresponds with equal probability in the training data to the high-resolution values 0 and 1, the single-point prediction that minimizes mean squared error is 0.5; its error for either case is 0.25. Forcing the output to be 0 or 1 may look sharper, but it will make a larger error in half the cases. A sharp appearance does not prove that the result is supported by the input.

**Reasoning and transfer.** Expected squared loss at prediction p is 0.5 p² + 0.5(p − 1)²; the derivative 2p − 1 = 0 gives p = 0.5 and loss 0.25. Transfer: distinguish uncertainty in missing information from numerical training failure.

### 13.4.4 Scene Splits and Artifacts

Split by original scene first, then extract patches. If adjacent crops from the same original image enter both training and testing, the network may memorize local statistics and overestimate generalization. The training seeds for this chapter are 101/103/107, validation 211/223, and testing 307/311/313; the seeds still share the synthetic-scene design, so they cannot be said to cover the distribution of real scenes.

Weights, configuration, and input hashes are all saved. The validation set is used only for reporting under a frozen protocol, and the model is not changed based on test results. When students need to tune parameters, only the training/development data should be made available; evaluate the sealed test set only after the model is frozen. Teacher-provided weight inference and student retraining are different workloads, and the provenance of artifacts must be saved for both.

![Figure 13-3 Supervised Convolution and Data Splits](../figures-en/ch13/learning.svg)

*Figure 13-3 Supervised Convolution and Data Splits.*

## 13.5 Video Alignment and Temporal Consistency

### 13.5.1 Which Time Does the Output Correspond To?

A video output corresponds to target frame k; do not select the clearest result from adjacent frames without knowing how things change over time. Which past/future frames are used in the frame window must be documented; even if outputs for different target times look similar, their errors cannot be computed directly against the same reference. The exposure midpoint, frame timestamp, and display time must also be distinguished.

**Worked example 13-9: Waiting for future frames.** At 30 fps, a window with two frames on each side must wait for at least the two frames following the target, giving a nominal wait of 2/30 seconds, or about 66.67 ms. An inference time of 5 ms does not make this end-to-end wait 5 ms; capture, queuing, copying, and display must also be counted. Causal methods can use only the current and past frames, so the task conditions are different.

### 13.5.2 Differences After Alignment Also Need Interpretation

A simple difference between adjacent outputs treats real motion as flicker. One can compare residuals after motion compensation within a specified target-coordinate system and valid, non-occluded regions; the residual still depends on motion estimation, interpolation, and brightness conditions, and is not a universal perceptual temporal score. A method and its evaluation cannot use ground-truth motion for free and then be described as automatically aligned.

**Worked example 13-10: Cheating by freezing the image.** The value of the same tracked point in two true target frames changes from 0.2 to 0.6, while the output is fixed at 0.4 in both; the output difference is zero, but each output has an error of 0.2 relative to the target. Minimizing the difference alone rewards freezing, so the content at the current time and the motion task must also be checked.

### 13.5.3 Fallbacks and Long-Term State

Recurrent networks or multi-frame fusion use historical state, so errors may persist. State-reset and fallback rules must be documented for scene cuts, occlusion, low texture, or failed motion estimation; fallback remains part of the complete output, and failed frames must not be deleted and renumbered. A causal method given the same input prefix should produce the same output prefix; tests can check whether it secretly reads the future.

The basic video extension first compares frame-by-frame SR with an explicitly specified multi-frame method on a short sequence with known motion, then introduces estimation errors. If future frames are required, do not call it zero-latency; if synthetic displacements are used, do not call it real-device tracking. Share the coordinate and timing contract with CH12, but specify the restoration target and crop again.

### 13.5.4 Joint Spatial and Temporal Evaluation

Save spatial errors at target times, structural observations in fixed regions, motion-compensated residuals, valid coverage, failures, and look-ahead. All methods must use the same crop and display; image quality changes must not be hidden by narrowing the field of view or changing the frame rate. For real videos without references, report only supported proxies and observations; do not fabricate generative ground truth.

![Figure 13-4 Available Video Frames and Costs](../figures-en/ch13/time.svg)

*Figure 13-4 Available Video Frames and Costs.*

## 13.6 Degradation Mismatch, Generated Details, and Mobile Costs

### 13.6.1 Single-Factor Mismatch Experiment

Testing with the same kernel validates restoration near the training model; adding a test with a blur kernel checks changes in degradation. L13 shares scene seeds and high-resolution references, and adds only box blur before input degradation; noise, compression, and color are not changed at the same time. Report in-domain and mismatched results separately; do not average them together and call it an overall improvement.

**Worked example 13-11: A local improvement can hide an overall decline.** The two regions have the same number of pixels. The baseline MSEs are 0.01/0.04, and the candidate’s are 0.008/0.05. Although the candidate improves the first region, it increases the mean from 0.025 to 0.029. If the pixel counts differ, the weighting must also be explained. Save text and texture ROIs so that failures are not masked by flat regions.

**Reasoning and transfer.** Equal areas give baseline (0.01 + 0.04)/2 = 0.025 and candidate (0.008 + 0.05)/2 = 0.029. A better first region cannot support an overall improvement. Transfer: use unequal pixel counts and preserve region-specific failures.

### 13.6.2 Evidence for Strokes and Text

This chapter generates strokes with fixed geometry; it has no natural-language character labels or OCR ground truth. Observations can identify disappearing edges, double lines, or local errors, but the experiment cannot be described as character recognition accuracy. A real text task requires authorized inputs, corresponding annotations, and independent scoring; save the restored image together with the original input.

When the same high-frequency texture is eliminated by downsampling, a learned model may output the average value favored by its training data. Failure regions are important results, not bad samples to be deleted. For out-of-range outputs, first check interpolation ringing, the training range, and phase; showing only a cropped image hides numerical distortion, so the complete array must also be submitted.

### 13.6.3 Size, Caching, and Tiling

**Worked example 13-12: 2× is not 2× the memory.** A 1280×720 RGB float32 image occupies 11,059,200 bytes, or 10.546875 MiB. After scaling to 2560×1440 along the two axes, it occupies 44,236,800 bytes, or 42.1875 MiB. This does not yet include low-resolution copies, features, weights, adjacent frames, or temporary buffers. Python objects or process RSS cannot be replaced by this payload-based estimate.

Tiled processing requires a neighborhood halo, with boundaries handled in full-image coordinates; independently replicating boundaries in each small tile may create seams. When stitching, compare the same locations against a full-image reference; reducing peak memory may also increase overlapping computation and copying. The choice of actual backend depends on CH17’s operator support and records of actual runs.

### 13.6.4 What Conclusions Can Be Carried Over to a Phone?

L13 records the inference kernel for this PC run on a small array, excluding training, generation, evaluation, and saving. It validates numerical behavior and the teaching mechanism; it cannot prove real-time performance on a phone. Before integrating the model into P03, reuse the weights and input contract, and check conversion, quantization, the actual backend, and the complete runtime; a faster model does not necessarily make the application proportionally faster overall.

**Worked example 13-13: Device example—estimating the work before deployment.** Consider deploying this chapter's 40-parameter convolutional head on R1, the Snapdragon 8 Gen 3 reference-phone scenario. Establish the CPU reference first, then verify model conversion and the available target runtime before comparing measured execution times; neither a platform name nor an advertised backend proves that this model runs there. The model in Section 13.4.1 reads nine scalar neighborhood values and produces four phase outputs per low-resolution pixel. Excluding bias additions, this requires 9×4=36 multiply-accumulates per input pixel. A 1280×720 input has 921,600 pixels, so the model requires 921,600×36=33,177,600 multiply-accumulates, approximately 33.18 million, plus four bias additions per input pixel [Teaching example values]. The four phase outputs already give 2× enlargement in each dimension, or 4× as many output pixels. This operation count is not a device timing estimate: quantization, transfers, synchronization, and scheduling require measurements on T1/T2 devices using CH15–CH17 and their labs. Remote profiling and local application timing have different measurement boundaries. Classroom question: if the same 3×3 input neighborhood instead produces sixteen phases for 4× enlargement in each dimension, how do the operation count and output storage change?

**Reasoning and transfer.** The baseline has 9×4=36 MAC/pixel, 33,177,600 total. Sixteen outputs give 144 MAC/pixel, 132,710,400 total and 16 times input pixel count. Teacher/source notes previously counted only 18 MAC/pixel; this is corrected. Transfer: count the nonlinear hidden layer separately and measure its actual CPU implementation rather than scaling milliseconds from this formula.

![Figure 13-5 Degradation and Resource Evidence](../figures-en/ch13/evidence.svg)

*Figure 13-5 Degradation and Resource Evidence.*

## 13.7 Classroom Exercises and Homework

Classroom activities are interspersed throughout the 90-minute lecture; predict first, then check using small arrays or a program.

| Activity | Section | Student activity | Observable output |
|---|---|---|---|
| E01 Two details from the same input | 13.1 | Average two groups of arrays and propose a third solution | Degradation calculation and explanation of non-uniqueness |
| E02 Fair interpolation comparison | 13.2 | Correct a comparison with different scales, boundaries, and color domains | Evaluation contract |
| E03 Do multiple frames complement each other? | 13.3 | Mark the same/different sampling phases and occlusions | Coverage and valid-mask map |
| E04 Sharp but wrong | 13.4, 13.6 | Distinguish observation, evidence, and hypothesis for text regions | Text-failure diagnosis card |
| E05 Video costs | 13.5, 13.6 | Calculate two-frame look-ahead and 2× output storage | Timing/memory budget table |

Homework H01—H06 consists of basic tasks, while H07—H08 are research extensions; graduate students must also perform ablations and provide evidence. The teacher’s answers are maintained separately and are not included in the student text.

| Question / type | Prompt | Evaluation focus |
|---|---|---|
| H01 / Concept | Distinguish interpolation, constrained reconstruction, learned priors, and new observations; explain why data consistency cannot guarantee uniquely true details. | Observations and priors |
| H02 / Calculation | Apply two-point averaging to the two array groups above, then construct a third, different solution; keep the grouping start fixed and explain the conclusion after changing the sampling phase. | Forward model and non-uniqueness |
| H03 / Calculation | Calculate the byte and MiB sizes of 1280×720 and two-axis 2-fold RGB float32 outputs; calculate 30 fps and the look-ahead time for two frames, and list costs not included. | Area, units, and time |
| H04 / Concept | Compare pixel error, perceptual appearance, text correctness, and video flicker; explain the limitations of a single metric. | Evaluation target and reference |
| H05 / Diagnosis | For character distortion, repeated-texture artifacts, and video flicker, list candidate causes and checks that can distinguish them. | Degradation, training, alignment, and display |
| H06 / Design | Freeze the scene split, kernel, noise, scale, boundary, crop, domain, MAX, and text observation for the bicubic and learned baselines. | Reproducible fair comparison |
| H07 / Research | Keep the model and training volume fixed, change one loss or degradation condition, compare same-domain and new-kernel tests, retain failures, and explain whether there is overfitting. | Single-factor ablation and generalization |
| H08 / Research | Define the target time, occlusion mask, temporal error, and latency for single-frame, causal multi-frame, and future-frame methods; design motion and static tests. | Temporal contract and joint evaluation |

### Assigned classical and trainable routes

Implement [SR sampling/assembly/fitting](../companion/chapter_13/sr.py) for the core route and [forward, gradients and optimizer](../companion/chapter_14/learning.py) for advanced T15. Core T14 uses replicated 3×3 blur followed by even-phase point samples; original L13 uses 2×2 block averaging and half-pixel bicubic interpolation. Freeze one contract when ranking methods; the two reports are separate.

T15 uses ten inputs: row-major 3×3 scalar patch plus bias 1, with center at index 4. Hidden h=tanh(XW1), W1 shape 10×16; append bias to h and use W2 shape 17×4. Output repeats the observed center as a residual base plus four learned phases. MSE averages all N×4 outputs. If G=2(prediction−target)/(4N), then dW2=FᵀG and dW1=Xᵀ[(G W2_without_biasᵀ)⊙(1−h²)]. Both matrices update; the fixed-feature ablation freezes W1 only.

Adam maintains first/second gradient moments 0.9/0.999, bias-corrects with update count, and applies learning rate 0.003 with epsilon 1e−8. Batch 288, max 180 epochs, patience 30 and validation improvement 1e−7 are frozen teaching settings. Groups 100–119 train, 200–204 validate, 300–304 test are split before patches. Checkpoint selection is validation-only; test is read once after freezing. The [model card](../models/t15/MODEL-CARD.md) and [actual training record](../models/t15/training.json) describe this route.

The retained run selects epoch 97, validation MSE 0.00057745097 and W1 change norm 1.47956. Mean matched test MSE is learned 0.00107620613 versus linear 0.00106064690: learned features slightly underperform this baseline. Frozen features and paired augmentation are separate ablations. Mirror high-resolution odd-seed scenes first, then regenerate blurred/even-phase low-resolution inputs; mirroring the low-resolution image alone changes the phase. No-blur testing measures a single degradation change, not real-device transfer.

Submit finite-difference evidence for feature/bias/head gradients, curves and selected checkpoint, frozen/augmentation ablations, grouped test rows, a phase or blur transfer, and retained text/support failures. Predictions reload within 1e−8 on declared CPU; timing is measured separately. This scalar low-resolution model supplies optimization pedagogy for CH14, but is not a RAW-to-RGB ISP.

## 13.8 Lab L13: Fixed Degradation, Training, and Mismatch

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 13: [`sr.py`](../companion/chapter_13/sr.py) (T14 2× forward degradation, patch assembly, and linear phase fitting), [`learning.py`](../companion/chapter_14/learning.py) (T15 explicit NumPy backprop and Adam), and [`data_pack.py`](../companion/chapter_18/data_pack.py). Run: `PYTHONPATH=english python3 -m companion.chapter_13.sr --output /tmp/ch13-sr` and `PYTHONPATH=english python3 -m companion.chapter_14.learning --output /tmp/ch13-learning`.

Core route about 4 hours: protocol 25, input/interpolation 45, model 65, evaluation/mismatch 70, report 35 minutes. T0 The standard library is sufficient to run this; larger networks or video training can be covered in a research project.

```sh
python book/tools/labs/l13_sr.py --output /tmp/ch13-l13-v1
python -m unittest discover -s book/tools/tests -v
```

The program independently generates 24×24 high-resolution scenes and 12×12 inputs, then splits by scene before extracting training samples. Training reads three groups of references; the inference function reads only the low-resolution arrays and frozen weights, while evaluation reads reference.json. The model convolves 3×3 inputs into four phases and trains on 300 internal low-resolution positions; λ=0.01. The instructor can seal the validation/test sets; students must not modify the weights based on test results.

*Table 13-1 specifies the reproduction contract.*

| Item | Frozen values and records |
|---|---|
| Data and license | CH13-L13-V1, independently generated for this book; seed, scene groups, generation code version |
| Signal domain | Normalized scalar teaching signal; PNG is for direct eight-bit viewing and is not used as metric input |
| Degradation | 2×2 block averaging; mismatch initially adds only 3×3 box blur, with replicate boundaries |
| Interpolation | a=−0.5 cubic kernel, half-pixel coordinates, replicate boundaries, same output size |
| Training | Three train scenes, 300 samples, 40 parameters, sum of squares + ridge regularization; bias is also decayed |
| Evaluation | Full HR, excluding an edge margin of 2; fixed stroke/texture regions; MAX=1; same-domain and mismatch reported separately |
| Resources | One warm-up and three kernel timings; float32 payload and device to be measured separately |

After completing the steps, check the configuration, hashes, and input dimensions. First inspect the bicubic constant/edge behavior, then compare the model phases and full range. Explain failures region by region: do the stroke edges, averaged fine textures, and mismatch blur each match the prediction? Do not change the criteria based on a single viewing image. Store reference arrays and method outputs in separate files, and save the weights separately.

Deliverables include inputs.json, reference.json, weights.json, config.json, stages.json, metrics.csv, resources.json, and PNGs for same-domain/mismatch cases. The quality table has three ROIs for each case/method, for a total of 60 rows; low-resolution consistency is repeated for each region, but in summaries it is counted only once per method/case. out_of_range is the number of pixels in the full output, not the ROI proportion. See the answer directory for the instructor snapshot.

Submit a 2–3-page report, data/weight sources and checksums, comparisons using the same crop, same-domain and mismatch tables, stroke failures, resources, and reproduction commands. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%. The training script can serve as an inference artifact generator; if a research extension modifies the model or video, it must independently specify the training volume, motion, temporal, and evaluation conditions.

## 13.9 Project Transfer and Reading

Deliver an “SR input and detail evidence card”: scale, domain, degradation, split, target time, reference basis, failures, and costs. P03 Before integrating this fixed model, complete a numerical comparison using the same input; P04 may change just one loss, degradation, or video organization. Larger networks, real images, and on-device backends are distinct extensions; do not change them all together and then attribute the result to a single algorithm.

The reading sequence can start with SRCNN’s supervised convolutional mapping, proceed to the perception–distortion trade-off, and then move to BasicVSR’s propagation and alignment. Original sources and the actual reading scope are given in [Source card](../editorial/ch13-source-card.md); this chapter’s single-layer head does not reproduce those papers. In review, you should be able to explain what the input lacks, what the prior supplies, what the reference supports, and what time and memory cost.
