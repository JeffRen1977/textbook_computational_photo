# Chapter 09: Low-Light Imaging and Multi-Frame Denoising

Capture the same scene nine times: the stationary wall becomes noticeably smoother, but the walking person develops double contours. Multiple frames seem to bring both benefits and failures. To explain them, it is not enough to say “more frames”: do the nine observations come from the same surface? Is the noise independent? Is the black-level bias fixed? Which moment in time does the output correspond to? This chapter starts with an averaging model that can be worked out by hand, then brings registration, occlusion, rejection, and resources back into the workflow one by one.

**Learning objectives**

1. Derive the variance of averaging under the assumption of the same signal and independent zero-mean noise, and explain how fixed bias and correlated terms behave differently.
2. Compare a single frame, smoothing, direct averaging, aligned averaging, and motion fallback using the same burst and reference time.
3. Evaluate static regions, fine texture, motion, and occlusion separately, and select an approach under frame-count, capture-span, and buffer constraints.

Suggested durations for the six sections: 15/15/20/15/15/10 minutes, totaling 90 minutes. Allow 60–90 minutes of reading. Core L09 takes approximately 3 hours; correlated-noise/robust-weight work adds 1 hour. Core scope is same-exposure reconstruction, local validity and a P02 failure report. L09 uses known additive noise and synthetic RGB; real Poisson–Gaussian calibration, learned burst methods, and video networks are extensions. Prerequisites are Chapters 2, 3, and 7; Chapter 8 provides an introduction to reference times and registration.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_09/`](../companion/chapter_09/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_09)) — core modules [`burst.py`](../companion/chapter_09/burst.py); lab runner [`run_lab_l09.py`](../companion/chapter_09/run_lab_l09.py); device capture and analysis [`analyze_ch09.py`](../companion/chapter_09/analyze_ch09.py) and [`capture_ch09.py`](../companion/chapter_09/capture_ch09.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch09_kodiak/`](../data/captures/ch09_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 9 real-device report](../data/captures/ch09_kodiak/CH09_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 9 dataset folder (`ch09_kodiak`)](https://drive.google.com/drive/folders/16pUnlSnVLGM-FMUC5zHpTwI_3x3ty2Xv) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 9.1 Low-Light Noise and Exposure Strategy

### 9.1.1 Photon and Readout Limits

Low-light limitations begin at capture. Photon arrival is subject to fluctuations, and the readout chain may add noise, bias, and quantization. Chapter 2 has already distinguished the electron domain from the code-value domain; this chapter continues to require that the domain of every noise parameter be specified. An electron-domain standard deviation of 3 does not mean that the standard deviation of normalized linear RGB is also 3; after applying gain, subtracting black level, and applying a color matrix, both the values and the covariance may change. Before discussing values across domains, first specify the transformation.

The baseline uses an additive Gaussian model in target linear RGB, with the aim of testing the averaging derivation, not simulating a complete phone sensor. The noise standard deviation is fixed at 0.06, with no output clipping; the reference range [0, 1] is used as the evaluation scale. Low-intensity samples may become negative due to noise; these values are retained for estimation and error calculation, and only the viewing copy is clipped. Clipping early to 0 changes the mean and variance, causing a positive bias in observations that were originally unbiased.

### 9.1.2 Time, Gain, and Motion

Increasing exposure duration and digitally brightening the input involve different information. A longer integration, under suitable conditions, collects more photons while potentially increasing blur; digital amplification simply multiplies the already-sampled signal and noise by the same factor. Increasing the number of frames changes the number of observations and the time span. The three actions can be designed jointly, but they must be compared separately; otherwise, improvement in the shadows may come from a change in exposure rather than from the fusion method.

**Worked example 9-1: Noise under fixed gain.** For a mean of 0.1 and a standard deviation of 0.03, multiplying by a fixed positive gain 2 gives a mean of 0.2 and a standard deviation of 0.06; the signal-to-noise ratio remains 10/3. This calculation assumes there is no clipping or quantization. More visible grain does not prove that capture noise has increased; the signal and noise may simply both be more visible. If exposure time has changed, the original mean and noise model also change, so the same “multiply by 2” conclusion cannot still be applied.

### 9.1.3 Bias, Color, and Saturation

Random fluctuations and fixed bias must be distinguished. If the black-level estimate is wrong by 0.02, averaging cannot remove the error when all nine frames share it. Spatial fixed-pattern noise may also remain at the same sensor coordinates; after the camera moves and the images are aligned to scene coordinates, the fixed pattern moves relative to the scene and appears differently. Specify the coordinate system in which the bias is fixed, rather than simply writing “fixed noise.”

Low-light color processing can amplify errors in weak channels. A high gain for one channel in white balance, or mixing multiple channels through a color matrix, may both change the per-channel noise and its correlations. The baseline holds exposure, gain, and color fixed, and generates noise directly in common linear RGB. For a RAW burst, the Bayer phase, black-level subtraction, channel noise, and demosaicing order must be redefined; the independent RGB Gaussian noise here must not be treated as its measured model. Saturated locations also violate the assumption of unclipped averaging.

### 9.1.4 Separate Brightening from Capture

```mermaid
flowchart LR
  A[Photons and exposure] --> B[Sensor sampling and readout]
  B --> C[Fixed color and linear domain]
  C --> D[Single-frame or multi-frame estimation]
  D --> E[Fixed display mapping]
```

*Figure 9-1: Stages of action and evaluation entry points in low-light multi-frame processing.*

Figure 9-1 indicates the stage at which each action occurs. To evaluate denoising, first fix the input to C, then change D; to evaluate exposure strategy, change A while retaining the corresponding capture costs. Display enhancement at E can improve visibility, but does not directly prove that D recovered more detail. Comparing grain after mapping the same linear data twice investigates the effect of display.

**Classroom exercise E01:** For “extend the integration, ” “multiply by digital gain, ” “3×3 smoothing, ” and “nine-frame averaging, ” fill in the new information, model conditions, and possible failure modes. Do not simply classify all four as “brightening.” After discussion, freeze an equal-exposure burst for this chapter, and record the long-exposure experiment separately as a capture extension, keeping the two kinds of evidence distinguishable.

### 9.1.5 Paired Test of Exposure Strategies

To compare longer exposure with multi-frame methods, first specify the total capture time, target time, and motion. Four short frames and one long frame may have the same total integration, but differ in number of readouts, intervals, and blur. A combination of short frames can also select or reject motion samples, but requires alignment; motion already mixed during the integration of a long frame cannot simply be undone by shifting the image. A fair comparison should explicitly list these conditions, rather than giving only the total exposure in milliseconds.

Consider a teaching exercise with fixed readout variance: multiple readouts introduce readout noise into each frame; compute the error after averaging and normalizing by the total signal. A single long exposure is read out only once, but carries the motion risk of a longer integration. If the ratio of the photon term to the readout term changes, the conclusion changes too. This shows that capture strategy cannot be determined solely by the independent Gaussian averaging formula. In L09, fix exposure across frames so that the method comparison does not include this additional change.

For a real experiment, first lock focus, color, and exposure, or record their changes, to avoid inter-frame 3A making the observations no longer represent the same signal. A fixed mode does not mean that the entire capture remains unchanged; result metadata and the original inputs still need to be checked. If digital gain changes, convert both signal and noise back to a common domain; if black level changes with temperature, that also needs to be checked separately. Explaining the gains using these paired conditions can prevent capture changes from being wrongly attributed to multi-frame estimation.

A fixed flat dark patch can also distinguish capture from estimation: applying digital gain to the same input scales the mean and standard deviation together; captures at different integration times require signal and noise to be measured again; averaging repeated captures at the same exposure compares the estimated distributions on the original scale. The three datasets cannot share a standard-deviation table that has not been converted. If only an 8-bit display is viewed, clipping low values may hide negative noise, making the observed variance smaller and the mean brighter. Saving the original linear samples before viewing them is necessary to explain such differences. In reports, “brighter, ” “smoother, ” and “lower error” should each be supported by corresponding evidence, rather than using one descriptive term to stand in for three tasks.

## 9.2 Single-Frame Denoising and Detail Preservation

### 9.2.1 Fixed Single-Frame Baseline

The single-frame baseline must be the same reference frame from the same burst. Do not give the multi-frame method a group containing motion while choosing a different, clearest image for the single-frame method, or do the reverse by deliberately assigning the worst frame to the single-frame method. In L09, use frame 0 as the reference; both the original single frame and the single-frame smoothed image use it. The 1/4/9-frame subsets also all include it. Only then is the comparison paired, with the same input and target time.

The baseline smoothing uses a 3×3 equal-weight box kernel, replicates endpoints at the boundaries, and computes each of the three linear RGB channels separately. The kernel, radius, boundary handling, and display are fixed; do not select the best one from several filters on the fly. This baseline is easy to explain and exposes the loss of fine texture, but does not represent the performance of modern single-frame denoising. See [R09-1] for a published burst pipeline; this book does not equate this small experiment with its full implementation.

### 9.2.2 Smoothing and Texture

Spatial averaging assumes that neighbors provide useful information for the current location. A flat patch satisfies a strong local same-signal approximation, but a checkerboard texture does not. The variance of a blurred image may be lower because both noise and real variation have been suppressed. Therefore, “a decrease in local standard deviation” alone cannot serve as evidence of detail preservation. Dark regions and known textures must be examined separately against the same ideal reference.

**Worked example 9-2: Texture is averaged.** For the one-dimensional ideal texture [0.2, 0.8, 0.2], the output at the center, averaged over the three samples, is 0.4, differing from the original center value 0.8 by −0.4, which produces a squared error of 0.16 even in the absence of any noise. In contrast, the equal-weight output for the ideal flat region [0.4, 0.4, 0.4] remains 0.4. The filter behaves differently on these two types of structure; the theoretical noise benefit in a flat patch cannot automatically be generalized to all content.

**Reasoning and transfer.** The center estimate (0.2+0.8+0.2)/3 = 0.4 has error −0.4 and squared bias 0.16. Noise-free error locates the structural loss before random effects are added. Transfer: compare a fixed quadratic prior with the same flat and edge values.

### Regularized single-frame estimation

A prior adds a controlled bias when one noisy observation is insufficient. As a hand model, minimize (z−x)² + λ(z−m)² for a fixed local prior m. Differentiating gives z=(x+λm)/(1+λ). With λ=1, observed x=0.8 and prior m=0.4, output is 0.6. For a true edge value 0.8, this introduces bias −0.2; for a true flat value 0.4 it can reduce noise but depends on the prior's validity. The quadratic prior is illustrative, while L09's actual single-frame baseline is the specified box filter.

Do not claim that a prior restores unavailable detail without a reference. Compare noise-free structural bias and repeated noisy variance separately. A regularizer's scale and support must be fixed; tuning them on the evaluation texture changes the split role.

### 9.2.3 Edges and Color Consistency

Near an edge, the window mixes the two sides, so the output color may belong to neither the left side nor the right side. This is not pure random noise. Edge protection can use range weights, guided structures, or learned priors, but each approach adds conditions and parameters; if guidance comes from a noisy image, it may also preserve noise as if it were an edge. Begin with a fixed box kernel to establish a clear failure, then design a single change.

**Worked example 9-3: A box kernel crosses a color boundary.** The three pixels are red, red, and blue in sequence; equal weighting at the center gives (2/3, 0, 1/3). A decrease in single-channel variance can occur at the same time as a purple color appears at the boundary. Rejecting samples independently in each channel using different weights may also create inconsistency in channel contributions. The multi-frame motion rule in this chapter uses a single shared RGB acceptance criterion, so each output color vector comes from the same sample set, at the cost of potentially being more conservative.

### 9.2.4 Consistent Display and Stage Records

First view the original, smoothed, and averaged images with the same display, then read the regional metrics. Save linear outputs; only the display copies are encoded and clipped, and metrics are not recomputed from 8-bit images. Otherwise, low-value clipping and encoding can mask bias, and the apparent “noise reduction” of two algorithms may simply reflect different viewing methods. The MAX, ROI, display, and version contracts from Chapter 7 still need to be recorded.

Stage records include the original reference frame, aligned frames, the number of retained frames at each position, and the final output. When texture becomes flatter, first examine how much damage single-frame smoothing has caused, then check whether the aligned average has mixed opposite-phase texture because of a one-pixel displacement error. If only the final image is saved, these two causes are difficult to distinguish. Fixed profiles and identical crops make the observations reproducible and also help identify distinguishable causes when metrics conflict.

### 9.2.5 Filter Bias and Noise Variance

With a fixed linear filter, the output can be decomposed into the filtered value of the ideal signal and the filtered noise. The difference between the former and the original target forms the structural bias, while the latter forms the random term. In flat regions, the ideal signal often remains unchanged, whereas in textured regions it changes. MSE is determined by both: filtering reduces noise variance, but does not guarantee that structural bias has not increased. This decomposition provides a more explicit way to test than simply saying that “blur loses detail.”

Study a noise-free texture first passed through a box kernel to obtain structural error; then add independent noise repeatedly to estimate the output variance. Using the same kernel and boundary conditions in both steps makes it possible to see how much each of the two terms contributes to the total error. If only a noisy image is available to begin with, the true texture and noise cannot be uniquely separated from the output spatial variance alone. The value of a synthetic reference is that it allows these two components to be separated, not that it claims real data automatically admit the same decomposition.

Spatial kernels and temporal averaging also have different supports: the former mixes neighboring positions, while the latter ideally mixes different repetitions at the same position. Ideally aligned static fine texture can be preserved by temporal averaging, whereas spatial smoothing of the same strength may erase it. If alignment is off, temporal averaging becomes mixing across positions and loses this advantage. Examining the three records—the texture patch, displacement error, and effective sample count—allows a direct check of when the temporal method degenerates into structural smoothing.

## 9.3 Simplified Statistical Model for Multi-Frame Estimation

### 9.3.1 Same-Signal, Zero-Mean Model

For the same aligned position, suppose each frame is an observation of the common signal plus noise:

$$
x_k=s+n_k,\qquad E[n_k]=0,\qquad \overline x=\frac{1}{N}\sum_{k=1}^{N}x_k.\tag{9-1}
$$

A common signal means that the scene, exposure scale, color, and correspondence are all consistent. Zero mean means that the random error averages to zero over repeated experiments, not that the errors at all pixels in a single image must sum to zero. If a person moves away, some observations belong to the background rather than s; if exposure changes are not normalized, the numerical scales also differ. These are failures of the model conditions, not details that can be remedied by increasing N.

Taking the expectation of Equation (9-1) gives E[average]=s, showing that the estimator is unbiased when the conditions hold. Here, the expectation is over repeated independent acquisitions or noise generations, not a spatial average over arbitrary scene positions. An image containing different textures has real signal differences between pixels, so its spatial variance cannot be treated as the repeat variance of an estimate at the same position.

### 9.3.2 Benefit of Independent Averaging

If the noise in each frame is independent and has the same variance σ², the cross-covariances are zero:

$$
\mathrm{Var}(\overline x)=\frac{\sigma^2}{N},\qquad \sigma_{\overline x}=\frac{\sigma}{\sqrt N}.\tag{9-2}
$$

The variance of the sum is Nσ², then divided by N². Independence is a stricter condition than “each image looks different”; shared bias, reference processing, or generated noise can all make the cross-terms nonzero. Equal variance is also not a condition met by every real exposure. If the variances differ but the frames are still independent, the variance of the equally weighted mean is the sum of the variances divided by N²; it does not automatically equal some σ²/N.

**Worked example 9-4: 1/4/9 frames.** When σ=0.06, the variances are 0.0036/0.0009/0.0004, and the standard deviations are 0.06/0.03/0.02. Reducing the standard deviation by a factor of three requires nine independent samples of the same signal, not just any nine photographs. The curves in Figure 9-2 are shown in [Frame Count and Variance](../figures-en/ch09/variance-frames.svg), with fixed bias and correlation terms represented by separate lines.

**Reasoning and transfer.** Variance of a sum of N independent errors is N×0.0036; division by N² gives 0.0036/N. Square roots yield the stated standard deviations. Transfer: when only three of nine frames are retained, which N belongs in the ideal fixed-weight formula?

![Frame Count and Variance](../figures-en/ch09/variance-frames.svg)

*Figure 9-2: Frame Count and Variance. Fixed bias and correlation terms are represented by separate lines.*

### 9.3.3 Fixed Bias and Correlation Terms

If x_k=s+b+n_k, the fixed b remains after averaging. For zero-mean noise, the mean squared error consists of squared bias and estimator variance:

$$
\mathrm{MSE}(\overline x)=b^2+\mathrm{Var}(\overline x).\tag{9-3}
$$

**Worked example 9-5: Bias floor.** When b=0.02, the independent noise σ=0.06, and N=9, MSE=0.0004+0.0004=0.0008. Increasing the frame count further can only reduce the random term; if b remains unchanged, the limit is still 0.0004. The fact that noise in one particular sample happens to cancel the bias does not change the repeated expectation. This explains the phenomenon of a stable color cast in dark regions even as grain decreases more accurately than the vague claim that “denoising is insufficient.”

**Reasoning and transfer.** The squared fixed offset is 0.02²=0.0004, added to 0.0036/9=0.0004. The limit as N increases is the offset term, not zero. Transfer: distinguish bias fixed in sensor coordinates from bias aligned to scene coordinates.

For equal variance and a pairwise correlation coefficient of ρ_n between any two frames:

$$
\mathrm{Var}(\overline x)=\frac{\sigma^2}{N}\left[1+(N-1)\rho_n\right].\tag{9-4}
$$

An equicorrelation covariance matrix requires −1/(N−1)≤ρ_n≤1 (N>1). This chapter uses ρ_n to avoid confusion with the notation for color reflectance.

**Worked example 9-6: Positive correlation.** When N=9 and ρ_n=0.25, the variance is 0.0012 and the standard deviation is approximately 0.034641; this is higher than 0.02 for nine independent frames. Without measuring correlation, one should not first attribute every deviation in real photographs to an error in the formula.

**Reasoning and transfer.** Nine diagonal covariance terms contribute 9σ² and 72 cross terms contribute 72×0.25σ²; dividing by 81 gives σ²/3=0.0012. Transfer: check the covariance matrix is valid before using a negative correlation.

### 9.3.4 Checking Assumptions and Sample Units

Use independent burst repetitions to test Equations (9-2) and (9-4). In this experiment, the signal at one position is fixed; the shared and independent terms are regenerated each time, and the estimator distribution is then calculated. Each burst is the unit of repetition. The 1/4/9 frames are nested subsets of the same group and are therefore correlated; comparisons should be paired by group. Treating them as three unrelated samples would exaggerate the sample size.

L09 uses 600 independently generated groups and outputs the theoretical variance, sample variance, observed bias, and MSE. Rerunning with the same seed is reproduction, not new independent evidence. For real data, grouping by scene, exposure, and temperature must also be considered; treating the million-plus pixels of a single image as independent repetitions usually cannot support claims about camera performance across scenes. **Classroom exercise E02/E03:** Calculate the benefit for nine frames by hand, then add b or ρ_n and state explicitly which assumptions have changed.

### 9.3.5 Re-Deriving with the Covariance Matrix

Without first assuming independence, the variance of the mean is the sum of all N² covariance terms divided by N². The diagonal terms are the variances of the individual frames, and the off-diagonal terms are the inter-frame covariances. The independent model retains only N diagonal terms; the equicorrelation model additionally includes N(N−1) identical cross-terms. This formulation lets students see why shared errors do not disappear simply as the frame count increases, and avoids treating correlation as an empirical coefficient with no source.

One generative model for positive correlation is n_k=√ρ_n u+√(1−ρ_n)e_k, where u and each e_k are independent and all have variance σ². The shared term u retains its coefficient after averaging, while the variance of the independent term decreases with N. This generates only this type of correlation for 0≤ρ_n≤1; it does not cover the negative correlations allowed by a mathematically valid equicorrelation matrix. L09 uses ρ_n=0.25, so the generation conditions are explicit and no negative number is passed to a square root in the program.

Sample variance and theoretical variance may differ because of finite repetition. The sample variance from 600 bursts need not exactly equal the theoretical value; evaluation requires a repetition count, a random mechanism, and a tolerance. If a statistical test is needed, first establish a confidence interval or simulation tolerance, then examine the results; do not decide on a tolerance after seeing the size of the discrepancy. Validation on independent, same-signal simulations also cannot replace a test of noise independence in real data, which requires acquisition records and evidence in sensor coordinates.

Equal variance is not necessary for an unbiased mean, but it affects the choice of estimator for precision. If the four frame variances are v₁…v₄ and the frames are mutually independent, the variance of the equally weighted mean is their sum divided by 16. Fixed precision weights can reduce variance, but must be used under conditions of the same target, same scale, and no bias. If the weights are estimated from the noisy observations in this instance, selection bias and correlation terms must be checked again. In research experiments, first validate fixed weights using independent samples with given, different variances, then add motion weights that depend on the observations. Keep these steps separate: the result after the latter type of selection must not still be called a fixed optimal linear estimate.

## 9.4 Global/Local Alignment

### 9.4.1 Reference Time and Translation

Multi-frame output first selects the time of frame 0; the target is the scene at that time. After the camera translates, a static background moves in the image; alignment should warp the other frames back to the grid of frame 0. The position of a moving person cannot be replaced by the average position across all frames, unless the task is explicitly changed to temporal averaging. Temporal averaging may have its own purpose, but it is not the same instantaneous restoration task.

**Worked example 9-7: Structural Error from Misalignment.** Two noise-free steps are [0, 0, 1, 1] and [0, 0, 0, 1]; their direct average is [0, 0, 0.5, 1]. Relative to the first reference, the MSE is 0.0625. The error remains nonzero even with zero noise, showing that the problem arises from correspondence. After independent noise is added, increasing the frame count can reduce the random term while retaining or increasing structural bias; the overall change depends on both.

**Reasoning and transfer.** The average differs from the target only at the third point by −0.5, giving 0.25/4=0.0625. No noise reduction can erase this deterministic correspondence error. Transfer: freeze oracle geometry, then compare estimated alignment without changing noise.

### 9.4.2 Checking Known Displacements

Check the sign and interpolation using known displacements first; they cannot be used directly as practical alignment inputs. Define a rightward shift of the frame contents as +d, and call forward warp(−d) to restore them to the reference. Treat integer and non-integer displacements separately: checking integer displacements does not involve mixing multiple neighboring samples, whereas non-integer bilinear interpolation changes the noise distribution. When reporting the two routes, label them separately as “known-geometry upper bound” and “image estimate.”

The basic estimator uses a common interior region, a ±3-pixel search, and a fixed trimmed-intensity residual, with the same code as in Chapter 8. The inter-frame content displacement for L09 is within the search range, but noise may cause the estimate to deviate. Stage files retain each frame's estimate and success flag; the instructor reference file provides the true displacements for checking only. Students can determine whether the rise in mean error occurs before or after alignment.

### 9.4.3 Estimation, Interpolation, and Masks

Low-light matching faces noise, flat regions, and texture ambiguity. A low residual may simply indicate a lack of structure, while a high residual may be caused by independent noise rather than motion. The estimator records the sample count, residual, and second-best difference, and uses an explicit failure branch; it cannot assume that every frame has a reliable displacement. L09 does not allow an auxiliary frame to enter aligned fusion when it fails; the reference frame is still retained, and the output is recorded along with the local number of valid frames.

**Worked example 9-8: Interpolation Noise.** Two independent neighboring sample noises both have variance σ²; half-pixel interpolation takes their equally weighted average, with variance σ²/2. Neighboring interpolated outputs share original samples and may be correlated with each other. This lower variance includes the effect of spatial averaging; it does not mean that new acquisition information has been added. Applying the independent-sample formula directly to the number of pixels after interpolation would count the same information more than once and may also ignore edge blurring.

### 9.4.4 Disparity and Local Mismatch

A single global translation cannot simultaneously explain the parallax between near and far layers, character motion, and occlusion. After aligning the background, the character’s edges may still appear at multiple positions. Figure 9-3 uses [a direct-averaging edge schematic](../figures-en/ch09/motion-edge.svg) to show that averaging multiple step edges produces a ramp; the ideal aligned curve is only for explaining the model and does not replace evidence of motion in actual photographs.

![A direct-averaging edge schematic](../figures-en/ch09/motion-edge.svg)

*Figure 9-3: A direct-averaging edge schematic. Averaging multiple step edges produces a ramp; the ideal aligned curve is only for explaining the model and does not replace evidence of motion in actual photographs.*

Occlusion is especially important: the character is visible at the reference time, while the background is visible in an auxiliary frame; these are not the same s. Even if the motion of both objects is known, observations of mutually occluding objects cannot be simply averaged as if they came from the same surface. Dense optical flow, depth, and visibility models can increase descriptive capacity, but the basic course does not require implementing them from scratch. First identify the residuals and fallback behavior, then explain which issues additional models address and which they leave unresolved.

### 9.4.5 Where Does the Error Enter?

Alignment error can be divided into matching-parameter bias, resampling error, and local model mismatch. The integer-translation upper bound can first be used to check indexing and sign conventions; the non-integer upper bound can measure interpolation damage; the difference between image estimation and the known upper bound then reflects matching conditions; independent characters expose the limitations of the global model. If all four factors are introduced at once, it is difficult to locate the cause of a high final MSE. The files for the basic stage are specifically prepared for separating these factors one by one.

A shared reference also affects estimation: when multiple frames are all compared with the same noisy reference, displacement errors or selection errors may share the reference noise. Even if the noise in the original frames is independent, the processed outputs need not be independent. The assumption that the noise or transform error in each estimate is independent requires separate testing. For flat patches, repeat estimation using multiple independent references and observe the displacement distribution; for textured patches, fix the generated displacement and compare the upper-bound and estimated approaches.

Effective coverage and fallback should be distinguished. When an auxiliary frame maps out of bounds, the reference can still be output, so the result image looks complete, but the actual number of effective frames is reduced. If the evaluation table says coverage=1, this means the complete output is supported by the reference; it does not mean that N frames were used at every location. The report must clearly explain these two kinds of coverage and include an effective-count map to explain why edge regions do not achieve the theoretical nine-frame benefit. For real bursts later on, original bad-pixel, cropping, and RAW phase information must also be propagated.

## 9.5 Motion Regions, Robust Weights, and Video Flicker

### 9.5.1 Motion Residuals and Effective Frames

After aligning the samples, compare them with the reference RGB. Disagreement may be caused by motion, noise, or model mismatch. In the basic setup, a sample is retained only if the absolute difference in every channel is no greater than 0.12; all three channels use the same sample set. The threshold is fixed in the configuration; it is not automatic segmentation or motion ground truth, and may even reject some static, high-noise samples. Observing the number of effective frames can reveal this cost.

The reference itself is noisy. Using it as the comparison center means that multiple rejections share the same random reference, so the acceptance events are no longer independent; the estimate may also shift toward the reference noise. Therefore, the output after motion screening does not necessarily satisfy Equation (9-2). Theoretical comparisons should retain the unscreened static average and evaluate the screening behavior separately, rather than using the single label “average” to obscure the change in statistical conditions.

### 9.5.2 Fixed Rejection and Robust Weights

Binary rejection is a simple form of robust weighting. Continuous weights can gradually reduce the contribution of large residuals, but their scale and function must also be fixed in advance. If the threshold is too small, the result approaches a single frame; if it is too large, motion blending still occurs. Weights come from observation statistics, not from scoring labels. Feeding the generator’s character mask directly into the method would turn it into an upper bound with known labels, which must be listed separately.

**Worked example 9-9: The number retained determines the local benefit.** With nine nominal frames, nine frames are retained at one static location, while only the reference frame is retained at another, moving location; the latter cannot still be called “nine-frame independent denoising.” If the retention rule depends on noise, even the former case needs to be rechecked for bias. Recording only N=9 without saving local counts conceals the evidence the algorithm actually uses.

**Reasoning and transfer.** Nominal nine-frame input can yield count one locally. With fixed independent equal weights the variance then remains σ²; residual-based selection additionally changes its distribution. Transfer: report accepted count and fixed-weight Neff separately.

For fixed nonnegative weights w, effective independent sample count is Neff=(Σw)²/Σw². Weights [1, 1, 0.5] give Neff=2.5²/2.25=25/9≈2.78; the integer accepted count is three, but equal-variance noise reduction is σ²/Neff. This formula assumes weights fixed independently of the noise. Reference-residual rejection makes weights observation-dependent and correlated; record the effective count as a descriptor and verify bias/variance through repetitions rather than treating it as a guaranteed variance formula.

### 9.5.3 Reference Fallback and Its Cost

```mermaid
flowchart LR
  A[Same-exposure input] --> B[Reference-coordinate estimation and coverage]
  B --> C[Candidate-sample residuals]
  C --> D[Fixed rejection or weighting]
  D --> E[Effective count and fusion]
  D --> F[Reference fallback when insufficient]
  E --> G[Evaluate static and motion regions separately]
  F --> G
```

*Figure 9-4: Reference fallback process. When there are too few samples, output the reference frame and record the effective count 1; a reduction in static noise does not mean that motion regions also benefit.*

Figure 9-4 makes clear that fallback is still a result. In L09, the reference frame is always available; if no other frames are retained after rejection, output the reference value and record the effective count 1. Static noise may decrease, while noise in motion regions remains close to that of a single frame. This is a task trade-off; deleting points from the motion table cannot be used to pretend that all regions received the benefit of nine frames.

**Classroom exercise E04:** Given nine RGB samples at a motion edge and a fixed threshold, fill in the number retained, output, reference time, and possible bias. Discuss why lowering the threshold both reduces ghosting and lowers static-sample utilization. The research group should change only the threshold on the same burst, keeping alignment, kernel, and display fixed, so that attribution remains possible.

### 9.5.4 Temporal Consistency in Sliding Sequences

Video extensions should record both real motion and estimation fluctuations. Back-and-forth changes in the brightness of a static subject may be flicker; changes at the boundary of a walking person may be correct motion. For temporal metrics, first fix a static ROI or specify motion compensation, then measure the residual. Treating the full-frame difference between adjacent frames directly as flicker would penalize real content changes.

**Worked example 9-10: Overlapping frames in sliding windows.** Two consecutive four-frame averages share three frames. For independent, equal-variance samples, the covariance between the two outputs is 3σ²/16, so they are not independent repetitions. A smaller observed difference between outputs may result from shared inputs or from additional temporal smoothing. The costs include waiting for future frames, latency, and motion trailing. The core L09 lab implements only burst fusion; video temporal processing is listed as a research topic, and replaying the same clip is not called real-video validation.

### 9.5.5 Weighting Changes the Estimation Distribution

Rejection centered on the reference favors samples close to the reference. If the reference happens to be too bright, many darker auxiliary frames are excluded, and the output may retain the bright bias. Reducing large residuals through screening does not mean that motion has been removed without bias. The research group can first run the same threshold under completely static, known-noise conditions, then use independent bursts to measure mean bias, variance, and the number retained. Motion can then be added, separating noise-based selection from structural rejection.

Continuous robust weights have a similar issue, though their changes are smoother. Because weights depend on observations, they cannot be treated as a set of fixed precision weights determined in advance and directly plugged into the standard mean-variance formula. If estimated variance, a residual center, or shared state is used, specify the information used to compute it. Ideal label-based rejection can serve as an upper bound with extra information, helping determine whether the remaining error comes from detection or insufficient sampling, but it cannot be combined under the same name with an automatic method.

Temporal smoothing in video adds another layer of shared information. Fluctuations over time in static regions may decrease, while moving edges may lag, and outputs become more correlated with one another. If a sliding window looks ahead, waiting time and buffering increase; if a causal state is used, response lag may still occur. First fix the target for the current time, then separately measure fluctuations in static ROIs and current error in moving ROIs. This method is consistent with Chapter 11/12, but scores over time for different tasks must not be interchanged.

## 9.6 Frame Count, Quality, and Resource Budgets

### 9.6.1 Frame-Count Sweeps and Development Choices

The frame-count sweep uses nested inputs consisting of frame 0, the first four frames, and the first nine frames. The capture strategy, reference time, and color remain unchanged; the time span for different N values must still be recorded, since it is a real cost of using multiple frames. If the middle frame in the nine-frame group is changed to the sharpest frame, the comparison also changes the selection strategy, so the result cannot be attributed to frame count alone.

The development set is used to set thresholds and budgets; the validation set uses new textures, seeds, and motion conditions. Candidates can be jointly screened based on static error, motion limits, and input buffering; an empty feasible set is an acceptable conclusion. If the validation set is examined first and the motion threshold is then set to just pass, it is no longer independent validation. Figure 9-5, [Theoretical frame count and input buffering](../figures-en/ch09/frame-budget.svg), shows only the specified representation model; actual quality is given by the run table, with no ranking presupposed.

![Theoretical frame count and input buffering](../figures-en/ch09/frame-budget.svg)

*Figure 9-5: Theoretical frame count and input buffering. It shows only the specified representation model; actual quality is given by the run table, with no ranking presupposed.*

### 9.6.2 Evaluation by Region and Scene

Fix the overall, shadow, texture, motion-band, and highlight regions. Compute MSE in the target linear RGB before output clipping; if PSNR is reported, MAX=1 is the comparison scale for this protocol, not a claim that every noisy sample necessarily falls within [0, 1]. Single-frame smoothing may reduce shadow error while increasing texture error; aligned averaging may improve static regions while damaging motion regions. Both types of change should be retained.

**Worked example 9-11: Average ranking and task.** Suppose the overall errors are A=0.002 and B=0.001, but the motion-region errors are A=0.003 and B=0.02, and the task’s motion limit is 0.005. A can meet the motion constraint, while B cannot. This table is for a teaching exercise on paper, not a device measurement. Selecting a candidate by region and task is more reliable than transferring an overall ranking to any night scene.

### 9.6.3 Buffering, Capture Span, and Processing

**Worked example 9-12: 640×480 RGB float32.** One frame is 640×480×3×4=3,686,400 bytes, or 3.515625 MiB; four frames are 14,745,600 bytes, or 14.0625 MiB; nine frames are 33,177,600 bytes, or 31.640625 MiB. A MiB is 2²⁰ bytes. In addition to input storage, space is needed for transforms, masks, accumulators, outputs, and temporary images; actual Python object memory is counted separately.

**Reasoning and transfer.** Multiply the frame payload by N: 3.515625 MiB gives 14.0625 for four and 31.640625 for nine. A 16 MiB input-only limit permits one/four. Transfer: if streaming is implemented, recompute reference, accumulator, alignment and output peaks rather than deleting the capture-span cost.

Streaming averaging can reduce the number of inputs held simultaneously, but alignment may require the reference or neighboring frames, and motion rules require state, so resources do not automatically shrink to a single frame. If the frame interval is 10 ms, the span between the first and ninth frame centers is 80 ms; this does not include the entire time from the first frame’s exposure start to display of the output. In L09, record the capture span and processing time separately; Chapter 15 later covers the complete pipeline, queues, and peak memory.

**Classroom exercise E05:** Under an input budget of 640×480 RGB float32 and 16 MiB, compare 1/4/9 frames, and list the feasible frame counts, motion constraints, and capture spans. Then discuss why streaming accumulation requires rechecking the actual temporary buffers, rather than simply subtracting the input bytes for nine frames.

### 9.6.4 Validation and Transfer Limitations

The noise model, scene structure, and motion model determine the scope of this experiment’s conclusions. Independent Gaussian inputs generated with the standard library’s random-number generator are suitable for validating the variance derivation, but cannot prove the real-world night-scene performance of a particular phone. Real data’s black level, spectrum, fixed pattern, rolling readout, and ISP all require additional recording; learning algorithms also involve training, licensing, and distribution. An algorithm’s name and successful development are not evidence of deployment.

The P02 night-scene track receives a “burst assumptions and resource card” specifying the same signal, exposure, time, noise, alignment, effective count, and budget. It shares geometric aspects with the complementary-exposure card in Chapter 8 on HDR, but cannot share the equal-exposure variance assumption. P04 may investigate correlation terms, weight bias, or interpolation covariance; validate each new assumption first using a small, verifiable array or a repeated-generation experiment, before extending it to real scenes.

### 9.6.5 Constraint-Based Selection and Independent Validation

Frame count is not the only decision variable. An actionable selection rule could require shadow-region MSE to be below a given value, degradation in motion regions relative to a single frame to be no greater than a specified amount, and input representation size to be below a limit, then minimize static-scene error among the feasible options. Thresholds should come from the task and development checks, and handling of an empty feasible set should be specified. If nine frames improve only static areas but exceed motion or buffer limits, fewer frames may still be the more suitable option.

Quantify uncertainty by independent bursts or paired scenes. N=1/4/9 within the same burst share inputs, making them suitable for calculating within-group differences; different regions are not multiple independent scenes either. If using bootstrap, first define the resampling unit and group structure; do not treat millions of pixels directly as millions of independent camera experiments. A small number of scenes is suitable for classroom diagnosis, but its confidence intervals cannot prove generalization across devices or all low-light conditions.

A reproducibility report should save input hashes, generation parameters, reference time, method configuration, point counts and effective counts for each region, stage outputs, and quality CSVs. Save timing separately, and specify warm-up and repetition segments. If the runtime environment changes, deterministic inputs and mathematical results should remain verifiable, while timing rankings may change. Finally, provide a clear failure case—for example, motion rejection reducing static-scene utilization or nine frames exceeding the budget—so readers understand the scope of the current selection rather than seeing only the best image.

The report can also include a budget counterexample: with an input limit of 16 MiB, a 640×480 RGB float32 single frame and a four-frame model are feasible, while a nine-frame model exceeds the limit. However, if the system uses streaming accumulation, nine frames do not necessarily need to be held in memory simultaneously; the actual peak for the reference, alignment, output, and state must be listed again. Do not calculate one candidate assuming the entire group is held in memory and another using streaming without explaining the implementation. Capture span still increases with frame count; lower memory use does not eliminate time and motion risks. The final selection report should clearly state both the representation model and the actual execution strategy.

The report should also make a failure prediction: if motion regions retain only the reference, output noise should be close to that of a single frame, not the theoretical nine-frame result; if many static-region samples are rejected, first check reference noise and thresholds. Comparing the prediction against the actual retained counts and regional MSE is more reliable than, after the fact, selecting only crops that fit the conclusion. If a limited set of scenes does not meet expectations, retain the discrepancies and examine the assumptions; do not eliminate failure by renaming the method or deleting regions.

**Worked example 9-13: Device example—real multi-frame low-light SNR and bias floor (`Pixel 11 Pro XL`, `kodiak`).** In a locked Camera2 session on an attached `Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37), fix `CONTROL_AE_MODE_OFF`, `SENSOR_EXPOSURE_TIME = 5,760,000 ns`, `SENSOR_SENSITIVITY = ISO 3200`, `LENS_FOCUS_DISTANCE = 0.2555`, `COLOR_CORRECTION_GAINS = [2.035, 1, 1, 1.536]`, and `NR = Edge = 0`. Then capture 16 consecutive equal-exposure 12-bit `GBRG` RAW frames (`ch09_kodiak`, `0.00%` saturation). In the flat dark-navy shadow ROI (`mean = 0.0112`), single-frame temporal noise variance is `σ² = 2.988×10⁻⁵` (`σ = 0.00547`, single-frame `SNR = 2.05`). Measuring disjoint burst averages gives `1.498×10⁻⁵` (`N = 2`, `1.99×` reduction), `7.508×10⁻⁶` (`N = 4`, `3.98×`), and `3.738×10⁻⁶` (`N = 8`, `7.99×`, `σ = 0.00193`, `SNR = 5.80` — `2.83×` gain, matching Equation 9-2 within `0.5%`). However, comparing against a 4-frame `ISO 50 / 368.97 ms` empirical reference exposes an irreducible fixed floor **`b² = 1.924×10⁻⁶` (`b = 0.00139`, Equation 9-3)** — including a `+0.00118` high-ISO dark-current offset in the red channel — which averaging cannot remove. Moreover, `8.27%` of black-level-subtracted red-channel shadow samples are negative (`< 0.0`); clipping early to `≥ 0` shifts the mean up by `+2.61%` (Section 9.1.1). Classroom question: If ISO doubles in three of nine frames while exposure stays fixed, why does the simple `σ²/N` formula no longer hold?

### 9.6.6 Real-Device Low-Light Burst Scaling, Equal-Integration Trade-Off, and Fallback (`Pixel 11 Pro XL`, `kodiak`)

**In plain terms.** A dim scene was captured in bursts of up to 16 frames. Averaging N frames reduces noise variance almost exactly by a factor of N, but the gain shrinks as a fixed bias floor is reached: going from 9 to 16 frames adds only about 1.5 dB while nearly doubling capture time and memory. In deep shadows, one long exposure beats four short ones of the same total time, because each short frame adds its own read noise. Clipping negative RAW values before averaging adds bias, and per-pixel rejection removes the ghost of a moving object while keeping the full benefit in static areas.

This section tests the averaging law, bias floor, unclipped estimation rule, read-noise trade-off, and buffer budgets on real hardware in dim light. We captured a 23-frame locked dataset (`ch09_kodiak`, 12-bit `GBRG` RAW `4080×3064`, `row_stride = 8192 B`, `black = 256`, `white = 4095`, `0.00%` saturation) of a dimly lit woven-fabric + blue-boundary scene (`Auto-AE` probe `58.0 ms / ISO 318`) on **`Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37)** via [`capture_ch09.py`](../companion/chapter_09/capture_ch09.py) and analyzed it with [`analyze_ch09.py`](../companion/chapter_09/analyze_ch09.py). The complete 451 MB raw+JPEG archive is backed up in [Google Drive `ch09_kodiak`](https://drive.google.com/drive/folders/16pUnlSnVLGM-FMUC5zHpTwI_3x3ty2Xv), with compact crops and CSVs retained in `english/data/captures/ch09_kodiak/`.

- **Pure `σ²/N` law vs. real `b²` bias floor (`Eqs. 9-2 & 9-3`):** On the dark shadow ROI, disjoint temporal variance scales **`1.00× → 1.99× → 3.98× → 7.99×`** for `N = 1, 2, 4, 8` (within `0.5%` of ideal `1/N`). Against the 4-frame `ISO 50 / 368.97 ms` reference, total dark PSNR improves from **`44.99 dB` (`N=1`) → `50.23 dB` (`N=4`) → `52.74 dB` (`N=9`) → `54.21 dB` (`N=16`)**, bending smoothly onto the fixed dark-current/FPN bias floor `b² = 1.92×10⁻⁶` (`b = 0.00139`).
- **4 short frames vs. 1 long frame at equal integration (`Sec. 9.1.5`):** Comparing `4 × 5.76 ms` (`ISO 3200`) against `1 × 23.06 ms` (`ISO 800`, identical total exposure `23.06 ms` and identical brightness) directly exposes the readout-noise penalty: in the bright fabric weave (shot-noise dominated), `N = 4` (`41.16 dB`) and `1×` long (`40.99 dB`) tie within `0.17 dB`, whereas in deep shadows (read-noise dominated), **`1×` long (`52.32 dB`) beats `N = 4` short frames (`50.23 dB`) by `+2.09 dB`** (`1.61×` lower MSE) because four short frames pay four sensor readouts instead of one — at the cost of `4×` longer per-frame motion-blur integration.
- **Unclipped negative noise (`Sec. 9.1.1`):** In the deep dark-navy red channel, **`8.27%`** of black-level-subtracted linear RAW values are `< 0.0`; zero-clipping before averaging introduces a **`+2.61%`** positive mean bias.
- **Motion fallback & effective frame count `N_eff` (`Sec. 9.5`, `Ex. 9-9`):** On the real `kodiak` 9-frame `ISO 3200` color-edge burst with a foreground object entering frames `k ≥ 1`, unscreened averaging drops static MSE `8.44×` (`1.14×10⁻⁴ → 1.35×10⁻⁵`) while exploding moving-object MSE `301×` (`3.31×10⁻²`). Per-pixel robust rejection (`τ = 0.06`) preserves static averaging (**`N_eff = 8.99`**, `1.35×10⁻⁵` — with rare isolated noise rejections visible as `N_eff = 7–8` speckles per Sec. 9.5.1) while cleanly falling back to **`N_eff = 1.00`** on the moving object (`1.10×10⁻⁴`, `301×` ghost reduction).
- **Measured capture span & RAW16 buffer budget (`Sec. 9.6.3`):** At `4080×3064` `RAW16` (`23.84 MiB/frame`), `N = 4` spans **`699.9 ms`** (`95.4 MiB`), `N = 9` spans **`1833.1 ms`** (`214.6 MiB`), and `N = 16` spans **`3366.3 ms`** (`381.4 MiB`) — showing steep latency/memory cost for only `+1.47 dB` dark gain past `N = 9`.

Table 9-1 summarizes the real-device low-light burst measurements.

*Table 9-1: Real-device low-light nested burst sweep, equal-integration `4× short vs. 1× long` readout test, and measured capture span / `RAW16` buffer budget on `Google Pixel 11 Pro XL` (`kodiak`, `ch09_kodiak`).*

| Method (`kodiak` Camera 0, `ISO 3200 / 5.76 ms` unless noted) | Frames `N` | Measured Span (ms) | Packed `RAW16` (MiB) | Weave PSNR (dB) | Edge PSNR (dB) | Dark PSNR (dB) | Key Diagnostic Finding |
|---|---:|---:|---:|---:|---:|---:|---|
| Single `N=1` RAW baseline | `1` | `0.0` | `23.8` | `35.41` | `38.92` | `44.99` | Heavy grain; `8.27%` neg. dark-red px |
| Single `N=1` + `3×3` spatial box | `1` | `0.0` | `23.8` | `44.29` | `47.82` | `53.07` | Lowers flat noise but blurs weave/edges |
| Nested Burst `N=2` | `2` | `233.3` | `47.7` | `38.34` | `41.87` | `47.70` | `+2.93 dB` weave (`1.99×` temporal var) |
| Nested Burst `N=4` (`23.0 ms` total) | `4` | `699.9` | `95.4` | `41.16` | `44.68` | `50.23` | `3.98×` temporal var; pays 4 readouts |
| **Matched `1×` Long (`23.06 ms / ISO 800`)** | `1` | `0.0` | `23.8` | `40.99` | `44.98` | **`52.32`** | **`+2.09 dB` over `N=4` in dark (1 readout!)** |
| Nested Burst `N=9` | `9` | `1833.1` | `214.6` | `44.21` | `47.78` | `52.74` | Sweet spot before `b²` floor & span blow-up |
| Nested Burst `N=16` | `16` | `3366.3` | `381.4` | **`46.08`** | **`49.70`** | **`54.21`** | Diminishing returns (`+1.47 dB` over `N=9`) |

![Real Pixel 11 Pro XL (kodiak) low-light burst crops, σ²/N vs. bias-floor verification, equal-integration readout test, and negative-sample clipping bias](../figures-en/ch09/ch09_real_kodiak_burst_scaling.png)

*Figure 9-6: Real `Pixel 11 Pro XL` (`kodiak`) low-light burst crops, `σ²/N` vs. bias-floor verification, equal-integration readout test, and negative-sample clipping bias.*

![Motion-fallback ablation, real-RAW effective frame count N_eff map, and measured quality–span–buffer trade-off](../figures-en/ch09/ch09_burst_motion_fallback_and_budget.png)

*Figure 9-7: Motion-fallback ablation, real-RAW effective frame count `N_eff` map, and measured quality–span–buffer trade-off.*

## Chapter Summary and Comprehension Check

Low-light quality is limited at capture by photon shot noise and read noise. Single-frame denoising trades noise for lost texture and blurred edges. Averaging N aligned frames of the same signal divides the variance of independent zero-mean noise by N, but fixed bias and correlated noise do not average away, so the benefit flattens as N grows. The benefit also requires alignment to a chosen reference time: misalignment, interpolation, parallax, and moving subjects introduce structural errors, and robust weights or reference fallback avoid them at the cost of fewer effectively averaged frames. Frame count should therefore be chosen by region-wise evaluation under capture-span, buffer, and motion constraints. The real-device burst sweep shows the pattern: on the dark shadow region, variance falls almost exactly as 1/N up to eight frames, but going from 9 to 16 frames adds only about 1.5 dB of PSNR while capture span and memory nearly double.

After completing this chapter, answer the following without looking at the text:

1. Which signal, and which reference time, is being averaged?
2. Which errors are independent and shrink as N grows, and which are shared biases that remain?
3. Does the static-scene gain come with motion failures or capture-span and buffering costs?

## Homework

Classroom exercise index: E01 see 9.1.4; **Classroom exercise E02:** combined with E03 in 9.3.4; hand-calculate the nine-frame gain, then add a bias or correlation term; **Classroom exercise E03:** in the same place, for checking changes in the conditions of Eqs. (9-3) and (9-4); E04 see 9.5.3; E05 see 9.6.3.

Undergraduate: H01—H06; for graduate students, add H07—H08. Table 9-2 lists the homework problems.

*Table 9-2: Chapter 9 homework problems (H01–H06 core; H07–H08 research extensions).*

| Question | Problem |
|---|---|
| H01 | Distinguish brightening, collecting more signal, spatial denoising, and multi-frame averaging; give the inputs and costs. |
| H02 | Given σ=0.06, calculate the variance and standard deviation for 1/4/9 frames; for b=0.02, calculate bias and MSE. |
| H03 | For 640×480 RGB float32, calculate the bytes and MiB for 1/4/9 frames, and list uncounted temporary buffers and capture span. |
| H04 | Explain why ghosting, correlated noise, or color inconsistency can remain after global alignment, and state the limits of the averaging formula. |
| H05 | Give two causes and a distinguishing check for each of texture removal, double edges, and sequence flicker. |
| H06 | Freeze the same burst, reference, ROI, metrics, thresholds, development/validation split, and frame budget for five methods. |
| H07 | Derive the equicorrelated variance; use N=9, ρ_n=0.25, and σ=0.06 to check it; simulate using independent bursts. |
| H08 | Ablate motion weighting and temporal smoothing separately, recording static, motion, temporal residual, effective count, and latency. |

## Lab L09: Benefits and Failure Conditions of Multi-Frame Averaging

**Companion code & dataset:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 9: [`burst.py`](../companion/chapter_09/burst.py) (same-exposure burst reconstruction and 4000-trial correlation-limited noise tests), [`capture_ch09.py`](../companion/chapter_09/capture_ch09.py) (auto-probed Android Camera2 low-light burst capture), [`analyze_ch09.py`](../companion/chapter_09/analyze_ch09.py) (real-RAW `1/N` vs. bias-floor analysis, equal-integration test, `N_eff` map, and Figures 9-6/9-7), and [`run_lab_l09.py`](../companion/chapter_09/run_lab_l09.py) (end-to-end offline verification), reusing [`registration.py`](../companion/chapter_08/registration.py) and [`motion.py`](../companion/chapter_08/motion.py). Full 23-frame `Pixel 11 Pro XL` (`kodiak`) dataset (`451 MB`): [Google Drive `ch09_kodiak`](https://drive.google.com/drive/folders/16pUnlSnVLGM-FMUC5zHpTwI_3x3ty2Xv).

### L09.1 Inputs and Methods

The complete companion implementation lives in [`english/companion/chapter_09/`](../companion/README.md). Students implement and audit the assigned burst route below. `CH09-L09-V1` is 24×40, with 9 frames, fixed linear RGB, and additive independent noise, σ=0.06, without clipping before estimation. Development seed 9 and validation seed 109 each have static, camera-translation, and person-motion scenes. The reference is frame 0, with an interval of 10 ms.

The five methods are the original single frame, 3×3 single-frame smoothing, direct averaging, estimated-alignment averaging, and fixed rejection after alignment/reference fallback. The three multi-frame methods scan N=1/4/9. Methods may read only the input images and specified metadata; ground-truth displacement is in a separate reference file. The motion threshold 0.12 is a frozen teaching configuration; the locally retained count is not fixed at N.

### Assigned components and reduced P02 project

Implement [burst reconstruction and noise trials](../companion/chapter_09/burst.py); use [motion interfaces](../companion/chapter_08/motion.py) for the advanced local-confidence extension. The core submission normalizes one equal-exposure contract, remaps samples, propagates masks, accumulates weights/counts and preserves reference fallback with invalid status. A short demonstration averages RGB values 0.1 and 0.3 to 0.2; an invalid second frame leaves count one and output 0.1.

The assigned `burst.py` reference uses 24×32 generated RGB, response noise 0.015, trial noise 0.03 and threshold 0.06. The classroom version of L09 uses 24×40, noise 0.06 and threshold 0.12. Keep these versioned scales separate when quoting results. The measured Chapter 2 sensor collection is sequential dark/flat evidence; it is not a moving low-light scene burst and must not be relabeled as one.

For reduced Project P02 (see [`english/companion/projects/project_core.py`](../companion/projects/project_core.py)), compare single, direct, aligned and robust reconstruction on the same nested burst. Freeze reference time and crop, vary one alignment/rejection choice and retain an unsuccessful trial. For transfer, move a local object or invalidate a correspondence; report static/motion error, coverage and local accepted counts. Submit code/configuration, theoretical/repeated variance, stage maps, same-display views and a two-page decision/failure report. New motion labels are evaluation data, never method inputs.

### L09.2 Three-Hour Procedure

1. Protocol and predictions, 20 minutes: list the conditions of Eq. (9-2), and freeze the time, display, ROI, and resources.
2. Static-scene check, 40 minutes: compare tables from repeated noise trials with theory, and check smoothing’s loss of fine texture.
3. Alignment/motion, 45 minutes: inspect estimated displacement, masks, and person boundaries; compare direct and aligned averaging.
4. Evaluation/budget, 45 minutes: review the five regions, retained counts, and frame-count scan; change one thing only, then validate on real `ch09_kodiak` low-light RAW crops.
5. Report, 30 minutes: submit the theoretical discrepancy, failure, and definitions of input buffering, capture span, and kernel.

```sh
# 1. Run end-to-end offline Lab L09 checks (Worked Examples 9-2..9-9, correlated noise trials & real kodiak burst):
PYTHONPATH=english python3 -m companion.chapter_09.run_lab_l09 --data english/data/captures/ch09_kodiak --output /tmp/ch09-l09

# 2. Run standalone T10 burst reconstruction & 4000-trial correlation test:
PYTHONPATH=english python3 -m companion.chapter_09.burst --output /tmp/ch09-burst

# 3. Optional live Android Camera2 low-light burst capture (auto-probed EV) & full analysis:
PYTHONPATH=english python3 -m companion.chapter_09.capture_ch09 --serial <DEVICE_SERIAL> --out english/data/captures/ch09_live
PYTHONPATH=english python3 -m companion.chapter_09.analyze_ch09 --data english/data/captures/ch09_live --figures english/figures-en/ch09
```

The companion scripts write `burst.json`, `ch09-burst-sweep.csv`, `ch09_summary.json`, `CH09_REPORT.md`, and Figures 9-6 and 9-7. The 4000 generated bursts in `noise_trials` independently verify `ρ_n = 0` and `ρ_n = 0.25` across `N = 1, 4, 9`. Running the same seed again reproduces the hash and does not increase independent repetitions.

### L09.3 Submission and Assessment

Submit a 2—3-page report, at least four methods, an N scan, fixed regions and crops with the same display, an effective-count map, theoretical-versus-measured differences, one ablation, and a failure case. Assessment follows the 15%/25%/20%/25%/15% breakdown for problem/method/reproducibility/evaluation/limitations. Research groups may replace some basic operations with correlation terms or robust weighting, but must not skip explaining the same-signal and same-time conditions.

Complete real-device tables and reproduction logs are archived in [`CH09_REPORT.md`](../data/captures/ch09_kodiak/CH09_REPORT.md) and [Google Drive `ch09_kodiak`](https://drive.google.com/drive/folders/16pUnlSnVLGM-FMUC5zHpTwI_3x3ty2Xv). Reports should still distinguish synthetic variance validation from single-scene real-device measurements rather than claiming universal night-mode generalization.

## Project Starting Point and Key Terms

P02 uses a burst assumptions and resource card to compare single-frame, direct, aligned, and motion-aware processing; P04 may optionally investigate correlated noise, weight bias, and local robust fusion. Subsequent multi-frame super-resolution also reuses the correspondence and temporal contracts, but its sampling model and reconstruction objective require separate derivations.

Table 9-3 lists the key terms and abbreviations introduced in this chapter.

*Table 9-3: Key terms and abbreviations in Chapter 9.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Burst | — | A set of captures taken over a short period |
| Shot noise | — | Photon-counting noise whose variance grows with the signal |
| Read noise | — | Signal-independent noise added by the readout electronics |
| Fixed bias | — | A systematic error shared across repeated samples; it does not average away |
| Correlated noise | — | A random term with nonzero covariance between frames |
| Reference frame | — | The frame whose capture time defines the output |
| Effective frame count | N_eff | The number of samples actually retained at a location after rejection |
| Robust weighting | — | Down-weighting samples that disagree with the reference |
| Reference fallback | — | Using only the reference frame where alignment or consistency fails |
| Temporal flicker | — | Unintended frame-to-frame variation under static or motion-compensated conditions |

## References and Further Reading

[R09-1] Hasinoff et al., *Burst Photography for High Dynamic Range and Low-Light Imaging on Mobile Cameras*, ACM TOG, 2016. An introduction to RAW burst, alignment, fusion, and post-processing tasks; the basic experiment does not reproduce the complete HDR+ pipeline.

See the [Companion Code Index](../companion/README.md), the [Chapter 9 Real-Device Low-Light Report](../data/captures/ch09_kodiak/CH09_REPORT.md), and the [Chapter 9 Google Drive Dataset Archive (`ch09_kodiak`)](https://drive.google.com/drive/folders/16pUnlSnVLGM-FMUC5zHpTwI_3x3ty2Xv) for complete reproduction logs and raw captures.
