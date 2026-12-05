# Chapter 07: Image Quality Evaluation, Experimental Design, and Tuning

How should results with stronger denoising and stronger sharpening be compared and selected? The minimal ISP in Chapter 3 offers a reminder: an incorrect sampling phase may produce slightly lower error in a certain high-frequency ROI, so a single score is insufficient to accept an incorrect setting. Chapter 4—Chapter 6 also show that search lock, achieving the target brightness, and neutral gray cards can all be separate from task success. This chapter turns evaluation into an auditable chain of evidence: define the task, determine the reference and comparison domain, freeze the protocol, run controlled comparisons, select a candidate subject to constraints, and then check it using inputs not involved in the selection.

**Learning objectives**

1. Relate details, noise, color, artifacts, and temporal phenomena to regions, observations, and metrics; explain the scope of evidence under reference and no-reference conditions.
2. Fix the input, registration, cropping, display, and metric implementation; calculate MSE/PSNR, review SSIM, and evaluate six parameter combinations and perform single-factor ablations.
3. Select an approach according to quality and resource constraints specified in advance, and report per-scene values, validation failures, uncertainty, and scope of transfer.

Allow 60–90 minutes of reading, 90 minutes of discussion and approximately 2 hours for core L07. Scene-group bootstrap or observer-design work adds about 1 hour. Core students implement a comparison component and diagnose a misleading comparison; advanced work adds grouped uncertainty. Prerequisites are the fair comparisons in Chapter 1, noise and units in Chapter 2, and data domains in Chapter 3; Chapter 4—Chapter 6 serve as examples of control and color. The basics require means, squared error, and logarithms; graduate students additionally conduct paired statistical tests and observer experiments. Commercial scoring, standards certification, and real smartphone power measurements are not required in the basic work.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_07/`](../companion/chapter_07/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_07)) — core modules [`evaluation.py`](../companion/chapter_07/evaluation.py), [`iqa_tuning.py`](../companion/chapter_07/iqa_tuning.py); lab runner [`run_lab_l07.py`](../companion/chapter_07/run_lab_l07.py); device capture and analysis [`analyze_ch07.py`](../companion/chapter_07/analyze_ch07.py) and [`capture_ch07.py`](../companion/chapter_07/capture_ch07.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch07_google/`](../data/captures/ch07_google/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL ; read the [Chapter 7 real-device report](../data/captures/ch07_google/CH07_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 7 dataset folder (`ch07_google`)](https://drive.google.com/drive/folders/16D_7MqZzAa0izyOmJItdeRCNe5IGld_7) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 7.1 Details, Noise, Color, and Artifacts

### 7.1.1 Observations, Tasks, and Evaluation Regions

“Better” requires first specifying the object of evaluation. Reading text in the dark, portrait appearance, and accurate color recording may call for different processing. First describe the observation, such as “random speckles in flat dark regions” or “a bright band beside an edge”; then describe the task, such as reducing fluctuations in dark regions or preserving the strokes of text. Finally, choose the region and metric. Do not first pick a convenient score and then interpret it as representing all image quality.

Observations should use the same coordinates, display mapping, and scale. Enlarging one image and shrinking another, or choosing only clear crops for one approach, changes the evidence. The basic experiment sets four fixed regions—dark areas, slanted edges, fine textures, and color patches—and also retains an overall region. Overall averages help summarize; local values help explain. Report both together: do not ignore failure in a task region just because the overall result is better.

**Worked example 7-1: Overall values conceal local failure.** Suppose the MSE of each of nine equal-sized regions falls from 0.01 to 0.005, while that of one critical text region rises from 0.01 to 0.04. Overall MSE falls from 0.01 to 0.0085, but the error in the text region quadruples. If the task requires readable text, the overall improvement is not sufficient to accept the approach. This example assumes equal-area regions; when areas differ, they should be weighted by an explicit sample count.

Nine equal regions contribute 9×0.005 and the critical region 0.04; divide their sum by ten to get 0.0085. The text region grows fourfold. Transfer: recompute with a text area one tenth as large, and decide whether area weighting answers the task.

Evaluation regions have a task-related basis as well as statistical conditions. Flat dark regions are used to observe fluctuations, edges to observe transitions and overshoot, fine textures to observe erased structure, and color patches to observe channel bias. If a region itself contains real texture, its variance no longer represents noise alone; if an edge moves, difference statistics also incorporate positional changes. Giving each region a note explaining its purpose is more useful than naming it something like “quality region.”

### 7.1.2 Detail, Fluctuations, Color, and Structure

Details include real structure, but may also include amplified noise. An increase in gradient energy can result from a narrower true edge, unsharp-mask bright and dark bands, or random high-frequency disturbances. Proxy statistics in Chapter 4 therefore require fixed targets and processing conditions; this chapter checks structural differences against an independent reference and does not treat high gradient values as automatic proof of focus or information recovery.

For fluctuations in flat regions, specify which quantity is being measured. Spatial variance may include fixed-pattern noise and illumination gradients; temporal variance may include motion and light-source fluctuations. If a fitted plane is subtracted before calculating the residual, record the fitting rule; this operation may also remove real structure. The basic synthetic reference provides a known flat patch, giving direct pixel error a clear meaning, whereas real captures require a separate check that the region is actually flat.

Color observations should include at least neutral and chromatic colors. Neutrality in a gray patch can verify one compensation relationship, while errors in chromatic patches can reveal additional channel-mixing problems. In the saturated inputs of Chapter 6, the correct illumination direction still leaves nonzero target linear-color error. This chapter evaluates estimated parameters and pixel outputs separately; it does not combine angle, color MAE, and image PSNR into a single unitless score.

**Worked example 7-2: Two explanations for a smoother flat region.** For reference [0.4, 0.4, 0.4, 0.4], result [0.39, 0.41, 0.39, 0.41] has a mean of 0.4 and an MSE of 0.0001. The constant result [0.3, 0.3, 0.3, 0.3] has zero spatial variance but an MSE of 0.01. Without a reference, “smoother” supports the claim that fluctuations have decreased, but does not automatically support the claim that brightness is correct.

### 7.1.3 Interpolation, Cropping, Overshoot, and Temporal Failures

Artifacts should be described by their observable form and conditions. Bright or dark bands near edges, incorrect phase in repeated textures, color fringes, and out-of-range values may arise at different stages. First save stage outputs, find where the difference first appears, and then check the cause by changing one factor at a time. Seeing a bright band in the final JPEG is not enough to distinguish filtering, tone, and display effects on its own.

This chapter uses the amount by which a region exceeds the reference range as a simple edge cost. It includes deviations caused jointly by noise and processing, and is not named pure sharpening overshoot. To measure true step-edge ringing, fix the noiseless edge profile, position, and baseline range, and measure before and after processing separately. This specialized metric answers a different question from the rough regional check in L07.

Temporal failures also require recording what happens over time. The first brightness hit in Chapter 5 may subsequently leave the tolerance range; the smoothed gain in Chapter 6 may ultimately be accurate but adapt very slowly. Evaluating only the final frame misses the transition. Record image, control, and resource tasks separately, then select according to explicit requirements; do not directly average quantities with different units.

### 7.1.4 Metrics and Causal Hypotheses

Table 7-1 links each observed phenomenon to a task, and each metric to the conditions under which it is valid.

*Table 7-1: First connect phenomena to tasks, then connect metrics to conditions.*

| Observation and task | Region/unit | Evidence with reference | Limited observations without reference |
|---|---|---|---|
| Random fluctuations in dark regions | Flat patch, squared linear values | MSE, residual structure | Variance and profile; texture must be ruled out |
| Edge detail and bright/dark bands | Fixed slanted edge, pixels/amplitude | Error, range deviation, profile | Edge appearance; does not automatically indicate focus |
| Fine-texture preservation | Fixed texture patch | Regional MSE, specified SSIM | Observation under the same display and task performance |
| Neutral and chromatic bias | Specified color patches, linear channel values | Error against fixed reference colors | Neutral-color observation, not complete color accuracy |
| Control fluctuations | Fixed event, frames/seconds/degrees | Actual value, sustained confirmation, labels | State trajectory; do not fill in nonexistent ground truth |

A single abnormal value usually allows for multiple candidate causes. Increased edge error may result from misalignment, blur, or overshoot; increased fluctuations in a flat region may result from capture noise, gain, the light source, or display stretching. Diagnostic checks should be able to distinguish among them—for example, first fix the geometry, then compare before and after processing; first fix the exposure, then observe the light source. Listing causes without checks that distinguish between them does not yet constitute an executable experiment.

**Classroom exercise E01: Turn observations into tasks.** For dark regions, edges, color, and control fluctuations, write one task, region, unit, and check for each. Explain which statement must be changed to a limited observation when a reliable reference is unavailable.

## 7.2 Reference, No-Reference, and Perceptual Evaluation

### 7.2.1 Reference Sources and Alignment Conditions

A reference is not automatically “the image that looks best.” It may come from a known generator, calibrated capture, task label, or specified processing target. A synthetic reference can define pixel correspondences within its model, whereas a real long-exposure reference may contain motion, blur, and different illumination. Before choosing one, ask what the reference represents, whether it shares the same time and geometry as the observation, and what errors it may itself contain.

L07 directly generates ideal target linear RGB, then adds known random degradations to form the observation. The reference does not pass through the filter being evaluated and therefore does not change with candidate parameters. It represents only four simple region types, specified colors, and a noise model; it cannot prove that real ISP output must approach the same target. The advantage of synthetic ground truth is that it can be audited, and its scope must also be preserved.

**Worked example 7-3: Treating a baseline as ground truth makes the evaluation circular.** Two outputs, A and B, differ. If A is set as the reference, A's MSE must be zero; if B is set as the reference, B's MSE must be zero. This result only indicates self-consistency. Using an algorithm as a proxy reference can be used to study differences from it, but cannot prove that it has recovered the real scene.

Real captured paired references also require recording the capture group, lens, exposure, illumination, motion, and registration. Averaging multiple images may reduce some independent noise, but may also erase motion structure. When reference uncertainty is substantial, report how it was formed and its limitations. A small pixel error may mean the result has imitated defects in the reference; a large one may also result from the reference and input being out of sync.

### 7.2.2 No-Reference Evaluation and Proxy Statistics

No-reference evaluation does not mean evaluation is impossible; it means the question must change. One can observe out-of-range values, fluctuations in flat regions, repeated flicker, task recognition rates, or anonymous preferences; each has its own conditions. Without clear ground truth, gradients can only serve as a sharpness proxy, and neutrality in a gray patch can only serve as local color evidence. The word “quality” in the name of a statistic is not proof that it covers all imaging tasks.

Learned no-reference scores also depend on training objectives and distributions. A model may fit human ratings, or it may predict a specific degradation category; the meaning of its output may not hold when the input domain and viewing conditions change. Before using one, check the original method, version, input requirements, and training scope, and validate it on your own task. The basic L07 does not introduce such a model, to avoid mixing additional dependencies and unverified generalization into the six-filter comparison.

No-reference checks can complement reference metrics. Reference MSE assesses pixel differences, range checks detect illegal output values, and temporal checks detect intermittent failures. If a method has lower average MSE but periodic flicker, the former does not negate the latter. Evaluation reports should accommodate conflicting evidence from multiple sources and then make a decision based on the task, rather than seeking a single score to flatten the conflict.

### 7.2.3 Blind Evaluation Under the Same Conditions and Subjective Preference

Subjective experiments require a clearly defined question, such as “Which set of text is easier to read?” or “Which set of shadow regions looks more natural?” Different questions should not be combined into an undefined measure of likeability. Anonymous labels, the same display mapping, the same scale, and randomized order can reduce some biases; the screen, ambient lighting, viewing distance, and task instructions still need to be recorded.

**Worked example 7-4: Display conditions change what is observed.** Result A uses a fixed [0, 1] mapping, while result B is stretched using its own minimum and maximum values. Even if their linear data are identical, they may appear to have different contrast. Such a preference mainly compares display strategies. If the question concerns filter output, use a uniform mapping; if the question is the automatic display strategy itself, explicitly list it as a variable.

Small-scale classroom observations are used to practice asking questions and detecting local differences, not to establish a universal ranking of human vision. Record the number of observers, task, order, and choices for each scene, and retain cases where observers could not distinguish or declined to choose. Do not count only opinions that support your own method. Graduate students can design repetition and counterbalanced order, but should not treat the same observer repeatedly viewing the same image as many independent population samples.

### 7.2.4 Boundaries of Conclusions from Synthetic and Captured Images

Conclusions should start from the scope of the evidence: “Under these four generated inputs, the fixed domain, and the stated constraints, a candidate was feasible on the development set, with two failures observed during validation.” This is easier to review than “a certain filter is the best.” Extending to real-world scenes requires new data, real degradations, registration, and task-based evaluation. Simply adding more synthetic pixels does not show that the result transfers.

The subject labels in Chapter 4, the known illumination step in Chapter 5, and the regional illumination ground truth in Chapter 6 each have their own scope. They support specific checks of control rules, but cannot be converted into real-lens success rates, real exposure calibration, or standard color certification. Retain the task contract and sources of failure so that later systems chapters can determine what additional evidence is needed.

There is no fixed hierarchy of importance among references, proxies, and preferences. A color-measurement task may prioritize a standardized reference, a creative task may prioritize viewing results for a defined population, and a real-time task is also subject to resource constraints. The key is to specify the objective first, then explain what question each piece of evidence answers and what remains unanswered.

## 7.3 Conditions and Limitations of MSE/PSNR/SSIM

### 7.3.1 Domain, Region, and Channels of MSE

For N scalar samples with geometric correspondence in the same data domain, mean squared error is defined as in Equation (7-1):

$$
\mathrm{MSE}=\frac{1}{N}\sum_{i=1}^{N}(x_i-r_i)^2\tag{7-1}
$$

x is the candidate, and r is the fixed reference. L07 includes all RGB channels in the ROI, and the denominator is the number of pixels multiplied by three; the colors are not first converted to luminance. MSE has units equal to the square of the data units, so numerical values for normalized linear values and 8-bit code values cannot be compared directly. It is more sensitive to large errors, but does not record where errors occur or indicate preference in viewing the image.

**Worked example 7-5: Same MSE, different locations.** r=[0.2, 0.2, 0.8, 0.8], A=[0.3, 0.1, 0.9, 0.7], B=[0.2, 0.2, 0.6, 0.8]. All four error magnitudes for A are 0.1, while only the third point of B has an error of −0.2; the sum of squared errors for both is 0.04, and both have an MSE of 0.01. The fluctuations in A and the local edge deviation in B have different structures, which a single average misses.

A has errors [0.1, −0.1, 0.1, −0.1]; B has [0, 0, −0.2, 0]. Both squared sums are 0.04 and divide by four. Transfer: define a critical-pixel mask and test whether the tied whole-array ranking persists.

Whether clipping is applied before averaging errors also changes the conclusion. Limiting out-of-range output may make it closer to an in-range reference, but the limiting discards information about processing that exceeded the range. In this chapter, pixel metrics are computed on target linear RGB before output clipping, and out-of-range values are reported separately; do not clip one group first and leave the other unclipped. If the task requires image error on the delivered image, a separate post-clipping metric can be added, with the same clipping location for both groups.

### 7.3.2 PSNR and Explicit MAX

Peak signal-to-noise ratio is a logarithmic expression of MSE at a fixed scale (Equation (7-2)):

$$
\mathrm{PSNR}=10\log_{10}\!\left(\frac{\mathrm{MAX}^2}{\mathrm{MSE}}\right)\tag{7-2}
$$

For the same MAX, a smaller MSE means a larger PSNR; therefore, they do not provide two independent sources of pixel-error information. For the teaching normalized target linear domain, MAX is fixed at 1, and the numerator is not changed even if the result is out of range. The 8-bit example fixes MAX at 255; do not use the maximum value of each result separately. PSNR is expressed in dB. When MSE is zero, record positive infinity or an exact match; do not add an arbitrary small constant to conceal the boundary case.

**Worked example 7-6: Scale transformation preserves PSNR.** r=[0, 64, 128, 255], x=[0, 60, 130, 250], sum of squared errors 45, MSE=11.25; with MAX=255, PSNR is approximately 37.6193 dB. After both arrays are divided by 255, MSE=11.25/65025, MAX=1, and PSNR is unchanged. Changing only the arrays or only MAX would break the equivalence.

Squared errors are [0, 16, 4, 25]. Scaling both arrays by 255 scales MSE by 255², canceled by the same MAX change. Using MAX=255 on normalized data would inflate PSNR by about 48.13 dB. Transfer: audit both values and metadata rather than just the metric label.

“How many dB higher” still requires a fixed task and domain. Linear-domain error and encoded-domain error weight shadow regions differently, so the two PSNR values cannot substitute for each other. Reports should indicate the domain and MAX in the column headings and include the ROI. Converting unspecified RGB to luminance, changing color space, or using only one channel each constitutes a new protocol.

### 7.3.3 SSIM Windows, Constants, and Aggregation

SSIM measures similarity through local luminance, contrast, and structural relationships. A commonly used combined form given in the original paper is [2]:

$$
\mathrm{SSIM}(x,r)=\frac{(2\mu_x\mu_r+C_1)(2\sigma_{xr}+C_2)}{(\mu_x^2+\mu_r^2+C_1)(\sigma_x^2+\sigma_r^2+C_2)}\tag{7-3}
$$

μ is the local weighted mean, σ² is the weighted population variance, and σxr is the covariance. The constants C₁=(K₁L)² and C₂=(K₂L)² depend on the specified range L. Window size, weights, boundaries, variance denominator, channels, and aggregation all affect the result; the name SSIM alone is not enough to establish comparability. The paper's luminance evaluation must be distinguished from this chapter's per-RGB-channel extension; the teaching results should not be presented as standard certification.

L07 fixes an 11×11 Gaussian weighting window with σ=1.5, normalized weights, and weighted population moments without an unbiased correction; K₁=0.01, K₂=0.03, and L=1. The reference and candidate are first limited to linear RGB in [0, 1], then computed channel by channel and averaged with equal weights. At image boundaries, only complete windows are used; the ROI selects windows by their center positions, and windows may extend across the ROI boundary. The number of centers is recorded. This differs from the input range for unclipped MSE; make sure the column name explicitly says `ssim_clipped_linear`.

**Worked example 7-7: Checking identical inputs.** When x=r, the means, variances, and covariance are respectively equal, so the numerator and denominator of Equation (7-3) are identical and SSIM=1, including for constant patches. An implementation should pass this check within floating-point tolerance. This verifies a basic identity, but does not yet prove that geometry, window selection, and channel handling all conform to this chapter's protocol.

The small-array worked example 7-5 cannot be directly applied to an 11×11 implementation; with only four points, it cannot provide the specified window. An instructor may define a smaller window separately to illustrate the structural idea, but its numerical results must not be entered in the same-name result column for L07. Arbitrarily reducing the window to obtain the desired ranking also changes the protocol. The basic experiment has already run the fixed implementation; any newly added metric that has not been run should be marked as pending measurement.

### 7.3.4 Same Score, Different Structures

SSIM is not a complete perceptual model for every task. Window averaging may mask text errors in small regions, channel averaging may mask deviations in a particular color, and range limiting may hide the magnitude of out-of-range values. A higher SSIM does not automatically prove focus, color accuracy, or population preference. Considering it alongside local MSE, profiles, out-of-range values, and task observations can help locate disagreements, but does not guarantee that disagreements will disappear.

When metrics conflict, first check the implementation conditions. If two methods rank differently under MSE and SSIM, this may be due to structural weighting, or it may simply be because the input domain, clipping, or windows differ. Audit the protocol before interpreting task differences. Do not respond to a conflict by choosing the metric that supports your own conclusion; retain the motivation, conditions of use, and results for any added metric.

**Classroom exercise E02: What the same score misses.** Hand-calculate the MSE and PSNR with MAX=1 for 7-5, and plot the error locations; explain why both groups have 20 dB and why regional and structural observations are still needed. Check the scaling for 7-6; do not select a separate MAX for each result.

## 7.4 Fixed Inputs, Registration, Cropping, and Display

### 7.4.1 Evaluation Contract

Before evaluation, write a frozen contract that includes at least the task, data IDs, reference source, domain, dimensions, color representation, MAX, ROI, boundaries, metric version, clipping location, display, random seed, development/validation use, and resource accounting. Freezing does not mean it can never be changed; rather, a change creates a new version and requires rerunning all comparable items, not just the underperforming candidate. Table 7-2 provides an evaluation contract template that you can copy and extend.

*Table 7-2: Evaluation contract template; copy and add task-specific fields as needed.*

| Item | Fixed L07 convention | Evidence to save |
|---|---|---|
| Input and reference | 32×48 target linear RGB, additive noise | Generation settings, seed, input hash |
| Processing | Fixed smoothing followed by fixed sharpening | Six parameter sets and mirror boundaries |
| Pixel error | Before output clipping, MAX=1 | MSE, PSNR for each scene/ROI |
| SSIM | Clipped linear RGB, 11×11 Gaussian | Implementation version, number of centers, and parameters |
| Viewing | Same range limiting, sRGB encoding, and rounding | PPM and floating-point CSV at matching coordinates |
| Selection | Development scenes and frozen thresholds only | Feasible set, selection, and validation failures |
| Resources | Theoretical sample reads; optional CPU measurement | Measurement segment, environment, repetitions, and units |

A data ID identifies a task version, while a hash identifies the actual input content; they serve different purposes. If data with the same name are regenerated with changed parameters, the ID alone cannot prove that the input is the same. Candidate outputs should also have their configurations saved to avoid files with the same name but different actual parameters. The basic program records generation settings and a shared input hash in the configuration, while the metrics table retains the scene, settings, and ROI.

### 7.4.2 Matching Geometry, Color, and Encoding

Pixel error requires corresponding positions to represent corresponding content. Real captures may require registration; the transformation model, interpolation, valid region, and estimation inputs all need to be recorded. Selecting the most favorable translation separately for each algorithm would make the comparison include different geometric optimizations. One can first estimate the transformation using a shared reference and a predetermined method, then freeze the valid region; if the algorithm itself changes geometry, evaluate that as part of the system output.

**Worked example 7-8: Shifted by one pixel.** r=[0, 0, 1, 1]; shifting the same content one position to the right and padding the left with zero gives x=[0, 0, 0, 1], MSE=0.25, and a PSNR of approximately 6.0206 dB for MAX=1. Here, the high error comes from position, not necessarily from noise. Switching to a circular shift would also change the boundary, so the rule must be stated; do not switch to the best alignment after seeing the results.

Only the third sample differs, by −1; its squared error 1 divides by four to yield 0.25. Correct matching must be frozen before evaluating the methods. Transfer: distinguish an algorithm that changes geometry from a processing-only comparison.

Color matching likewise requires correspondence. Sensor RGB, target linear RGB, and encoded RGB cannot be directly subtracted; their primaries, white points, and nonlinearities differ. If a color transform is applied before evaluation, use the same definition for the reference and candidate, with fixed parameter sources. Automatic white balance or exposure matching may remove errors that the algorithm is supposed to handle; include it only when the task allows, and report results both before and after matching.

### 7.4.3 ROI, Boundaries, and Consistent Viewing

Filter boundaries change the output. The L07 3×3 kernel is the outer product of the vector (1, 2, 1), divided by 16; mirroring does not repeat the endpoint: −1 in one dimension maps to 1, and n maps to n−2 for a length-n signal. Changing this to endpoint replication, zero padding, or circular padding produces a different implementation. Define the metric ROI before viewing the results; do not improve the average by cropping out artifact regions.

The valid boundary for SSIM also differs from the pixel ROI. A complete 11×11 window requires its center to be at least five pixels from the image boundary; some centers in the dark-region ROI are therefore excluded. The program reports the number of window centers for each ROI, reminding students that this denominator is not the number of RGB scalar values. A window crossing region boundaries may contain structure from neighboring regions; this fact must be kept in mind when interpreting local SSIM.

**Worked example 7-9: Hand calculation with mirrored endpoints.** For the one-dimensional signal [0, 1, 0], the kernel [1, 2, 1]/4 uses [1, 0, 1] at the first point, yielding 0.5. With endpoint replication, it instead uses [0, 0, 1], yielding 0.25. Both are valid definitions, but they do not produce the same result. The kernel name cannot replace a boundary convention.

At index zero, nonrepeating reflection maps −1 to 1, so (1+0+1)/4=0.5. Replication maps −1 to 0, so (0+0+1)/4=0.25. Transfer: which border test would expose a changed filter boundary while an interior test stays equal?

Use a consistent range, encoding, and rounding for comparison copies; retain unclipped values in floating-point output. Use the same scale and interpolation rule for magnified views, and fix the range of the color bar as well. If each heat map is stretched automatically, tiny and large differences will look equally strong; an automatically stretched auxiliary image may also be provided, but the primary comparisons must share a color scale and indicate the units.

### 7.4.4 Freeze and audit

A protocol audit can start with the earliest divergence: Are the input hashes identical? Are the dimensions and domains consistent? Are the parameters correct? At what stage do the outputs diverge? Did the metric read the correct files? This kind of check narrows down possible causes better than repeatedly rerunning the final score. After the code passes basic identity checks, use hand-calculated arrays to verify the denominator, boundaries, and scaling.

Experimental changes should have their motivations recorded. For example, if a development trial finds that a threshold makes all candidates infeasible, it may be revised based on the task and development evidence, and then frozen; validation scenes not used in selection must not be used to quietly relax constraints. If redesign based on validation is truly necessary, that batch of inputs has become development information, and a new independent validation set is needed. Retaining failures is necessary to track this process.

**Classroom exercise E03: Repairing an unfair comparison.** The two results use different translations, one is scored in the linear domain and the other in the encoded domain, and the displays are stretched separately. Write a revised contract specifying which items must be recomputed; do not merely give the two columns of numbers the same name.

## 7.5 Parameter sweeps, ablations, repetitions, and statistics

### 7.5.1 Parameter grid and baseline

The six groups consist of smoothing off/on and unsharp masking with α=0/0.5/1. No smoothing with α=0 is the shared baseline. The pipeline first smooths, then constructs the unsharp mask by subtracting its low-pass result from the current base:

$$
b=\begin{cases}x,&s=0\\\mathrm{LP}(x),&s=1\end{cases},\qquad o=b+\alpha\bigl(b-\mathrm{LP}(b)\bigr)\tag{7-4}
$$

When α=0, the program directly copies the base and skips the unnecessary second low-pass operation; resource calculations follow the branch actually executed. Turning on smoothing and increasing sharpening may simultaneously reduce dark-region fluctuations and damage fine texture; the result depends on frequency, noise, and edges. Before the experiment, first predict trends in each region, then inspect the table; retain incorrect predictions as material for examining students' understanding of the model.

**Worked example 7-10: Combined and individual effects.** From s0-a 0 to s1-a 0, only smoothing changes; to s0-a 0.5, only unsharp masking changes; to s1-a 0.5, both change. The difference between the last group and the baseline cannot be attributed entirely to smoothing. To study interaction, compare the effect of the same increase in α with smoothing on versus off.

For each scene, the reference and observation are generated only once, and all candidates share the same noise realization. Regenerating noise when changing parameters mixes input randomness into processing differences. The basic setup uses a fixed seed and saves the inputs; the parameter loop calls only the processing function. Different scenes have different generation settings, and neighboring crops from the same image cannot be treated as independent scenes.

### 7.5.2 Individual ablations and interactions

Parameter sweeps are used to select within the permitted grid, while ablations are used to explain the contribution of a particular module. They can share outputs, but the report should identify the question each addresses. An individual comparison keeps the input, boundaries, color, display, and other parameters the same; if other parameters are retuned for each method, the comparison is between complete configurations and can no longer be described as the effect of a single factor.

An interaction means that the effect of one change depends on another setting. Unsharp masking applied to a smoothed base may produce a different result from applying it directly to a noisy image. Per-scene differences can reveal this variation, but the mechanism cannot be judged from a single overall average. Use local profiles and known structures to indicate which evidence supports the interpretation and which causes remain only possibilities.

Ablations should also retain negative results. If a module helps in dark regions but harms fine texture, that is a task trade-off; unfavorable ROIs should not be removed from the table. If claiming that a module corrects color, a color task and a fixed reference are needed; dark-region MSE alone is insufficient. Every conclusion must point to the specific column and comparison it actually uses.

### 7.5.3 Development set, validation set, and retaining failures

The development inputs for L07 are dev_a and dev_b, and the validation inputs are val_a and val_b; they differ in texture period, edge position, noise seed, and amplitude. The development stage is used to determine candidates and thresholds, while the validation stage only checks the frozen rules. A small synthetic validation set provides specific counterexamples but does not yet estimate coverage of real-world scenes. Figure 7-1 shows how candidate selection is kept separate from checking.

```mermaid
flowchart LR
    D["Development inputs and shared baseline"] --> G["Freeze the six-group grid"]
    G --> C["Freeze quality and compute constraints"]
    C --> S["Development feasible set and candidates"]
    S --> V["Independent validation inputs"]
    V --> R["Per-scene results and retained failures"]
    R --> N["New design requires new validation"]
```

*Figure 7-1: Selection and checking are separate. Validation failures are part of the deliverable.*

A development trial in this edition initially used a texture MSE upper limit of 0.008, making all candidates infeasible; based solely on the development trial, it was revised to 0.009, then frozen together with dark-region 0.001, edge-range deviation 0.06, and sampling reads 41472. These thresholds are settings for a teaching task, not image-quality standards; validation results were not involved in the revision. Students using this edition should freeze these values as given; they may also define another version during their own development stage, but must retain the rationale for the change.

**Worked example 7-11: Development feasibility does not guarantee validation success.** In the companion implementation [`iqa_tuning.py`](../companion/chapter_07/iqa_tuning.py), only `s1_a0.0` satisfies all four frozen constraints on both development scenes (`dev_a` and `dev_b`). On independent validation, `val_a` fails with `texture_mse = 0.014691 > 0.009` (`1.63×` the limit), and `val_b` fails with `edge_excursion = 0.064127 > 0.06` (`1.07×` the limit). The selection record retains both failures; the thresholds cannot be relaxed after the fact to barely pass while still claiming the original validation was independent.

Development feasibility is a conjunction across both scenes and all required regions. One validation texture error exceeds its limit by `0.005691`; the other edge excursion exceeds by `0.004127`. Transfer: if those failures guide a new design, which split must receive new untouched inputs?

![Constrained development selection, retained validation failures, and full-vs.-edge paired bootstrap sign reversal](../figures-en/ch07/ch07_six_grid_and_validation.png)

*Figure 7-2: Constrained development selection, retained validation failures, and full-vs.-edge paired bootstrap sign reversal.*

### 7.5.4 Paired scenes, repetitions, and uncertainty

The difference between two methods on the same scene can be written as in Equation (7-5):

$$
\Delta_j=m_{A,j}-m_{B,j},\qquad \overline\Delta=\frac{1}{J}\sum_{j=1}^{J}\Delta_j\tag{7-5}
$$

m is the prespecified metric, j is an independent scene or capture group, and J is the number of such units; the meaning of positive or negative depends on the direction of the metric. A negative MSE difference means that A has lower error, while a positive PSNR difference means that A has a higher score. First report the difference for each scene, then give the mean, to avoid an average concealing scenes with the opposite result.

The statistical unit must match the capture process. Neighboring pixels are correlated, and multiple frames from the same video clip may also share lighting and motion; they cannot automatically be treated as many independent scenes. Graduate students may resample according to prespecified scene groups, calculate uncertainty in the differences, and retain the grouping and seeds. With only two development groups and two validation groups, there are too few observations to support broad population inference; the basic requirement is a per-scene table and a description of the range.

Repeated execution on deterministic inputs is for reproduction and timing; it does not add evidence across scenes. Changing random seeds can test sensitivity to the noise realization, but if the scene content is unchanged, this still does not represent many different real-world tasks. Expanded designs should separately increase degradation repetitions and scene variation, and specify the statistical stratification. Do not package thousands of pixels from one image as thousands of independent successes.

**Classroom exercise E04: Applying constraints.** Use the L07 development results to select candidates, then examine the validation failures. Explain why it is not acceptable to retain only the dark-region ROI after the fact.

**Classroom exercise E05: Checking units.** Distinguish pixels, crops, scenes, capture groups, and three timing repetitions; choose the paired statistical unit and explain the rationale.

### Grouped bootstrap and split roles

As illustrative independent scene differences, take A−B = [−0.002, 0.001, −0.003, 0.000]. The mean is −0.001: A has lower mean MSE, but one scene favors B. Draw four scene indices with replacement, and apply the same index vector to both methods; [0, 0, 1, 3] gives mean −0.00075. Repeat with a fixed seed, then take the 2.5th/97.5th percentiles of resampled means. Resampling the two methods separately discards pairing. Frames or patches from one scene must travel together; they are not new independent scenes.

The companion [`evaluation.py`](../companion/chapter_07/evaluation.py) module records twelve distinct generated configurations with different edge positions, contrast, and sinusoid phase, plus their noise seeds. As visualized in Figure 7-2(c), `box3` smoothing significantly lowers full-image MSE (`mean Δ = +17.4×10⁻⁴`, 95% bootstrap CI `[+14.6, +19.9]×10⁻⁴`) while simultaneously **degrading** the edge ROI (`mean Δ = −87.4×10⁻⁴`, 95% CI `[−109.2, −66.4]×10⁻⁴`). Earlier same-content noise repeats remain historical evidence of noise sensitivity, not twelve independent scenes. Even these twelve generated groups support only this generator's sampling scope; L07's four groups are too small for a broad population claim.

Development selects parameters; validation selects checkpoints or checks a frozen design under its declared role; a final test batch is untouched until design selection is finished. If validation guides redesign, it becomes development evidence and a new untouched test is needed. Report ablations on the same groups with fixed other settings. A confidence interval crossing zero is compatible with both directions under that sampling model; it is not proof of equivalence.

## 7.6 Image quality–latency–memory trade-offs and tuning report

### 7.6.1 Prespecifying quality and resource constraints

First check feasibility, then rank within the feasible set. This edition requires, for every development scene, dark-region MSE≤0.001, texture MSE≤0.009, edge-range deviation≤0.06, and theoretical sampling reads≤41472. Among feasible candidates, select the one with the lowest mean dark-region MSE on development scenes; if there are no candidates, return an empty selection rather than automatically relaxing all constraints.

Feasibility and optimality each depend on the task. A method that saves computation but fails on texture, or has lower error but exceeds the resource budget, cannot be judged by a single average that ignores these conflicts. Quality thresholds have units and a domain of applicability, and resources also need a clearly defined measure; directly adding quantities with different units requires task-defined normalization and weights, and this chapter does not invent an unexplained overall score.

The basic theoretical read count is defined as in Equation (7-6):

$$
R = H \times W \times 3 \times 9 \times \bigl(s+\mathbf{1}_{\alpha\ne0}\bigr)\tag{7-6}
$$

Here H=32 and W=48 are the image height and width, 3 is the number of color channels, and 9 is the number of samples a 3×3 low-pass filter reads per pixel and channel. The term s is the number of smoothing passes, and $`\mathbf{1}_{\alpha\ne0}`$ is 1 when unsharp masking is on (α≠0) and 0 otherwise, because unsharp masking needs one extra low-pass pass. For example, one smoothing pass without sharpening gives R = 32×48×3×9×1 = 41472, exactly the budget above. It does not count additions, subtractions, multiplications, copies, Python objects, or caching; it is a transparent computational budget. s0-a 0 has R=0, but still incurs copying and write-out costs, so it cannot be described as taking zero time. If unsharp masking and smoothing each require one low-pass operation, R=82944, exceeding this edition's budget.

### 7.6.2 Nondominated candidates and task-based selection

If lower values are better in every dimension, A dominates B when A is no worse than B in every dimension and is better in at least one. The nondominated set retains candidates that cannot be ruled out directly using these dimensions; it is neither a unique answer for the task nor automatically compliant with the thresholds. Adding a new dimension may change the set, so specify which quality and resource measures were used.

**Worked example 7-12: Nondominance and task feasibility.** Teaching candidate A has error/time of (0.01, 2 ms), B has (0.008, 4 ms), and C has (0.012, 3 ms). A dominates C, while A and B do not dominate each other. With a time limit of 3 ms, A is feasible and B is infeasible; with an error limit of 0.009, B is feasible and A is infeasible. This is a paper-and-pencil example; the times are not L07 measurements or mobile phone measurements.

A is no worse than C in error and time, and strictly better in both; A dominates C. A and B trade error for time. With both time≤3 and error≤0.009, no candidate is feasible. Transfer: why must an empty feasible set remain empty despite a nondominated option? Table 7-3 gives a small trade-off example.

*Table 7-3: Trade-off example. Feasibility and dominance answer different questions.*

| Teaching candidate | Error | Time | Nondominated in two dimensions | Time≤3 ms |
|---|---|---|---|---|
| A | 0.010 | 2 ms | Yes | Yes |
| B | 0.008 | 4 ms | Yes | No |
| C | 0.012 | 3 ms | No, dominated by A | Yes |

In practical tuning, nondominated candidates can first be retained for task-based selection, then filtered using frozen thresholds. The six experimental groups in this version are selected only according to the four listed constraints and the shadow-region objective; they do not claim to have measured the true quality–latency frontier. Fewer theoretical reads do not guarantee faster execution; implementation, caching, and hardware parallelism may change the measurements, and require separate resource evidence.

### 7.6.3 Warm-up, Repetitions, Latency, and Memory Definitions

Timing requires a clearly defined measurement interval. In L07, the optional `--resources` flag measures only the `process` kernel, excluding generation, reading and writing, and metrics; use one warm-up and three independent calls, recording the median, minimum, and maximum with a high-resolution timer. SSIM computation itself is not included in the filter-kernel time. Record the Python and platform versions in the environment; these CPU figures do not claim to represent end-to-end latency on a phone.

Memory may be expressed as theoretical array bytes, peak Python allocation, or process RSS; these are not interchangeable. The reference program separately starts `tracemalloc` to measure peak Python allocation for a single processing operation, excluding the already-generated input and other stages; this does not represent total process residency, hardware buffers, or device peak memory. Keep timing and allocation measurements separate to avoid contaminating the main timing with tracing overhead.

Three repetitions help observe variation in the current environment, but cannot establish a stable performance distribution. Background load, temperature, the interpreter, and resource contention may affect timing. Formal comparisons require a specified environment, more repetitions, and a sampling strategy; on-device work also requires a real capture and processing pipeline. If there is no measurement method and device evidence for power consumption, mark it as pending measurement; do not use CPU time as a substitute for energy consumption.

### 7.6.4 Regression, Limitations, and Reproduction

Reports connect the task, baseline, change, evidence, and result. It is recommended to first state the conditions under which a candidate is feasible, then describe validation failures and explanations; include the shared input, configuration, stage outputs, and commands. Simply stating that “a score improved” does not reveal the reference, domain, denominator, or cost, and cannot serve as a tuning basis for subsequent systems.

Keep both previously successful and failed inputs in the regression set. When a new module improves night scenes, also check text, color, and highlights; after fixing a failure, rerun the relevant comparisons rather than carrying forward old results. Newly added real-world scenes need an independent source and protocol version. Consistency in code reproduction means rule execution can be checked, but scene coverage and user tasks still require support from additional evidence.

This chapter delivers an evaluation contract to Chapter 8, Chapter 9, video, and deployment tasks. They may add HDR highlights, motion fusion, temporal stability, and real-world resource metrics, while retaining the reference source, comparison domain, development/validation split, and failure rules. Tuning does not mean finding one set of parameters that is forever correct under all conditions; it means making an explainable choice within a clearly defined range of requirements and evidence.

**Worked example 7-13: Device example—controlled Camera2 comparison on a fixed scene.** Mount a `Google Pixel 11 Pro XL` (Android 17, API 37) on a stationary rig aimed at a fixed indoor scene and lock exposure via standard public Camera2 manual controls (`CONTROL_AE_MODE_OFF`, `SENSOR_EXPOSURE_TIME = 3,732,000 ns`, `SENSOR_SENSITIVITY = ISO 1600`, fixed `LENS_FOCUS_DISTANCE` and `COLOR_CORRECTION_GAINS`) while varying only the hardware ISP noise-reduction and edge-enhancement modes (`Experiment 7C` in `ch07_google`). Pairing each `CaptureResult` with its JPEG output reveals a sharp proxy trap: switching from `OFF` (`NR=0, Edge=0`) to `FAST` (`NR=1, Edge=1`) to `HIGH_QUALITY` (`NR=2, Edge=2`) reduces dark-ROI standard deviation from `0.02358` to `0.02030` to `0.01989`, shrinks JPEG size `2.45×` (`3.68 → 2.00 → 1.50 MB`), and drops Laplacian variance **`10.7×`** (`7.50×10⁻⁴ → 1.30×10⁻⁴ → 0.70×10⁻⁴`). Because raw `ISO 1600` sensor noise dominates second-derivative energy when `NR=0`, a naive no-reference sharpness proxy would falsely declare the noisiest `OFF` image to be `10.7×` sharper! For a fair full-reference processing-only comparison on the same sensor, take the `ISO 3200 / 1.866 ms` 12-bit linear `GBRG` RAW (`Experiment 7B`) and score it against a 10-frame mean-matched `ISO 50 / 120 ms` empirical low-noise reference (`Experiment 7A`, MAX=1). In the flat dark-desk ROI, raw `s0_a0.0` gives `MSE = 3.951×10⁻⁵` (`PSNR = 10 log₁₀(1 / 3.951×10⁻⁵) = 44.03 dB`), whereas `s1_a0.0` cuts error `6.52×` to `MSE = 6.062×10⁻⁶` (`PSNR = 52.17 dB`, `+8.14 dB`). Transfer: explain why comparing `OFF` JPEG Laplacian variance against `HIGH_QUALITY` JPEG without separating noise from true edges violates Section 7.1.2.

### 7.6.5 Real-Device Controlled IQA and Hardware ISP Tuning (`Pixel 11 Pro XL`, `Pixel`)

**In plain terms.** A still scene was captured repeatedly to build a low-noise reference, then at increasing ISO with the same brightness. PSNR falls by about 3 dB for each doubling of ISO, as shot-noise theory predicts. Shifting an image by only 3 pixels lowers PSNR by more than 2 dB even though the image itself is no worse, which is why alignment must be checked before comparing scores. On a noisy high-ISO image, smoothing helps a lot, sharpening without smoothing makes it worse, and the phone's own noise reduction greatly reduces both file size and fine-detail energy.

This section tests the chapter's evaluation contract under real photon shot noise, read noise, and production ISP processing. We captured a 21-frame controlled dataset (`ch07_google`, 12-bit `GBRG` RAW `4080×3064`, `row_stride = 8192 B` with 16 px row padding, `black = 256`, `white = 4095`, paired with full-resolution JPEGs) on an attached **`Google Pixel 11 Pro XL` (Android 17, API 37)** using 100% standard public `android.hardware.camera2.*` APIs via [`capture_ch07.py`](../companion/chapter_07/capture_ch07.py) and analyzed it with [`analyze_ch07.py`](../companion/chapter_07/analyze_ch07.py). The dataset is archived in the [Chapter 7 Google Drive folder (`ch07_google`, 338.6 MB)](https://drive.google.com/drive/folders/16D_7MqZzAa0izyOmJItdeRCNe5IGld_7), with compact summary tables and crops retained in `english/data/captures/ch07_google/`.

- **Empirical low-noise reference (`7A`, frames 0–9):** Ten stationary `ISO 50 / 120 ms` RAW frames (`0%` pixel saturation) were averaged in linear RGB after explicitly documenting and normalizing an **`8.5%` ambient light drift** across the 10-frame burst (per Section 7.2.1's disclosure rule for empirical references).
- **Equal-brightness ISO sweep (`7B`, frames 10–17, `E = 6000 ms·ISO`):** Holding exposure product constant while stepping `ISO 200 (29.99 ms) → ISO 800 (7.48 ms) → ISO 1600 (3.73 ms) → ISO 3200 (1.87 ms)` keeps mean scene brightness within `±1.1%` while linear RAW PSNR drops monotonically from **`53.83 → 47.98 → 44.84 → 41.59 dB`** (`−3.0 dB` per ISO stop, matching ideal photon shot-noise scaling) and linear SSIM falls from `0.9956 → 0.9322`.
- **Registration shift catastrophe (Section 7.4.2):** On the sharpest real high-gradient edge ROI (`y:[576, 704), x:[1020, 1148)`), aligned `ISO 200` PSNR is **`46.99 dB`**. Shifting the identical image horizontally by `1 px` drops PSNR to `46.48 dB`, and shifting by **`3 px`** collapses PSNR to **`44.62 dB` (`−2.37 dB`)** — losing nearly a full ISO stop purely from geometric misalignment with zero change in actual image quality.
- **Six-configuration `(s, α)` grid on real `ISO 3200` RAW:** Evaluating Equation (7-4) directly on real `Pixel` `ISO 3200` linear RAW shows that `s1_a0.0` improves overall PSNR by **`+8.14 dB`** (`41.59 → 49.73 dB`), raises SSIM from `0.9322 → 0.9896`, and reduces edge excursion `4.9×` (`0.0251 → 0.00511`) at `2.65M` sample reads, whereas unsmoothed sharpening (`s0_a1.0`) amplifies shot noise, degrading overall PSNR by **`−4.93 dB`** (`36.66 dB`) and doubling edge excursion (`0.05467`). Across `(dark_mse, reads)`, only **`s0_a0.0` and `s1_a0.0`** are Pareto non-dominated; all four sharpened configurations are strictly dominated on noisy high-ISO linear RAW.
- **Hardware ISP `NR × Edge` sweep (`7C`, frames 18–20, locked `ISO 1600 / 3.732 ms`):** Comparing `OFF`, `FAST`, and `HIGH_QUALITY` demonstrates how denoising simultaneously reduces dark-region noise (`0.02358 → 0.01989`), slashes JPEG entropy/file size `2.45×` (`3.68 → 1.50 MB`), and collapses no-reference Laplacian variance `10.7×` (`7.50×10⁻⁴ → 0.70×10⁻⁴`).

Table 7-4 summarizes the real-device evaluation results.

*Table 7-4: Real-device controlled IQA, six-configuration trade-off, registration shift trap, and hardware ISP ablation on Google Pixel 11 Pro XL (12-bit `GBRG` RAW and JPEG, `ch07_google`).*

| Experiment & Setting (`Pixel` Camera 0) | Exposure / ISO | Overall / Dark PSNR (dB) | Edge PSNR (dB) or Lap. Var | Linear SSIM or JPEG Size | Key Diagnostic Takeaway |
|---|---|---:|---:|---:|---|
| `7B` RAW `ISO 200` (vs. 10-fr `ISO 50` ref) | `29.99 ms` / `200` | `53.83` / `56.90` | `56.18 dB` | `SSIM 0.9956` | Low-noise baseline (`mean_scale 1.0057`) |
| `7B` RAW `ISO 800` | `7.48 ms` / `800` | `47.98` / `50.81` | `50.18 dB` | `SSIM 0.9833` | `−5.85 dB` for 4× gain (`−3.0 dB/stop` theory) |
| `7B` RAW `ISO 1600` | `3.73 ms` / `1600` | `44.84` / `47.58` | `46.87 dB` | `SSIM 0.9663` | `−3.14 dB` additional drop |
| `7B` RAW `ISO 3200` (`s0_a0.0`, `0` reads) | `1.87 ms` / `3200` | `41.59` / `44.03` | `43.56 dB` | `SSIM 0.9322` | Pareto non-dominated (zero filter reads) |
| `7B` `ISO 3200` + `s0_a1.0` (`2.65M` reads) | `1.87 ms` / `3200` | `36.66` / `39.10` | `38.63 dB` | `SSIM 0.8264` | Strictly dominated: sharpening amplifies shot noise |
| `7B` `ISO 3200` + `s1_a0.0` (`2.65M` reads) | `1.87 ms` / `3200` | **`49.73` / `52.17`** | **`51.83 dB`** | **`SSIM 0.9896`** | Pareto non-dominated (`+8.14 dB` over raw) |
| `7B` `ISO 3200` + `s1_a1.0` (`5.31M` reads) | `1.87 ms` / `3200` | `47.47` / `49.94` | `49.51 dB` | `SSIM 0.9821` | Strictly dominated by `s1_a0.0` (2× reads, lower PSNR) |
| `7B` Shift Trap: Strong edge `ISO 200` `0 → 3 px` | `29.99 ms` / `200` | — | `46.99 → 44.62 dB` | `−2.37 dB` | 3-px shift loses ~1 full ISO stop without noise |
| `7C` HW ISP `OFF` (`NR=0, Edge=0`) | `3.73 ms` / `1600` | `dark std 0.02358` | `Lap 7.50×10⁻⁴` | `3.68 MB` | Unfiltered sensor noise inflates gradient proxy `10.7×` |
| `7C` HW ISP `FAST` (`NR=1, Edge=1`) | `3.73 ms` / `1600` | `dark std 0.02030` | `Lap 1.30×10⁻⁴` | `2.00 MB` | `−45.7%` JPEG size, `−82.7%` Laplacian variance |
| `7C` HW ISP `HIGH_QUALITY` (`NR=2, Edge=2`) | `3.73 ms` / `1600` | `dark std 0.01989` | `Lap 0.70×10⁻⁴` | `1.50 MB` | `−59.2%` JPEG size, cleanest shadows |

![Real-device Pixel 11 Pro XL equal-brightness ISO scaling, six-grid linear RAW trade-off, and hardware ISP NR × Edge ablation](../figures-en/ch07/ch07_real_google_iqa_tuning.png)

*Figure 7-3: Real-device `Pixel 11 Pro XL`  equal-brightness ISO scaling, six-grid linear RAW trade-off, and hardware ISP `NR × Edge` ablation.*

## Chapter Summary and Comprehension Check

Before calling an image "better", fix what is being evaluated: the task, the region, and the phenomenon (detail, noise, color, artifacts, or temporal behavior). Full-reference metrics such as MSE, PSNR, and SSIM are meaningful only with a matched reference, data domain, geometry, crop, and an explicit MAX; a one-pixel shift or a different display can change the verdict. No-reference proxies and subjective tests answer narrower questions. A frozen evaluation contract, a parameter grid with single-factor ablations, separate development and validation sets, paired per-scene differences with uncertainty, and retained failures turn a tuning session into reproducible evidence. Finally, quality must be traded against latency and memory: check feasibility against constraints declared in advance, then choose among the nondominated candidates.

After completing this chapter, answer the following without looking at the text:

1. Does each metric correspond to the task, and are the reference, comparison domain, and geometry matched?
2. Under which scenes and resource definitions does your selection hold?
3. Were validation failures retained and reported rather than tuned away?

## Homework

Undergraduates must complete H01—H06; graduate students additionally complete H07—H08.

**H01 Concept.** Specify a task, region, and unit for detail, noise, color, artifacts, and timing, and explain how conclusions differ between full-reference and no-reference evaluation.

**H02 Calculation.** Use the reference and A and B from Worked example 7-5 to calculate MSE and PSNR with MAX=1; plot the error locations and explain what information the identical scores leave out.

**H03 Calculation.** Use the eight-bit arrays from Worked example 7-6 to calculate MSE and PSNR, then divide both by 255 and use MAX=1 to verify. Explain how MSE=0 is recorded.

**H04 Concept.** Distinguish full-reference metrics, no-reference proxies, subjective preference, and resources. Why do higher PSNR or SSIM values not automatically prove better focus, color, or results across all scenes?

**H05 Diagnosis.** For anomalous pixel errors, conflicting SSIM rankings, and timing variation, list two possible causes for each, along with checks that could distinguish among the causes.

**H06 Design.** Write a frozen contract for the six denoising/sharpening parameter groups, including the reference, domain, development/validation split, ROI, metric implementation, quality/resource constraints, and retention of failures.

**H07 Research.** Design a paired comparison across scenes and a single-factor ablation; specify the independent unit, direction of the difference, resampling, and uncertainty. Explain why deterministic repetition cannot replace new scenes.

**H08 Research.** For conflicts between metrics and viewing judgments, design an observer experiment that is anonymous and uses identical display conditions; specify the task, order, number of participants, evaluation unit, and limits on the conclusions.

## Lab L07: Six-Configuration Parameter Sweep and Reproducible Trade-Offs

**Companion code & dataset:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 7: [`iqa_tuning.py`](../companion/chapter_07/iqa_tuning.py) (frozen `CH07-L07-V1` generator, non-repeating mirror 3×3 filter, six-configuration grid, clipped-linear 11×11 SSIM, Pareto filter, and validation failure retention), [`evaluation.py`](../companion/chapter_07/evaluation.py) (12-scene paired evaluation and bootstrap confidence intervals), [`capture_ch07.py`](../companion/chapter_07/capture_ch07.py) (Android Camera2 live capture for `7A`/`7B`/`7C`), [`analyze_ch07.py`](../companion/chapter_07/analyze_ch07.py) (real RAW + ISP analysis and Figures 7-2/7-3), and [`run_lab_l07.py`](../companion/chapter_07/run_lab_l07.py) (end-to-end offline verification). Full 21-frame `Pixel 11 Pro XL`  dataset (`338.6 MB`): [Google Drive `ch07_google`](https://drive.google.com/drive/folders/16D_7MqZzAa0izyOmJItdeRCNe5IGld_7).

### L07.1 Inputs and Frozen Settings

Dataset ID `CH07-L07-V1`, reference version `CH07-L07-REF-V1`. A 32×48 three-channel image: upper-left flat shadow region 0.06, upper-right slanted edge 0.2/0.8, lower-left checkerboard texture 0.35±0.12, lower-right red/green blocks (0.6, 0.15, 0.15)/(0.15, 0.6, 0.15). Independent RGB Gaussian noise is added to the ideal target linear reference, without clipping during generation; this is a known additive degradation and does not simulate complete sensor noise or a RAW pipeline. Table 7-5 lists the frozen synthetic inputs.

*Table 7-5: Frozen Lab L07 synthetic inputs (`CH07-L07-V1`): use, random seed, noise σ, texture period, and edge displacement.*

| Input | Use | Seed | Noise σ | Texture period | Edge displacement |
|---|---|---|---|---|---|
| dev_a | Development | 11 | 0.04 | 2 | 0 |
| dev_b | Development | 12 | 0.03 | 3 | 2 |
| val_a | Validation | 21 | 0.05 | 1 | 3 |
| val_b | Validation | 22 | 0.06 | 2 | −2 |

ROIs use half-open coordinates: dark y:[4,12), x:[4,20); edge y:[4,12), x:[28,44); texture y:[20,28), x:[4,20); color y:[20,28), x:[28,44); overall y:[2,30), x:[2,46). Save the reference, observations, and six sets of results as floating-point CSV files and uniform sRGB PPMs. Do not clip before calculating MSE/PSNR; SSIM follows the independent range convention of 7.3.3. Edge `excursion` is the amount by which the output falls outside the reference minimum/maximum values for this ROI, including noise; it is not pure filter overshoot.

### L07.2 Two-Hour Procedure and Complete Program

Table 7-6 lists the steps, timing, and deliverables of the two-hour lab.

*Table 7-6: Lab L07 two-hour procedure, time allocation, and deliverables.*

| Step | Time | Deliverable |
|---|---|---|
| Contract and prediction | 15 minutes | Frozen inputs, domain, ROI, thresholds, and trend predictions |
| Development sweep | 35 minutes | Six configurations, floating-point outputs, and per-scene metrics |
| Local evaluation | 25 minutes | Same-coordinate crops, profiles, and one single-factor ablation |
| Selection and validation | 25 minutes | Development feasible set and validation failures |
| Report | 20 minutes | 2—3 pages of tuning records and reproduction commands |

Implement and audit the evaluation modules in [`english/companion/chapter_07/`](../companion/README.md): [`evaluation.py`](../companion/chapter_07/evaluation.py) provides common-mask MSE, metadata contract enforcement, and 12-scene paired bootstrap intervals; [`iqa_tuning.py`](../companion/chapter_07/iqa_tuning.py) supplies the `CH07-L07-V1` four-scene generator (`dev_a`, `dev_b`, `val_a`, `val_b`), exact non-repeating mirror `3×3` `[1,2,1]/16` filter, clipped-linear `11×11` Gaussian SSIM, and frozen constrained selection; and [`run_lab_l07.py`](../companion/chapter_07/run_lab_l07.py) verifies all synthetic identity/boundary checks, the 12-scene paired bootstrap sign reversal, and the real `Pixel` `ISO 3200` six-grid trade-off offline.

Core students submit one metric/contract component, the six-setting baseline table, and an unfamiliar comparison fault. A short demonstration gives MSE 0.01 for both arrays in example 7-5, then rejects an otherwise equal-shaped candidate whose domain metadata says encoded RGB while the reference says linear RGB. Transfer adds a wrong crop or empty mask: report failure rather than silently resizing or dropping the bad case. Advanced students bootstrap declared scene groups, run the six-configuration sweep on real `ISO 3200` linear RAW (`ch07_google`), and retain per-group differences. The first run includes all development and validation metrics; students should first read the development results to determine the rule, then inspect the validation results, without changing the selection based on validation values. For a formal blind design, the teacher may hold the validation inputs and run them only after the selection is frozen.

```sh
# 1. Run frozen Lab L07 six-configuration sweep, identity checks, paired bootstrap & offline real-RAW verification:
PYTHONPATH=english python3 -m companion.chapter_07.run_lab_l07 --data english/data/captures/ch07_google --output /tmp/ch07-l07

# 2. Run standalone 12-scene paired bootstrap (full-image vs. edge-ROI conflict):
PYTHONPATH=english python3 -m companion.chapter_07.evaluation --output /tmp/ch07-eval

# 3. Optional live Android Camera2 capture (21 frames: 7A ref burst, 7B ISO sweep, 7C HW ISP NR x Edge):
PYTHONPATH=english python3 -m companion.chapter_07.capture_ch07 --serial <DEVICE_SERIAL> --out english/data/captures/ch07_live
PYTHONPATH=english python3 -m companion.chapter_07.analyze_ch07 --data english/data/captures/ch07_live --figures english/figures-en/ch07
```

### L07.3 Outputs, Checks, and Submission

`config.json` stores data hashes, the environment, and the contract; `metrics.csv` contains four scenes × six settings × five ROIs, for a total of 120 rows. `selection.json` stores the feasible set, candidate, and validation failures. `resources.csv` is produced only when optional resource measurements are performed; image CSV files are for exact recalculation, while PPMs are for viewing under a consistent mapping. Do not recalculate the original linear-domain errors from the eight-bit copies.

Minimum checks include: SSIM=1 for an image compared with itself; identical PSNR for eight-bit and normalized data; the same inputs used for all six groups; mirror boundaries matching hand calculations; only development rows used for selection; no forced selection when the feasible set is empty; and failures retained. Deterministic repetition should produce identical images and metrics; resource-measurement timing and peak allocation are not required to match exactly.

Submit a 2—3-page Markdown report, the complete protocol and configuration, per-scene tables for all six groups, one ablation, same-coordinate comparisons, candidates and validation failures, resource definitions, and commands. Suggested grading: problem and prediction 15%, method 25%, records and reproduction 20%, evaluation and trade-offs 25%, failures and limitations 15%. Undergraduates complete the fixed implementation and explanation; graduate students may add paired scene statistics or an observer experiment, listing any added inputs and conditions separately.

## Project Starting Point and Key Terms

P01 submits a unified evaluation card in week seven: task, reference, domain, ROI, metric version, control metric, development/validation split, resources, and failures. P02, P03, and P04 reuse it, then add specialized evidence for HDR, video, and deployment. Chapter 15 and Chapter 17 continue with real resource budgets and on-device measurements; the CPU results in this chapter must not be entered as device results.

Table 7-7 lists the key terms and abbreviations introduced in this chapter.

*Table 7-7: Key terms and abbreviations in Chapter 7.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Full-reference assessment | — | Evaluation against a matched reference image in the same domain and geometry |
| No-reference (proxy) metric | — | A statistic computed without a reference; it answers a narrower question than full-reference error |
| MSE | Mean squared error | Average squared difference over a fixed domain, region, and channel set (Equation (7-1)) |
| PSNR | Peak signal-to-noise ratio | Logarithmic form of MSE with an explicitly stated MAX (Equation (7-2)) |
| SSIM | Structural similarity index | Local luminance, contrast, and structure similarity; window, constants, and aggregation must be stated |
| Registration | — | Geometric alignment so that compared pixels show the same content |
| ROI | Region of interest | Evaluation region fixed before results are seen |
| Evaluation contract | — | Frozen record of task, data IDs, reference, domain, metrics, ROI, and splits |
| Ablation | — | Changing or removing one factor to measure its contribution |
| Paired comparison | — | Per-scene difference between two methods on the same input (Equation (7-5)) |
| Development / validation set | — | Data used to choose settings versus data held back to check that choice |
| Nondominated candidate | Pareto-optimal candidate | No other candidate is at least as good in every dimension and strictly better in one |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.

[2] WANG Zhou, BOVIK Alan C, SHEIKH Hamid R, SIMONCELLI Eero P. Image quality assessment: From error visibility to structural similarity. *IEEE Transactions on Image Processing*, 2004, 13(4): 600–612. DOI 10.1109/TIP.2003.819861. Authors’ public paper: `https://www.cns.nyu.edu/pub/lcv/wang03-reprint.pdf`. This chapter’s fixed implementation uses its local form; averaging across linear RGB channels is a teaching extension.

[3] ICC. *sRGB*: `https://registry.color.org/rgb-registry/srgb`. Used only as the encoding convention for consistent display copies; pixel metrics are calculated in the specified linear domain.

See the [Companion Code Index](../companion/README.md), the [Chapter 7 Real-Device Report](../data/captures/ch07_google/CH07_REPORT.md), and the [Chapter 7 Google Drive Dataset Archive (`ch07_google`)](https://drive.google.com/drive/folders/16D_7MqZzAa0izyOmJItdeRCNe5IGld_7) for complete reproduction logs and raw captures.
