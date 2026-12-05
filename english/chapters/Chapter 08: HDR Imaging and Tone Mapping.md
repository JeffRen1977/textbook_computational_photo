# Chapter 08: HDR Imaging and Tone Mapping

A signboard at a street corner at night emits intense light, while a person stands beneath it, their clothing almost invisible in the shadows. The exposure control in Chapter 5 can choose to protect either the person or the signboard, but cannot guarantee that a single capture will keep both within a reliable range. Now suppose two images can be captured in succession: a short exposure preserves the signboard, and a long exposure records the shadows. New questions follow: Is the person still in the same place? Are the values in the two images comparable? How can the final display accommodate the recovered range? This chapter answers these three questions in turn, separating the addition of captured information, estimation of the scene signal, and production of a display image into stages that can be checked.

**Learning objectives**

1. Calculate relative scene signal from the response domain, exposure time, and valid masks, and identify locations where no exposure provides a reliable sample.
2. Distinguish linear fusion, display-domain exposure fusion, and tone mapping, and implement fixed alignment, weighting, and motion fallback.
3. Evaluate static-scene gains, motion failures, and resource costs separately under the same reference time, common scale, and display conditions.

Allocate 15/20/15/20/10/10 minutes to the six sections, totaling 90 minutes including classroom activities. Allow 60–90 minutes of reading. Core L08 takes about 3 hours; confidence/precision extensions add 1 hour. Core scope is valid fusion, warp direction and a changed-motion failure; unknown response and local tone are advanced conceptual extensions. L08 uses a synthetic RGB experiment developed independently for this book; it does not depend on a phone's proprietary HDR interface. Prerequisites are response and saturation in Chapter 2, data domains in Chapter 3, exposure constraints in Chapter 5, and the evaluation contract in Chapter 7.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_08/`](../companion/chapter_08/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_08)) — core modules [`hdr.py`](../companion/chapter_08/hdr.py), [`motion.py`](../companion/chapter_08/motion.py), [`registration.py`](../companion/chapter_08/registration.py); lab runner [`run_lab_l08.py`](../companion/chapter_08/run_lab_l08.py); device capture and analysis [`analyze_ch08.py`](../companion/chapter_08/analyze_ch08.py) and [`capture_ch08.py`](../companion/chapter_08/capture_ch08.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch08_kodiak/`](../data/captures/ch08_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 8 real-device report](../data/captures/ch08_kodiak/CH08_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 8 dataset folder (`ch08_kodiak`)](https://drive.google.com/drive/folders/1-OqkNhPv6DWDDrbpSWFew2EM9qbQUF_t) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 8.1 Dynamic Range and Exposure Complementarity

### 8.1.1 Usable Range of a Single Frame

Dynamic range must be defined with respect to an object. Scene range describes the signals from dark to bright in the current task; usable capture range describes the values the sensor and processing chain can support under specified noise, limit, and precision conditions; display range describes the amplitudes an output device or specified encoding can present. These three ranges are related, but they are not the same ratio. Dividing the minimum code value in an image by its maximum code value does not directly yield the true scene dynamic range: the minimum may be a black-level subtraction error, and the maximum may already be clipped.

Suppose a teaching channel has had its black level subtracted and has a normalized upper limit of 1. For ease of judgment, stipulate that only samples greater than 0.02 and less than 0.99 may participate in fusion. These two thresholds are a classroom protocol, not a universal sensor standard. Values below the lower threshold may still contain signal, but are insufficient to support a reliable estimate in this task; values at the upper limit no longer tell us the amplitude beyond it. Validity should be stored together with the values. A location that has failed validity checks must not be filled with 0 and then interpreted as truly having no light in the scene.

### 8.1.2 Division of Information Between Short and Long Exposures

With aperture, response gain, and scene fixed, in the unsaturated linear region, the longer the exposure time, the greater the response amplitude. A long exposure brings some shadows into the usable range, while pushing some highlights to the upper limit; a short exposure has the opposite role. Complementary gains arise when at least one image provides a usable sample at that location—not when averaging two clipped values happens to produce a value within range. Range checks must be performed before division by exposure time and fusion.

**Worked example 8-1: Coverage and Gaps.** Take two frames with exposure times of 2/8 ms. If the relative scene signal is 0.05/ms, the samples are 0.1/0.4, and both frames are valid; if it is 0.2/ms, the samples are 0.4/1.0, and only the short frame is valid; if it is 0.001/ms, the samples are 0.002/0.008, and neither frame meets this chapter's lower threshold. If it is 0.8/ms, both frames are clipped to 1.0. These last three cases are, respectively, highlight complementarity, missing shadow information, and missing highlight information; they should not all be labeled successful fusion.

**Reasoning and transfer.** Apply the range test to captured values before normalization. The long observation at 0.2/ms is 1.6 before clipping, and both observations at 0.8/ms exceed 1. Transfer: compute a third exposure interval and state whether it fixes both the amplitude and timing gaps. Table 8-1 summarizes which frame supplies each tonal region and the decision used in this chapter.

*Table 8-1: Exposure coverage cases—which frame supplies each tonal region and the decision rule used in this chapter.*

| Case | Short frame | Long frame | Decision in this chapter |
|---|---|---|---|
| Shadows enter the long-frame range | Below lower threshold | Valid | Use long frame |
| Mid-range amplitude | Valid | Valid | Check consistency, then fuse |
| Highlights remain within short-frame range | Valid | Saturated | Use short frame |
| Neither frame has reliable information | Low value or saturated | Same type of invalidity | Mark as missing |

### 8.1.3 Exposure Sequence and AE Constraints

The exposure bracket first follows the input contract from Chapter 5: camera, focus, aperture, valid region, black level, exposure time, gain, white balance, and color processing must be traceable. If the two frames use different total gains, dividing by time is insufficient to put the values on the same response scale; if the lens or WB changes, spatial or per-channel changes are also involved. The basic experiment holds these conditions fixed and changes only the exposure time. This restriction gives every difference in value a clear interpretation.

Record the capture time as well as the exposure time. 2 ms and 8 ms are integration durations; they do not imply that the centers of the two exposures are only 6 ms apart. Readout, scheduling, and waiting may make the capture span longer. Using the middle exposure as the reference can often balance content and usable range, but this is a strategy to be compared; this experiment fixes the first frame as the reference, and all methods must respect the same target time. Changing the reference frame is a separate capture or timing ablation.

### 8.1.4 Time and Motion Risks

Multiple frames introduce time into image estimation. The background shifts with camera movement, a person may move independently, car lights may flicker, and occlusion may cause a location to show a different surface. Even when the exposure times and ratio of two photographs are accurate, the scene signals may not be the same. Explaining all these differences as noise will cause fusion to create object positions between the two times that do not actually exist. Alignment can solve only the coordinate changes its model can describe.

Exposure blur during an exposure should also be distinguished from displacement between exposures. Shifting the edges in a long-exposure frame as a whole to the correct position will not automatically undo the blur that occurred during that frame's integration. Rolling shutter can also cause different rows to correspond to different times. The basic treatment introduces a synthetic model with instantaneous capture and global translation; real capture must add evidence about timing and blur. **Classroom exercise E01:** Fill in the valid sets for four locations in the table above, and explain why “at least two frames” does not mean “at least one reliable frame.”

### 8.1.5 Inferring an Exposure Bracket from the Range

Exposure can be inferred from the task's reliable range rather than chosen by experience alone. In a linear, noiseless model, the usable signal interval for exposure t is from the lower limit/t to the upper limit/t. As exposure time increases, the entire interval shifts toward lower signals; the ratio of the interval's width does not change, but the union of multiple exposure intervals may cover a wider range of the scene. Whether the union is continuous also depends on the ratio between the two exposure times and their overlap. If there is a gap between the two intervals, adding another frame does not guarantee reliable evidence for all intermediate amplitudes.

Take lower limit 0.02 and upper limit 0.99. The interval for 2 ms is (0.01, 0.495), and for 8 ms it is (0.0025, 0.12375); their union covers (0.0025, 0.495), with an overlap region that supports a consistency check. These are ideal boundaries; noise makes the actual validity decision vary randomly, so the interval endpoints cannot be treated as an absolute guarantee of recovery. If a third exposure is intended only to fill in the dark end, first calculate what coverage it changes, then calculate the cost in integration time and capture span as well, rather than assuming a gain merely because the number of frames increases.

When planning, also ask which time the task region needs. A signboard may be stationary over a long time span, while a person's expression may change. If only the short frame meets the timing and blur requirements in a key region of the person, the exposure coverage map should mark spatial, amplitude, and temporal constraints together. A value may be valid in a long frame and still not correspond to the same surface at the target time. Including these conditions in the capture card makes it possible to predict, before the algorithm runs, which gains should appear and which regions will necessarily require conservative fallback.

## 8.2 Response, Linearization, and Radiance Estimation

### 8.2.1 Response and Data Domain

Start with a single-channel model after black-level subtraction, with fixed gain and no clipping:

$$
y_k(p)=t_k L(p),\qquad \widehat L_k(p)=\frac{y_k(p)}{t_k}.\tag{8-1}
$$

Coordinate p belongs to the reference image; time is measured in ms; y is the normalized linear response, and L is in units of that response per ms. This L represents only the relative scene signal under this data contract. Without spectral, lens, sensor, and geometric calibration, it is not absolute radiance. Equation (8-1) also does not cover black-level subtraction bias, different response gains, local tone processing, or temporal changes.

JPEG generally includes encoding and processing; a fourfold difference in display values does not mean that the scene signal or exposure time differs by a factor of four. A known encoding can be inverted, but inverse encoding cannot undo saturation, denoising, sharpening, or local adjustments that have already occurred. The basic experiment directly provides linear RGB; any recovery of an unknown response in a research extension should specify its calibration inputs, solution conditions, and remaining ambiguities separately. See [R08-1] for work on response recovery; the basic treatment in this chapter does not implement response-curve solving.

### 8.2.2 Exposure Normalization

**Worked example 8-2: Consistent Estimates from Two Captures.** For 2/8 ms and 0.1/0.4, both relative estimates are 0.05/ms. The consistent results support the linear proportional model at this location, but one location alone cannot prove that the entire camera chain is linear. Check across multiple unsaturated amplitudes, colors, and locations, and preserve the allowed error. Even perfectly consistent responses do not rule out a fixed bias shared by both frames.

**Worked example 8-3: Dividing by Exposure Time After Clipping.** For 0.4/1.0, the short-frame estimate is 0.2/ms. The long-frame value 1.0 has been marked as saturated; dividing it by 8 to obtain 0.125/ms merely scales the clipped code value and does not recover the scene amplitude at that location. If the two are still averaged equally, the result will be 0.1625/ms, producing a definite underestimate. The numerical comparison in Table 8-2 shows that an attractive intermediate result can also come from invalid input.

**Reasoning and transfer.** Averaging 0.2 and clipped 0.125 gives 0.1625, an error of −0.0375/ms or −18.75% against 0.2. Reject the clipped contribution rather than trying to infer its magnitude from 1. Transfer: if both exposures clip, which coverage and error fields must be missing?

*Table 8-2: Per-location validity after dividing by exposure time (Worked examples 8-2 and 8-3). Clipped samples are excluded rather than rescaled.*

| Location / frame | Time (ms) | Observation | Divided by time | Can participate? |
|---|---|---|---|---|
| A, short | 2 | 0.1 | 0.05 | Yes |
| A, long | 8 | 0.4 | 0.05 | Yes |
| B, short | 2 | 0.4 | 0.2 | Yes |
| B, long | 8 | 1.0, saturated | 0.125 | No |

### 8.2.3 Weighted Relative Signal Estimation

Combine aligned, same-scale, valid samples into a set and use nonnegative weights:

$$
\widehat L(p)=\frac{\sum_k w_k(p)y_k(p)/t_k}{\sum_k w_k(p)},\qquad w_k(p)\geq0,\quad\sum_k w_k(p)>0.\tag{8-2}
$$

The simplest scheme uses binary weights: 1 for valid and 0 for invalid. It is easy to calculate by hand and clearly exposes the role of the input range. Weights do not create information; assigning even a small positive weight to a saturated sample still introduces an unknown amplitude. If there are no valid samples, Equation (8-2) is undefined. This chapter outputs a validity flag rather than merely using a tiny denominator to avoid an error.

Given independent unbiased estimates and their variances, precision weights can be taken proportional to the inverse variances. Here, the variances should be those after exposure normalization; the original sampling variances must not be substituted directly. Differences in time, signal-dependent noise, alignment errors, and shared bias can change the conclusion.

**Worked example 8-4: Precision weights.** The two normalized estimates are 0.04/0.06, their variances are 0.0004/0.0001, the precision ratio is 1:4, and the weighted result is 0.056; the equal-weight result is 0.05. This example assumes that the variances and independence are given; it does not justify claiming that the longer frame is always better.

**Reasoning and transfer.** Weights proportional to inverse variance are 2500 and 10000; normalize to 0.2 and 0.8. The estimate is 0.2×0.04+0.8×0.06 = 0.056. Under the stipulated unbiased independent model, fused variance is 1/(2500+10000) = 0.00008. Transfer: why do shared bias or correlated noise invalidate that variance claim?

### 8.2.4 No Valid Samples and a Common Scale

Missing data must be propagated through the pipeline. Saving the reason for missing data helps distinguish insufficient capture coverage, out-of-bounds regions after alignment, motion rejection, and input-format errors. The display interface may fall back to the reference frame, but the fallback display value must not be relabeled as “recovered.” Evaluation reports recovery coverage, error over valid regions, and full-output error including fallback regions. This avoids both penalizing missing data as true black by filling it with zero and improving the average by deleting difficult regions.

The common scale of the scene signal should be frozen before comparison. This experiment uses L0=0.05/ms as the scale for nondimensionalization; all candidates and the reference use the same L0. Scaling each image by its maximum would conceal highlight-recovery errors along with changes in scale. Absolute comparisons across devices require additional calibration; two arbitrarily normalized values cannot be compared directly. **Classroom exercise E02:** Complete the estimates for A and B, and describe how to save separately the displayed output value and the validity status when both frames are saturated.

### 8.2.5 Units of Noise After Normalization

Assume that the additive noise in the response sample y has variance v_y, and that time t is exact and fixed. After dividing by time, the variance is v_y/t². The squared units change from response² to response²/ms². If two frames have the same read-noise variance, the normalized read-noise term is smaller for the longer frame; if there is also a signal-dependent photon term, it should first be expressed in the same response domain and then normalized separately. One cannot argue between “longer exposures have more noise” and “longer-exposure estimates are more accurate” based only on the variance of the original code values.

For example, if the response standard deviation is the same at 0.006, the normalized standard deviations for 2/8 ms are 0.003/0.00075. If the two observations have the same signal, are independent, and are unclipped, the variance of their equal-weight average is the sum of the two variances divided by four. The precision-weight ratio is 1:16, not 1:4. This example fixes additive read-noise; a realistic signal-dependent model would yield a different ratio. Noise in L08 is added in the response domain, followed by clipping; selection near the upper and lower bounds violates the simple unbiasedness condition.

Thresholding can also introduce selection bias. A true low signal is accepted only when positive noise happens to push it above the lower bound, so the mean of accepted samples may be too high. Looking only at accepted MSE or the count of long-frame samples is not enough to prove unbiasedness. The basic workflow retains full fallback error, valid-region error, and coverage; research groups can observe this bias through statistics over independent repetitions. This check turns “usable range” from a simple Boolean judgment into an explicit task protocol under noisy conditions, rather than treating the threshold as physical truth.

## 8.3 Registration and Confidence

### 8.3.1 Reference Frame and Coordinates

Define the reference frame as k=0. If a static background point appears at x in the reference coordinates and at x+d in another frame, its content displacement in the other frame relative to the reference is +d. To map it back onto the reference grid, sample the other frame at x+d. The tool's forward displacement, inverse sampling, and array indexing should be explained separately; do not write only “shift=2” and leave students to guess the direction.

**Worked example 8-5: Alignment direction.** The reference bright point is at x=10, and the bright point in the second frame is at x=12. The content displacement is +2; when producing the aligned output at x=10, read the second frame at x=12. If calling a forward translation function, pass −2. If +2 is passed by mistake, the bright point will move to x=14, increasing the error. Checking the sign with a single point or a small array is more reliable than guessing the direction from the final image.

**Reasoning and transfer.** Output index 10 must sample source index 12. A content displacement +2 and an output forward shift −2 describe the same registration. Transfer: use a single impulse to verify a new API before trusting the sign in a full image.

### 8.3.2 Known and Estimated Translation

The basic workflow has two steps. First, use the known displacement recorded by the generator to check the sampling function; this is an upper-bound geometric check. Second, estimate displacement from the images and save the estimate, cost, and status. The method's inputs contain only observable images and specified metadata. Ground truth is in a separate reference file; an “estimated alignment” must not directly read it and then present the ideal displacement as the performance of a practical algorithm.

L08 searches over two-dimensional integer displacements from −3 to +3 pixels after exposure normalization. The comparison region is fixed by removing a four-pixel border; each candidate uses the same grid, computes cost from the mean RGB brightness difference, and then averages the smallest 70% of residuals. This reduces the effects of local motion and clipping, but does not guarantee a correct selection. It is an interpretable teaching estimator in this book, not a complete reproduction of a mature HDR alignment method.

### 8.3.3 Interpolation, Masks, and Valid Coverage

Remapping involves both numerical interpolation and coverage checks. Bilinear interpolation combines four neighboring pixels and may require out-of-image data at the boundary. Filling with black, replicating endpoint values, or extrapolating can each define a display rule, but these values must not be passed off as real coverage. For samples that were originally invalid, it is also necessary to decide whether the interpolation support includes them; do not first interpolate an intermediate value and then classify it as reliable.

**Worked example 8-6: One-dimensional coverage.** On an integer grid of width 10, correcting the second frame by −2 to match the reference means that reference outputs x=0…7 can read input x=2…9, while x=8 and 9 are outside the input. This differs from the missing edge for a correction in the opposite direction. When evaluating multiple candidates, use a predetermined common region and report each candidate's coverage separately; allowing a candidate with higher error to crop away its difficult boundary undermines fairness. The support of the actual interpolation kernel should also be included in the coverage conditions.

### 8.3.4 Motion Beyond Global Alignment

Background alignment only shows that a certain type of background change is compatible with the global model. If a person independently moves four pixels in the second frame, the person's edges still come from different locations even if the background overlaps perfectly. The background hidden by the person may not be visible in any frame; no translation can turn a person's color into the hidden background. Figure 8-1 distinguishes these two types of motion.

```mermaid
flowchart LR
  A[Second-frame background and person] --> B[Estimate background translation]
  B --> C[Background returned to reference coordinates]
  C --> D[Person still has local residual]
  D --> E[Consistency check or reference fallback]
```

*Figure 8-1: Global background alignment versus local subject motion. Translation returns the background to reference coordinates, but the moving person keeps a local residual that must be handled by a consistency check or reference fallback.*

Confidence is a statistic defined by the algorithm. A low residual may result from a flat region, while a large cost difference may also result from distinctive clipped texture. Saving the sample count, the best-versus-second-best difference, background structure, and failure status makes confidence interpretable. **Classroom exercise E03:** In a diagram where the bright point moves two cells to the right and the person moves another four cells, mark which residual after alignment is explained by the global model and which still requires local processing.

### 8.3.5 Matching Domain and Valid Evidence

Exposure differences affect the matching cost. If the brightness difference between long- and short-exposure images is used directly, the intermediate intensities may differ greatly even when the coordinates are correct; normalization can reduce this difference, but gives an incorrect ratio at saturated locations. The basic trimmed cost uses smaller residuals, but this does not mean that it identifies all saturation. A more reliable extension should pass the original-observation validity masks into the comparison as well and freeze the candidates' common support, preventing a displacement from winning merely because only a few good points remain.

Try a static bright point on a flat background: if the bright point is saturated in the long frame and the background is below the lower bound, there may be very few usable correspondences. The minimum cost will still return a displacement, but the returned value does not imply that sufficient evidence exists. Check the sample count, texture span, best-versus-second-best difference, and allowed mismatch. If these conditions are insufficient, keeping the reference time and rejecting the auxiliary frame is easier to interpret than returning a random displacement and then fusing it. Fallback does not mean setting the true displacement to zero; it declares that the estimate did not support that stage.

Interpolation validity must account for both space and magnitude. If three points in a window are valid and one is saturated, the bilinear intermediate value may be below the upper limit but still contain an unknown magnitude. An extension may require all support points to be valid, or use normalized valid weights under explicit conditions; either choice changes coverage and the meaning of the estimate. The basic approach first checks the direction using integer displacement, then limits conclusions about mixing invalid samples. Saving the original mask, remapped mask, and fusion count makes it possible to directly detect where a validity label was lost.

## 8.4 Fusion Weights and Motion Handling

### 8.4.1 Valid Set and Linear Fusion

The output of the linear approach remains a relative scene signal and can be considered using the noise and range discussion in Chapter 2. First perform range checks and exposure normalization, then remap to common coordinates, and then fuse according to Equation (8-2). The basic implementation uses common RGB-pixel validity: a pixel contributes only if all three channels are within the reliable range. This is more conservative than per-channel validity, but does not quietly treat selections from different locations or exposures in the three channels as a validated color-preservation strategy.

Save the number of valid exposures at each location, the normalized samples, and the weights. A location with only one valid frame can have a normal estimate but gains nothing from multi-frame averaging; locations where both frames are valid but disagree require further diagnosis. Visualizing these states lets students see whether highlight recovery comes only from the short frame and whether shadow improvement has in fact been excluded by alignment boundaries. Stage records are more suitable for locating errors than saving only the final image.

### 8.4.2 Display-Domain Exposure Fusion

Exposure fusion directly combines images in a specified display domain, with the goal of producing a viewable image without first needing to recover a scene-signal image. See [R08-2] for the task distinction in the original exposure-fusion method. For hand calculation, L08 uses a simplified per-pixel brightness weight: samples closer to the input's mid-brightness receive higher weights, while those at the brightness boundaries receive lower weights; first encode using a fixed power function, then combine. It does not have the original method's multiscale pyramid, so a similar name must not be taken to mean a complete reproduction.

**Worked example 8-7: Outputs in two domains.** At the same valid location y=0.1/0.4, linear fusion gives 0.05/ms; directly combining the original linear exposure images with equal weights gives 0.25. If encoding is performed first and the images are then combined with equal weights, the result is instead the average of the two encoded values. These three numbers have different units and meanings. Only the first can be directly compared with L for error measurement; the other two require a defined display reference. The magnitudes of the three numbers cannot be used to judge which one recovered more radiometric information.

### 8.4.3 Motion consistency and reference fallback

Using the reference time as the target, compare the aligned, valid, normalized RGB values. The fixed rule for L08 is: if the difference between the two estimates in any channel exceeds 0.025/ms, mark them inconsistent; when fallback is enabled, retain only valid samples from the reference frame. This threshold is a teaching configuration, not a motion probability. Noise, changes in the light source, or inaccurate linearization can also trigger it. Development or real systems need to check both false rejection and missed detection.

**Worked example 8-8: The cost of fallback.** Two frames at the same location give 0.05/0.20, possibly because a person passed through. Direct averaging gives 0.125; the rule detects a difference of 0.15 and falls back to the valid estimate 0.05 from the reference. If the reference frame is already invalid at that location, the system marks it as unrecovered and retains the reference image only for display. Suppressing ghosting may leave noise in local shadows, and may also leave local highlights clipped. The benefits and costs of fallback should both be accounted for.

**Reasoning and transfer.** Difference 0.15/ms exceeds the 0.025/ms threshold; retain the reference estimate 0.05. No averaging benefit remains there. Transfer: if the reference is invalid and only the auxiliary sample is valid, distinguish the declared conservative fallback from unconditionally trusting that auxiliary surface.

### 8.4.4 Weight ablation and failure

Using the same input, compare in sequence: single frame, unaligned valid fusion, estimated-alignment fusion, and alignment followed by reference fallback. The first two differ only in whether other exposures are used; the middle two differ only in alignment; the last two differ only in inconsistency handling. List display-domain fusion separately, specifying its output domain and comparison target. If the weights, reference, alignment, and mapping are all changed at once, the final improvement cannot be attributed to any one of them.

```mermaid
flowchart LR
  A[Exposure images and metadata] --> B[Range check and linear scale]
  B --> C[Alignment to reference coordinates]
  C --> D[Linear valid-sample fusion]
  D --> E[Fixed tone mapping and encoding]
  C --> F[Specified display domain and exposure weights]
  F --> G[Display-fused image]
```

*Figure 8-2: Two separate HDR routes. Radiometric fusion in the linear domain followed by fixed tone mapping (top) versus display-domain exposure fusion (bottom); the routes share only their input and target contracts.*

The two routes in Figure 8-2 are connected only by their input and target contracts; they do not share a “radiometric PSNR” column. **Classroom exercise E04:** Fill in the weights, output, and status for four cases: consistent, saturated, locally inconsistent, and entirely invalid. Identify which type of failure is concealed by merely adding a small constant to the denominator.

### 8.4.5 Reference selection and rejection order

The order of fusion operations should be traceable: check the range of the original observations, spatial remapping, exposure normalization, consistency detection, and weight computation. Some linear operations can be reordered, but operations involving thresholds, clipping, and validity branches generally cannot be reordered arbitrarily. If images are averaged before checking for saturation, the average of a valid short-exposure value and a clipped long-exposure value can fall back into the middle range, concealing the original invalid evidence. Detecting first preserves the reason.

Reference-frame selection also determines the content used for motion fallback. If the first frame is the target, reference fallback retains the person from the first frame; using the second frame instead retains the person at another time. Both can be defined, but they cannot be evaluated directly against the same reference image and then selected by choosing the better result. When studying reference selection, first establish a corresponding reference for each target time, then fix the common task or conversion rule. This experiment uses frame 0 to avoid hiding the selection of the sharpest or most complete frame inside the fusion method.

The input conditions for residual-based rejection and rejection based on ground-truth motion labels also differ. A label-based upper bound can show the maximum possible improvement from ideal motion judgment, but it is not automatic detection accuracy. If even the label-based upper bound cannot recover a region, the reference frame may have insufficient sampling coverage or hidden information may be missing; if the automatic method is clearly worse than the upper bound, then examine residuals, noise, and thresholds. Separating the upper limit from detection error in this way is more diagnostically useful than merely checking whether the final ghosting is reduced.

## 8.5 Global/local tone mapping

### 8.5.1 Scene signal and output range

After estimating a wider range of values, a mapping is still needed for conventional displays. Using the fixed common scale L0, let u=L/L0. The basic global function is:

$$
T(u)=\frac{u}{1+u},\qquad u\geq0.\tag{8-3}
$$

It is continuous and monotonic, and its output is less than 1; its derivative decreases as u increases, so larger values are compressed more strongly. This function illustrates display compression and is also related to the global form in [R08-3], but this experiment has no automatic-exposure key, white point, or local adaptation parameters. It is not a standard HDR video transfer function. Negative signals must first be handled according to a predefined branch and recorded; the function must not continue to be treated as reliable display for physically meaningless inputs.

### 8.5.2 Monotonic global compression

**Worked example 8-9: Compression and differences.** When u=0.25/1/4, T is 0.2/0.5/0.8. The two input differences are 0.75/3, and both output differences are 0.3. Compression preserves order, but not difference in magnitude or ratio. The curve in Figure 8-3 is shown in [compression curve](../figures-en/ch08/tone-curve.svg), where the horizontal axis is the common dimensionless u and the vertical axis is the pre-display value.

**Reasoning and transfer.** T(0.25)=0.25/1.25=0.2, T(1)=0.5 and T(4)=0.8. Derivative 1/(1+u)² reduces large-amplitude differences. Transfer: compare two radiance errors after this compression and explain why display error may favor a different method.

![Global Reinhard tone-compression curve T(u) = u / (1 + u), showing how large highlight ratios are compressed into 0, 1)](../figures-en/ch08/tone-curve.svg)

*Figure 8-3: Global Reinhard tone-compression curve T(u) = u / (1 + u), showing how large highlight ratios are compressed into [0, 1).*

If L0 is adjusted automatically for each candidate, output differences include changes from both fusion and mapping. First freeze L0, then compare the images; if automatic mapping itself is the variable under study, list it separately and evaluate its stability, color, and task performance. Mapping can make shadows more visible, but it cannot recover details already lost in the input. Once multiple true values have been clipped to the same code value, monotonically expanding that code value cannot reveal their original order.

### 8.5.3 Local contrast and halos

Local mapping makes the output at a location depend on its neighborhood. It can preserve some local contrast, but it can also change spatial relationships. Near a bright edge, a dark region may be brightened to varying degrees, producing a bright or dark band. To assess halos, examine edge profiles at fixed locations, kernel support, and stage outputs; do not simply say that it “looks HDR.” A bright band can also be caused by alignment, sharpening, or color mixing, so local mapping is not the only possible cause.

The baseline uses fixed global mapping; the research group can add local mapping separately to the same fusion result. The reference target and parameters, boundary handling, and color strategy must be defined separately. Examining changes in both flat regions and step edges can distinguish global value compression from spatial overshoot. Without a physical or perceptual reference, at most report the specified observation and task; a mere increase in local contrast does not establish more accurate radiometric recovery.

### 8.5.4 Color ratios and encoding

Per-channel compression usually changes channel ratios. Another approach is to compute a specified luminance in common linear RGB, then jointly scale the three channels by the luminance-compression ratio. This preserves linear RGB ratios more directly, but still requires handling zero luminance, negative values, and out-of-gamut values. Preserving ratios does not mean preserving all perceptual attributes on every display; the color conditions in Chapter 6 still apply.

**Worked example 8-10: Per-channel processing versus joint scaling.** For dimensionless RGB=(4, 2, 1), per-channel T gives (0.8, 2/3, 0.5), and the original 4:2:1 becomes approximately 1.6:1.333:1. If the specified luminance yields a single scaling factor applied to all three channels, the original ratios are preserved, but whether the values are out of gamut must be checked separately. To distinguish the tasks in different signal domains, the L08 baseline uses fixed per-channel compression and explicitly notes this limitation; the color-ratio-preserving extension is not conflated with it.

**Classroom exercise E05:** Work through equation (8-3), replace per-image stretching with a common L0, and explain why errors before and after encoding cannot be used interchangeably.

### 8.5.5 Viewing the mapping through edge profiles

Global compression applies the same function at every location, so an ideal noiseless monotonic step retains its spatial position and order. Local mapping may use different neighborhood scales on the bright and dark sides, potentially creating a new band-shaped deviation near the edge. For diagnosis, first use a noiseless step edge, keep the fusion result fixed, and change only the mapping; record the output values on either side of the edge and on the plateaus away from it. Only if the band-shaped change appears after local mapping can this counterexample be attributed to that stage.

Color can also be checked using a small array. Multiply the linear RGB values jointly by a common brightness factor, compare with per-channel T, and then view both using the same encoding. Change only the ratio-preservation strategy, while keeping L0, clipping, display size, and reference fixed. If one candidate also applies white balance or automatic saturation enhancement, the color difference cannot be attributed entirely to tone mapping. Zero luminance, negative channels, and out-of-range target values need individually specified branches; they must not be hidden merely by final eight-bit clamping.

The observation objective need not be the same as minimizing radiometric error. The task of a compression function is presentation; it may sacrifice value ratios to make shadows visible. The task of radiometric estimation, by contrast, is fidelity to the input and scene model. Reports should separately describe “signal-estimation error, ” “visibility under the specified mapping, ” and “subjective preference.” Without an observer study, the classroom author's preference must not be presented as a universally natural appearance. The curves in Figure 8-3 are teaching calculations; actual display luminance and ambient adaptation require additional conditions.

## 8.6 Unified display evaluation for static scenes and motion

### 8.6.1 Reference time and generated ground truth

The synthetic reference is determined by an independent scene-generation function, not by the output of any fusion candidate. The target is the relative scene RGB at the time of the first frame; object motion in other frames changes only their observations, not this target. The unclipped synthetic signal is stored in the reference file, while the method's processing function receives only observations and exposure metadata. A clearly specified ideal-displacement upper bound can help with verification, but must be labeled as using additional information.

Real exposure sets usually do not have such a complete reference. A high-quality static capture can serve as a proxy, but its noise, dynamic range, and response errors must be noted; establishing a reference time for a moving person is more difficult. Without reliable scene ground truth, do not report real radiometric MSE. Ghosting on the same display, edges, highlight status, coverage, and capture logs can be reported, separating supportable observations from recovery accuracy that cannot be proven.

### 8.6.2 Highlight, shadow, and motion regions

First fix the domain, units, and reference regions for error measurement. This experiment uses five regions: overall, shadow, texture, motion band, and highlight. Regions may overlap because they address different questions; they do not need to sum to the overall region. `mse_valid` is computed only at valid recovered locations, and `coverage` gives their proportion; `mse_all` includes the reference-frame estimate used for display fallback. Therefore, when coverage is very low, looking only at valid-location error may still be misleading.

**Worked example 8-11: False improvement by dropping points.** A region has 100 points. Candidate A uses all points, with mean squared error 0.002; B accepts only 20 points, with valid error 0.0001, while the rest fall back and the full-output error is 0.01. The valid portion of B is more accurate, but this does not justify calling the entire region better. The actual table should retain all three columns. For motion bands, also inspect edge profiles and the inconsistency map; mean error is not directly equivalent to the number of ghosts.

**Reasoning and transfer.** B coverage is 20/100=0.2. Its full squared-error sum is 100×0.01=1; the valid part contributes 20×0.0001=0.002, leaving 0.998 on fallback points. Transfer: can a smaller valid error support recovery accuracy when the accepted locations differ between methods?

### 8.6.3 Same-mapping display and two types of fusion evaluation

Compare linear candidates with the same relative scene signal first; compare display candidates with a reference that has undergone the same fixed compression followed by fixed encoding. The display fusion for L08 uses the power function 1/2.2 as an explicitly stated teaching encoding; its error is not called linear radiometric error. When saving a viewing file, also ensure that encoding is applied only once: an already encoded array must not be treated as linear input and encoded again. The reference image and candidate share the same target size and crop.

The gains from going from a single frame to fusion may come from additional sampling, or they may come from the display strategy. This chapter checks these using two independent routes and identical display copies. After exploring alignment, motion fallback, or thresholds on development scenes, freeze them before checking new textures and motion inputs. Retain failed validation; do not rewrite the original experiment by loosening thresholds after the fact. The paired scenes and statistical units from Chapter 7 continue to apply.

### 8.6.4 Resources and transfer

**Worked example 8-12: Input buffers.** At 640×480, RGB float32, one frame occupies 3,686,400 bytes, or 3.515625 MiB; two frames occupy 7.03125 MiB. This is only an input representation model; it does not include alignment images, weights, outputs, runtime objects, or copies. Python lists are not tightly packed float32, so this number cannot stand in for actual process memory. The interval between exposure centers, wait for the last frame, processing, saving, and display should also be timed separately.

Kernel time in an experiment only demonstrates the runtime conditions of this offline implementation; it does not establish end-to-end latency for mobile HDR. Sensor multi-exposure readout, on-chip fusion, or video HDR encoding must be checked separately on the target device and through its official interfaces. P02 receives this chapter’s “exposure–time–fusion–display card”; freeze the target and budget before switching to more complex algorithms. Chapter 9 changes capture to equal exposures and re-establishes the statistical assumptions for averaging noise.

**Worked example 8-13: Device example—real multi-frame Camera2 HDR bracket (`Pixel 11 Pro XL`, `kodiak`).** On an attached `Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37), capture a manual exposure bracket via standard public Camera2 APIs (`CONTROL_AE_MODE_OFF`, fixed `SENSOR_SENSITIVITY = ISO 100`, locked `LENS_FOCUS_DISTANCE` and `COLOR_CORRECTION_GAINS`) stepping `2, 8, 32, 128, 512, 1024 ms` (`Experiment 8A` in `ch08_kodiak`). Pairing each `CaptureResult` with its 12-bit `GBRG` linear RAW (`black = 256`, `white = 4095`) on a bright indoor/window highlight ROI gives actual exposures `1.987 ms`, `7.990 ms`, `31.982 ms`, and `127.987 ms` with linearized readings `0.03939`, `0.15865`, `0.63876`, and `1.0000` (saturated). Dividing the three unsaturated readings by their exact `SENSOR_EXPOSURE_TIME_ns` yields **`0.01982`, `0.01986`, and `0.01997 /ms`** — agreeing within **`0.8%`** across a `16×` exposure ratio (validating Equation 8-1 on real silicon). At `128 ms`, the pixel clips at `1.0` (`0.00781 /ms`, a **`−60.9%`** underestimate if included unmasked); across the full 6-exposure bracket, naive unmasked averaging underestimates clipped highlights by **`−43.0%`** (confirming Worked Example 8-3). Meanwhile, `SENSOR_TIMESTAMP` shows the consecutive `2 ms` and `8 ms` frames (`10 ms` combined integration) are actually separated by **`127.3 ms`** due to sensor readout and session scheduling (Section 8.1.3). Classroom question: Why did the paired sRGB JPEG on the same highlight ROI drop from `0.1397 /ms` (`2 ms`) to `0.0801 /ms` (`8 ms`) even before clipping?

### 8.6.5 A failure report that can be checked

A failure report should make it possible to trace from output back to input. If the sign is still white, first check whether that location is also saturated in the short exposure, then check whether the short frame was overridden or rejected by the motion rule. If the person has double edges, check whether the background displacement is correct and whether local inconsistency was included in the weights. If colors are shifted, check the per-channel valid sets, WB, and mapping. Give at least two candidate causes for each issue, followed by stage-specific evidence that can distinguish them; avoid ending with merely “the algorithm is not good enough.”

A region-wise table can include the number of valid exposures, missing proportion, valid MSE, full fallback MSE, and same-mapping display error. List relative-signal units and display units separately; do not calculate a common mean for them. Write null for an empty valid set and retain the point count; do not fill the error for an empty set with zero. If validation involves faster motion or a wider brightness range, also report when these exceed the search range or exposure coverage: these are task feasibility limitations, not necessarily program errors.

The resource table should likewise give verifiable bounds: the bytes for the tightly packed input representation are calculated by formula, kernel time is measured in this execution, the capture span comes from generated timestamps, while phone power consumption and end-to-end performance have not yet been measured. After recording the code version and input hashes, another reader can reproduce the quality files; timing may vary with the environment. Save deterministic numerical files separately from nondeterministic timing to check the mathematics, algorithm behavior, and resources together, without using a ranking from a single machine as a substitute for task conclusions.

### 8.6.6 Real-Device 9-Stop HDR Bracket, Fusion, and Tone Mapping (`Pixel 11 Pro XL`, `kodiak`)

**In plain terms.** Six exposures, from 2 ms to 1024 ms, of a window with a bright outdoor view and dark indoor shadows test HDR fusion. One auto-exposed frame leaves less than half of the image usable, whereas the exposure set covers about 92%. RAW values divided by exposure time agree across frames until saturation, but JPEG values do not. Weighting frames by their noise level improves shadows more than equal weights, per-pixel fallback removes the ghost of a moving object, and tone mapping on luminance keeps colors, whereas mapping each channel separately shifts them by up to 9%.

To test Chapter 8's exposure-coverage, linearity, noise-scaling, ghosting-fallback, and color-ratio contracts on a genuine high-dynamic-range scene (bright outdoor brick exterior viewed through a window alongside dark indoor shadows), we captured a 14-frame manual HDR dataset (`ch08_kodiak`, 12-bit `GBRG` RAW `4080×3064`, `row_stride = 8192 B`, `black = 256`, `white = 4095`, paired with JPEGs) on an attached **`Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37)** using 100% public `android.hardware.camera2.*` APIs via [`capture_ch08.py`](../companion/chapter_08/capture_ch08.py) and analyzed it with [`analyze_ch08.py`](../companion/chapter_08/analyze_ch08.py). The complete 198.0 MB raw+JPEG archive is backed up in [Google Drive `ch08_kodiak`](https://drive.google.com/drive/folders/1-OqkNhPv6DWDDrbpSWFew2EM9qbQUF_t), with compact crops and CSVs retained in `english/data/captures/ch08_kodiak/`.

- **Coverage complementarity (`Sec. 8.1.2`):** Single-frame `Auto-AE` (`11.09 ms / ISO 251`) leaves **`51.52%`** of pixels below `0.02` (dark shadows) and **`2.17%`** clipped `≥ 0.99` (bright window highlights), achieving only **`46.32%`** valid coverage. The 6-exposure union (`2 → 1024 ms`, locked `ISO 100`) doubles valid coverage to **`92.14%`** (`88.36%` with `≥ 2` overlapping exposures), preserving both the outdoor red-brick house (`2 ms`, `0.00%` sat) and deep indoor chair shadows (`1024 ms`, `7.83%` dark) simultaneously.
- **Linearity vs. JPEG nonlinearity & clipping bias (`Sec. 8.2.1`, `Ex. 8-3`):** Linear 12-bit RAW `y / t` on the highlight ROI stays flat (`0.01982 → 0.01986 → 0.01997 /ms`, `< 0.8%` drift) across `2–32 ms` before collapsing at `128 ms` due to 12-bit saturation. In contrast, the paired sRGB JPEG violates `y / t` constancy immediately (`0.1397 → 0.0801 → 0.0303 /ms`). Naive unmasked averaging across the 6 RAW exposures underestimates clipped highlights by **`−43.0%`**.
- **Shadow variance scaling & precision weights (`Sec. 8.2.5`, `Ex. 8-4`):** Measured twin-frame dark-ROI normalized noise `σ_y / t` follows the `1/t` read-noise slope from `2 → 8 ms` (`6.32 → 2.28 × 10⁻⁵ /ms`) and transitions smoothly onto the `1/√t` photon shot-noise slope from `32 → 512 ms` (`0.95 → 0.22 × 10⁻⁵ /ms`). Merging `32–512 ms` improves dark-ROI SNR by **`+8.60 dB`** with equal weights (`0.95 → 0.35 × 10⁻⁵ /ms`) and **`+13.98 dB`** with inverse-variance precision weights (`0.19 × 10⁻⁵ /ms`).
- **Alignment, motion fallback & tone-map color preservation (`Sec. 8.4.3`, `Ex. 8-10`):** On a real `kodiak` `32/128 ms` RAW pair with injected shift `(-2, 0)` and a moving foreground patch, global alignment cuts linear RMSE from `0.01064` (`100%`) to `0.00710` (`67%`) while leaving moving-object ghosts, and per-pixel reference fallback rejects `291` inconsistent pixels to slash RMSE to **`0.00218` (`20%`)** — mirroring the synthetic `T09` ablation (`0.01977 → 0.01406 → 0.00099`). On the fused real HDR radiance map, per-channel Reinhard `T(u)` distorts highlight linear `R/G` color ratios by up to **`9.1%`** (`u ∈ [4, 8)`), whereas luminance-scaled Reinhard preserves ratios within **`0.1%`**.

Table 8-3 summarizes the real-device HDR bracket measurements.

*Table 8-3: Real-device 9-stop HDR bracket coverage, radiometric linearity, highlight clipping collapse, and empirical shadow noise scaling on `Google Pixel 11 Pro XL` (`kodiak`, 12-bit `GBRG` RAW, `ch08_kodiak`).*

| Exposure / Mode (`kodiak` Cam 0) | Actual `t` (ms) / ISO | `< 0.02` Dark (%) | Valid `(0.02, 0.99)` (%) | `≥ 0.99` Sat (%) | Highlight RAW `y/t` (`/ms`) | Dark Noise `σ_L` (`×10⁻⁵/ms`) |
|---|---:|---:|---:|---:|---:|---:|
| `8A` `2 ms` (short highlight anchor) | `1.987` / `100` | `93.87%` | `6.13%` | **`0.00%`** | `0.01982` | `6.32` |
| `8A` `8 ms` | `7.990` / `100` | `73.10%` | `26.59%` | `0.30%` | `0.01986` | `2.28` |
| `8A` `32 ms` (mid anchor) | `31.982` / `100` | `48.50%` | `47.90%` | `3.60%` | `0.01997` | `0.95` |
| `8A` `128 ms` (highlight ROI clips) | `127.987` / `100` | `20.38%` | `57.93%` | `21.68%` | `0.00781` *(clipped)* | `0.45` |
| `8A` `512 ms` | `511.989` / `100` | `11.44%` | `44.61%` | `43.96%` | `0.00195` *(clipped)* | `0.22` |
| `8A` `1024 ms` (deep shadow anchor) | `1023.978` / `100` | **`7.83%`** | `33.99%` | `58.18%` | `0.00098` *(clipped)* | — *(ambient drift)* |
| `8B` Single-Frame `Auto-AE` | `11.093` / `251` | `51.52%` | `46.32%` | `2.17%` | `0.01998` *(ISO-norm)* | — |
| **6-Exp Precision-Weighted Linear HDR** | `2 → 1024 ms` (`4.15 s` span) | **`7.86%`** *(0 valid)* | **`92.14%`** (`88.4%` ≥2 exp) | **`0.00%`** *(unclipped)* | **`0.01988`** *(masked)* | **`0.19` (`+14.0 dB`)** |

![Real Pixel 11 Pro XL (kodiak) 9-stop linear HDR bracket, multi-exposure coverage map, linearity audit, and empirical shadow noise scaling](../figures-en/ch08/ch08_real_kodiak_hdr_bracket.png)

*Figure 8-4: Real `Pixel 11 Pro XL` (`kodiak`) 9-stop linear HDR bracket, multi-exposure coverage map, linearity audit, and empirical shadow noise scaling.*

![Motion-fallback ablation, real-RAW precision weighting, and color-ratio-preserving tone mapping](../figures-en/ch08/ch08_hdr_fusion_ghosting_tonemap.png)

*Figure 8-5: Motion-fallback ablation, real-RAW precision weighting, and color-ratio-preserving tone mapping.*

## Chapter Summary and Comprehension Check

A single exposure has a limited usable range, so HDR combines short exposures, which keep highlights, with long exposures, which lift shadows out of the noise. In the linear domain, dividing each valid sample by its exposure time puts all frames on a common scale so that they can be fused with nonnegative weights. Clipped samples must be excluded rather than rescaled, and locations with no valid sample must stay marked as missing. Multiple frames also add time: global alignment can register the background, but moving subjects need a consistency check and reference fallback to avoid ghosting. Linear radiance fusion and display-domain exposure fusion are different routes with different outputs and must be evaluated separately. Tone mapping then compresses the scene range for display: global curves preserve order, local operators risk halos, and per-channel mapping shifts color ratios.

After completing this chapter, answer the following without looking at the text:

1. At each location, is at least one frame reliable (unclipped and above the noise floor)?
2. Is the output an estimate of the scene signal or a display image, and which reference is it compared with?
3. Is background alignment enough to handle a moving person, and do fallback and missing data still appear in the results table?

## Homework

Undergraduates must complete H01–H06; graduate students should also complete H07–H08. Table 8-4 lists the homework problems.

*Table 8-4: Chapter 8 homework problems (H01–H06 core; H07–H08 research extensions).*

| Question | Problem |
|---|---|
| H01 | Distinguish scene, capture, and display dynamic range and the three types of processing; give an example of information that is still missing with two frames. |
| H02 | For 2/8 ms, A=0.1/0.4 and B=0.4/1.0 (long frame saturated), find the valid relative signals and equal-weight fusion; explain the fully saturated state. |
| H03 | Calculate T at 0.25/1/4 and the differences between the two segments; explain why it cannot recover clipped information. |
| H04 | Explain why background alignment can still produce ghosts, and why gain, light source, and color changes affect exposure ratios. |
| H05 | Give two causes each for double edges, highlight color casts, and local halos, and design checks that can distinguish them. |
| H06 | Freeze the reference time, domain, weights, fallback, mapping, ROI, development/validation sets, and buffers for static/motion groups. |
| H07 | Compare equal weights and precision weights given a variance model, then independently vary alignment error; report the conditions under which the result holds. |
| H08 | Evaluate deghosting and reference fallback by region; report static-scene gains, motion error, and resources. Use real motion labels only for scoring. |

## Lab L08: Complementary Exposures, Fusion, and Motion Failures

**Companion code & dataset:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 8: [`hdr.py`](../companion/chapter_08/hdr.py) (linear radiance fusion, invalid-sample masks, and reference fallback), [`registration.py`](../companion/chapter_08/registration.py) (`estimate`, `remap`), [`motion.py`](../companion/chapter_08/motion.py) (bidirectional and tile motion confidence), [`capture_ch08.py`](../companion/chapter_08/capture_ch08.py) (Android Camera2 9-stop HDR bracket capture), [`analyze_ch08.py`](../companion/chapter_08/analyze_ch08.py) (real-RAW HDR fusion, tone mapping, and Figures 8-4/8-5), and [`run_lab_l08.py`](../companion/chapter_08/run_lab_l08.py) (end-to-end offline verification). Full 14-frame `Pixel 11 Pro XL` (`kodiak`) dataset (`198.0 MB`): [Google Drive `ch08_kodiak`](https://drive.google.com/drive/folders/1-OqkNhPv6DWDDrbpSWFew2EM9qbQUF_t).

### L08.1 Inputs and Fixed Protocol

The complete L08 companion implementation lives in [`english/companion/chapter_08/`](../companion/README.md); students implement and verify the assigned fusion/registration interface below. Input version `CH08-L08-V1`, 24×40 linear RGB, time 2/8 ms, total gain 1, black level 0, upper limit 1. Development seed 8 and validation seed 108 each include static scenes, global translation, and local motion. The target is the first frame; the center times of the second frame are separated by 12 ms. Generated scenes include dark regions, texture, a person-shaped block, and highlights, as well as small patches that are below the lower limit in both frames and saturated in both. Additive independent Gaussian noise with σ=0.006 is applied in the response domain, followed by clipping; this differs from the conditions of the noiseless hand calculations above.

The fixed validity condition is that all three channels lie within (0.02, 0.99); the motion threshold is 0.025/ms, and L0=0.05/ms. This is a runnable initial classroom configuration, not one optimized on real data. If students calibrate the threshold, they should first run the development inputs and seal the configuration before opening the validation results. The baseline does not solve for an unknown JPEG camera response curve; real-device evaluation uses calibrated 12-bit linear RAW from `ch08_kodiak`.

### Assigned implementation and route correspondence

Implement [the student fusion interface](../companion/chapter_08/hdr.py): range/mask validation, normalization, inverse remapping, valid weights and motion/reference fallback. The short component demonstration uses two one-pixel RGB observations 0.1/0.4 at 2/8 ms: output 0.05/ms and count two. Replace the long observation with 1: retain only the valid short estimate. Replace both with 1: return invalid recovery while retaining a separately labeled display fallback. Implementations must not read truth motion labels or displacement.

The L08 classroom specification uses range `(0.02, 0.99)`, inconsistency `0.025/ms`, and a teaching power encoding `1/2.2`. The companion [`hdr.py`](../companion/chapter_08/hdr.py) module uses range `(0.005, 0.99)`, inconsistency `0.02/ms`, and fixed tone `L/(L+0.05)` followed by sRGB, passing original validity masks directly into [`registration.py`](../companion/chapter_08/registration.py). These routes are separate protocol versions, and their metric numbers must not share one unlabeled table.

For the assigned `hdr.py` route, compare radiance against generated truth and encoded display against that same truth after the identical tone/encoding. Freeze the crop/valid comparison conditions across methods; report valid fraction and full fallback error as well. For transfer, add local motion or an all-invalid bracket, retaining counts, rejection reasons and invalid recovery. Unknown response solving, multiscale exposure fusion and local tone methods remain conceptual extensions.

### L08.2 Three-hour procedure

1. Protocol and predictions, 20 minutes: Draw valid coverage, calculate A/B by hand, and record the target time and the two output domains.
2. Static baselines, 40 minutes: Run single-frame, direct valid fusion, aligned fusion, and display fusion; inspect the exposure-count map.
3. Alignment and motion, 45 minutes: Check the displacement sign, compare estimated displacement with the reference file, then inspect person residuals and fallback.
4. Evaluation and ablation, 45 minutes: Keep the input and display unchanged, modifying only alignment or fallback; read the full table across five regions and validate on real `ch08_kodiak` linear RAW.
5. Report, 30 minutes: Provide coverage, errors, failures, same-display clipping, and the capture/processing definitions.

```sh
# 1. Run end-to-end offline Lab L08 checks (Worked Examples 8-1..8-10, T09 motion fallback, & real kodiak HDR coverage):
PYTHONPATH=english python3 -m companion.chapter_08.run_lab_l08 --data english/data/captures/ch08_kodiak --output /tmp/ch08-l08

# 2. Run standalone HDR fusion, registration & tile-motion modules:
PYTHONPATH=english python3 -m companion.chapter_08.hdr --output /tmp/ch08-hdr
PYTHONPATH=english python3 -m companion.chapter_08.motion --output /tmp/ch08-motion

# 3. Optional live Android Camera2 9-stop HDR capture & full analysis:
PYTHONPATH=english python3 -m companion.chapter_08.capture_ch08 --serial <DEVICE_SERIAL> --out english/data/captures/ch08_live
PYTHONPATH=english python3 -m companion.chapter_08.analyze_ch08 --data english/data/captures/ch08_live --figures english/figures-en/ch08
```

The companion scripts write `hdr.json`, `registration.json`, `motion.json`, `ch08-bracket-coverage.csv`, `ch08_summary.json`, `CH08_REPORT.md`, and Figures 8-4 and 8-5. Metrics are always computed on floating-point linear radiance and never recalculated from eight-bit display copies.

### L08.3 Checks and submission

After running, check three things: at static A-type locations, normalization is consistent; at locations where the short frame is valid and the long frame is saturated, the latter does not pull the result down; when person regions fall back, the valid exposure count decreases or the recovery flag becomes false. If you inspect only valid MSE, add coverage and full-output error. The error column for display fusion must always state the encoding domain; do not calculate a common mean with the relative-signal column.

Submit 2–3 pages of Markdown, an exposure/time table, commands and configuration, at least three sets of baselines, validity maps, a region-wise table, one ablation, and one failure. Grading: problem 15%, method 25%, reproducibility 20%, evaluation 25%, failures and limitations 15%. Complete real-device tables and reproduction logs are archived in [`CH08_REPORT.md`](../data/captures/ch08_kodiak/CH08_REPORT.md) and [Google Drive `ch08_kodiak`](https://drive.google.com/drive/folders/1-OqkNhPv6DWDDrbpSWFew2EM9qbQUF_t).

## Project Starting Point and Key Terms

Deliver an exposure–time–fusion–display card to P02, specifying valid coverage, response ratio, reference time, alignment, weights, fallback, mapping, and buffers. Research extensions can include an unknown response, precision weighting, local motion, or sensor HDR; first state the additional information and validation conditions for each.

Table 8-5 lists the key terms and abbreviations introduced in this chapter.

*Table 8-5: Key terms and abbreviations in Chapter 8.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| HDR | High dynamic range | A scene or image whose range exceeds what one exposure can capture reliably |
| Exposure bracket | — | A set of frames captured with different exposure times |
| Response linearization | — | Making amplitudes comparable according to a specified response model |
| Exposure normalization | — | Dividing a valid linear sample by its exposure time to obtain a relative scene signal |
| Valid mask | — | Marks samples that are neither clipped nor below the reliable lower threshold |
| Radiance (linear) fusion | — | Weighted combination of normalized valid samples into one relative scene signal (Equation (8-2)) |
| Exposure fusion | — | Combining exposure images directly in a specified display domain |
| Tone mapping | — | Mapping scene amplitudes to the target display range |
| Halo | — | Bright or dark band near strong edges caused by local tone mapping |
| Ghosting | — | Structures from different capture times appearing together in the output |
| Reference fallback | — | Using the reference frame's samples where frames disagree, accepting the lost gain |

## References and Further Reading

[R08-1] Debevec, Malik, *Recovering High Dynamic Range Radiance Maps from Photographs*, SIGGRAPH 1997. An introduction to response recovery and relative scale.

[R08-2] Mertens, Kautz, Van Reeth, *Exposure Fusion*, Pacific Graphics 2007. For distinguishing exposure fusion from building HDR first and then mapping.

[R08-3] Reinhard, Stark, Shirley, Ferwerda, *Photographic Tone Reproduction for Digital Images*, 2002. An introduction to global compression and local adaptation.

This book does not reproduce proprietary figures or code from these papers. See the [Companion Code Index](../companion/README.md), the [Chapter 8 Real-Device HDR Report](../data/captures/ch08_kodiak/CH08_REPORT.md), and the [Chapter 8 Google Drive Dataset Archive (`ch08_kodiak`)](https://drive.google.com/drive/folders/1-OqkNhPv6DWDDrbpSWFew2EM9qbQUF_t) for complete reproduction logs and raw captures.
