# Chapter 05: Auto Exposure and Dynamic Scenes

When a subject by the window is too dark, how can you increase brightness without introducing severe blur or highlight clipping? Chapter 2 explained the relationship between exposure time, gain, and noise, while Chapter 4 explained that a command does not immediately become an effective observation. This chapter connects the two in an auto exposure (AE) feedback loop: obtain statistics for a specified region from one frame, compare them with a fixed target, propose a time-and-gain combination, wait for it to actually take effect, and then evaluate the next frame. The goal is not merely to make a mean value larger; it also includes motion, highlights, frame duration, and explicit decisions when these conditions cannot all be satisfied at once.

**Learning objectives**

1. Build a metering–target–exposure update loop with the data domain and ROI specified, and distinguish measurements, requests, and actual settings.
2. Select time-and-gain combinations under motion, gain, and highlight constraints, and explain the different noise, blur, and saturation consequences of equal brightness.
3. For a fixed step input, evaluate error, first hit, consecutive confirmation, sustained convergence, overshoot, and clipping; diagnose delay and metering confounds.

Allow 60–90 minutes of reading, 90 minutes of discussion and approximately 2 hours for the core lab; the delayed/periodic extension adds about 1 hour. Core students implement one controller, constrained allocation and an infeasible transfer case; periodic illumination and request-baseline diagnosis are advanced. Prerequisites are exposure and noise from Chapter 2, data domains from Chapter 3, frame correspondence from Chapter 4, and basic ratios and logarithms. All parameters are teaching models, not device exposure calibration. The basic setup fixes the target, focus, color processing, and aperture; joint 3A, flash, and full HDR are not required in this chapter.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_05/`](../companion/chapter_05/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_05)) — core modules [`ae_control.py`](../companion/chapter_05/ae_control.py); lab runner [`run_lab_l05.py`](../companion/chapter_05/run_lab_l05.py); device capture and analysis [`analyze_ch05.py`](../companion/chapter_05/analyze_ch05.py) and [`capture_ch05.py`](../companion/chapter_05/capture_ch05.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch05_p26/`](../data/captures/ch05_p26/) — lightweight summaries, CSVs, and metadata from the Qualcomm `p26` reference phone; read the [Chapter 5 real-device report](../data/captures/ch05_p26/CH05_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 5 dataset folder (`ch05_p26`)](https://drive.google.com/drive/folders/1UESlbp69Vu2x3IhFnJrfUAXo8jBtQa4u) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 5.1 Brightness Statistics and Metering Regions

### 5.1.1 Statistical Domain and Fixed Processing

The controller first needs to know exactly what Y is. Linear statistics after sensor black-level subtraction, brightness after a fixed color transform, encoded RGB means, and the preview Y plane have different scales and processing relationships. Only under specified linear-domain, unsaturated, and fixed-processing conditions can a brightness ratio be used directly to infer the exposure product. Substituting a JPEG mean into a linear formula may cause the controller to keep correcting in the wrong scale.

The basic input in this chapter is a single-channel synthetic scene signal, with a fixed normalized scale and range limits. If an image-based route extracts brightness from RGB, it must also record the RGB primaries, white point, linear/encoded state, and statistical weights. The controller reads the value provided by the interface; it does not automatically detect whether the value has already undergone local tone mapping or the previous frame's gain.

**Worked example 5-1: Different display results from the same multiplication.** A linear value increases from 0.10 to 0.20, a twofold increase; under the sRGB encoding of Chapter 3, it changes from approximately 0.3492 to 0.4845, a ratio of about 1.387. If one mistakenly assumes the encoded value must also be doubled, the resulting exposure correction will be too large. The piecewise encoding convention from ICC is used here [2]; changes in display values and changes in captured quantities are explained separately.

Apply the same piecewise encoder to both values: 1.055×x^(1/2.4)−0.055 above the toe. The encoded ratio is not the physical exposure ratio. Transfer: decode a preview value before using its ratio, and state whether local tone mapping makes that inversion unavailable.

In class, you can first provide a value card for a fixed scene, listing the original black-subtracted values, linear color output, and encoded preview values separately. Ask students to circle the column actually read by the controller and then write down the assumptions relating that column to the exposure product. This makes it possible to determine whether the control statistic supports ratio-based inference, even if the final visual brightness of all three images is similar. If a device provides only preview statistics, the experiment can still study its feedback trajectory, but the target and response must be redefined in that domain.

When comparing metering values across devices, the normalization denominator must also be consistent. Dividing by the sensor white level, by the maximum value in a particular frame, and by a fixed encoded upper limit are three different operations. Per-frame maximum normalization may erase real illumination increases: if all pixels increase twofold, both the numerator and denominator also increase twofold, leaving the statistic unchanged. The controller therefore cannot see the input step it needs to respond to. A fixed scale is not only convenient for plotting; it is also necessary for preserving the causal relationship.

### 5.1.2 Full-Frame, Subject, and Weighted ROIs

The metering region expresses the objective. A full-frame average answers, “What is the average code value over the entire valid region?” A face average answers, “How bright is the subject region?” These need not produce the same exposure recommendation. When the area outside the window is large and bright, the full-frame average may already meet its target while the face remains very dark; increasing the subject brightness may, in turn, increase clipping outside the window.

For fixed weights w and a valid sample set Ω, this chapter uses the weighted mean (Equation (5-1)):

$$
Y=\frac{\sum_{i\in\Omega}w_i x_i}{\sum_{i\in\Omega}w_i}\tag{5-1}
$$

Weights are nonnegative, and the total valid weight must be greater than zero. If there are no valid samples, return a missing value and the reason; do not treat missing data as Y=0. Freeze the ROI and weights before the comparison; do not change the region on the fly just because a particular result looks better.

**Worked example 5-2: Full-frame target met, subject target not met.** The face occupies half the frame, with a linear mean of 0.10; the area outside the window occupies the other half, with a mean of 0.70. The full-frame mean is 0.40. If the target is also 0.40, full-frame metering does not call for increased exposure, whereas subject metering calls for a fourfold increase. This difference comes from the choice of task, not from either statistic being “incorrect.” The highlight evaluation region must also be retained separately.

Full mean is (0.10+0.70)/2 = 0.40, while subject mean is 0.10. A subject-driven ×4 exposure would send the background mean to 2.8 before clipping. Transfer: retain a highlight evaluation region even when it has zero control weight.

Metering ROIs and evaluation ROIs should be recorded separately. If control uses only the face, the area outside the window remains an evaluation region for costs; ignoring background statistics does not make background saturation disappear. When tracking a subject, the region version for each frame must also be recorded so that all mean changes caused by region movement are not interpreted as illumination steps.

### 5.1.3 Mean, Percentiles, and Saturation Ratio

Means are easy to compute, but a small number of highlights, black borders, and anomalous samples can all change them. Percentiles describe positions in the sorted data, so the percentile definition and interpolation method must be fixed. They are not a universal replacement either: if an illumination step is accompanied by a change in area, a particular percentile may suddenly switch from describing the subject to describing the background.

The saturation ratio describes the proportion of samples that reach the input limit; saturation during original capture and clipping in subsequent tone mapping are different events. The mean of the unsaturated subset, obtained by excluding saturated points, is based on a sample composition that changes with exposure, so it cannot continue to be treated as strictly proportional to exposure without qualification. In this chapter, L05 retains the clipped mean of all four subject samples while also reporting clipping; once the subject clips, it refuses to treat that statistic as a reliable linear update observation.

**Worked example 5-3: Clipping distorts the ratio relationship.** The mean of the original linear array [0.2, 0.8] is 0.5; doubling the exposure gives [0.4, 1.6], which becomes [0.4, 1] after range limiting, with a mean of only 0.7, not 1. Using only 0.7/0.5 to estimate the exposure change treats the lost highlight magnitude as a smaller increase in capture.

When updating based on percentiles, also ask whether the selected pixels have always belonged to the same object. For example, if a fixed region contains nine dark points and one bright point, the median primarily describes the dark object; if the bright object occupies six points, the median suddenly describes a different object. Exposure has not changed, but the statistic has, and the controller may still act. In this situation, first inspect the sample distribution and region composition; simply adjusting the feedback coefficient is not enough. For face tracking, a fixed background region can also be saved as a control for input changes.

The denominator for the saturation ratio must also be fixed. Using all valid sensor samples as the denominator and using only points that are not yet saturated produce completely different values; the latter can even make the excluded highlights disappear from the record. Reports should list the total sample count, the valid statistic count, and the number of original out-of-range values, and specify whether values at the boundary are counted when they reach the limit or only when they strictly exceed it. The generator in this chapter retains unclipped values and labels synthetic clipping when values reach or exceed the limit; if a device cannot provide these values, use the saturation definition observable through its interface instead.

### 5.1.4 Statistical Input Contract

Table 5-1 lists the fields that every metering and control record should contain.

*Table 5-1: Metering and control recording contract. Device observations should additionally specify actual units, time source, and capabilities.*

| Field | Basic convention | Consequence of absence or change |
|---|---|---|
| Data domain and scale | Fixed normalized linear input | Ratio-based updates may fail |
| ROI / weights | Four subject samples, equal weights | Target or observed object changes |
| Black level and upper limit | Offset removed, upper limit 1 | Incorrect dark-region ratios and saturation masks |
| Time and gain | Actual values for this frame, in ms and relative gain | A request cannot substitute for the actual setting |
| Frame and request association | Frame number, applied request number, frame of effect | Delay may produce incorrect feedback |
| Processing and display | Focus, color, and output mapping fixed | Processing changes may be mistaken for illumination |

**Classroom exercise E01: Choose a statistic.** Using Worked example 5-2, calculate the full-frame and subject means. If the target in both cases is 0.40, propose the exposure ratio for each and explain where clipping outside the window should be evaluated; name one region that “metering does not use but evaluation must still examine.”

## 5.2 Exposure Time, Gain, and Aperture Conditions

### 5.2.1 Linear Unsaturated Exposure Relationship

With aperture and illumination fixed, represent the relationship using relative scene signal L, exposure time t, and gain g at a specified point (Equation (5-2)):

$$
Y=Ltg,\qquad E=tg\tag{5-2}
$$

The unit of L in this chapter is normalized signal/ms, t is in ms, and g is dimensionless. E has units of ms because of t and is an exposure product for convenient comparison; it does not represent the number of photoelectrons. This equation ignores offset, noise, saturation, and processing changes; a real system must verify the applicable range for the statistic in question.

If illumination on the same object changes during a single exposure, t multiplied by a fixed L is no longer accurate; instead, integrate the light over the exposure window. A rolling shutter also gives each row a different window. Deriving the relationship under stable illumination first, then introducing these factors separately, makes it possible to determine which assumption has been violated.

### 5.2.2 Time, Analog Gain, and Digital Gain

Increasing exposure time allows more photons to be captured from a stable scene, but motion during the exposure is also more likely to accumulate. Analog gain changes the ratio of code values to charge/voltage and, under ADC range constraints, changes the corresponding input saturation point; digital gain amplifies values in samples that have already been captured and does not increase the number of captured photons. Combining these actions into one product is a simplification for brightness control, not an indication that their physical costs are the same.

**Worked example 5-4: Different ways to achieve twice the brightness.** The current t=4 ms and g=1, giving a required product of 8 ms. One option is 8 ms and 1; another is 4 ms and 2; a third is 6 ms and 4/3. Provided the model holds, all three predict the same statistical brightness, but motion, read noise, and ADC headroom differ. If the motion limit is 6 ms, the first option is unusable, while the other two may still be feasible.

All products are 8 ms, but at 500 pixels/second the predicted blur lengths are 4, 2 and 3 pixels. The first violates a three-pixel task. Transfer: rank the remaining settings only after stating gain/noise assumptions.

The noise model in Chapter 2 provides an explanation: a longer time may increase the number of photoelectrons and the SNR under shot-noise limitation; pure downstream amplification amplifies both signal and noise, so an increase in brightness cannot be interpreted as necessarily improving SNR. A real gain setting may also be accompanied by a change in readout mode, so this minimal model cannot be used to guess the noise curve of an unmeasured device.

To understand the cost of gain, one can draw the signal chain: incident photons, electron accumulation, readout, analog amplification, quantization, digital amplification, and output. Place the same twofold multiplication at each of these positions in turn, and ask whether the noise before it is amplified too and whether a downstream limit is reached earlier. Students do not need to know a particular chip’s internal implementation to explain why the final mean alone is insufficient to judge the quality of an exposure scheme. Device experiments must mark on this chain both the positions that are known and those that remain unknown.

“Brighter and more visibly noisy” also does not directly prove that gain caused all of the increase in noise. Changes in display mapping, lifted shadows, shortened exposure, and switched denoising strategies can all affect what is observed. To distinguish these possibilities, first fix the display and compare gain settings for the same scene and the same exposure time; then fix gain and compare time settings. Change only one factor at a time, and record the linear mean and variance. If the interface cannot control each setting independently, limit the conclusion to the combined effect of that set of settings.

### 5.2.3 ISO and Teaching Gain

ISO is a sensitivity designation in an interface or imaging system, not a complete description of all internal gain stages. Analog gain, digital gain, post-RAW amplification, and color-channel gain may each be present; directly equating “doubling ISO” with a known electron/DN ratio requires calibration evidence.

In this chapter, L05 explicitly treats g as a relative gain before the teaching ADC; output clipping indicates only that the composite normalized code value is out of range. It does not establish a model of real full-well capacity, readout mode, or analog/digital switching, and therefore does not make claims about real ISO performance based on the runtime results. To extend the physical model, add independent limits for electron count, conversion gain, full well, and the ADC.

### 5.2.4 Aperture and Motion Costs

With a fixed aperture, exposure allocation is mainly between time and gain; a variable aperture adds another control, but also changes depth of field and diffraction conditions. Chapter 2 has already discussed the light-gathering and geometric effects of aperture. This chapter does not assume that all phones provide a variable aperture, nor does it treat aperture as a brightness control without costs.

Given an image velocity of v pixels/second and an allowed blur of b pixels, t≤b/v can be used as an upper bound on motion-limited exposure time. It ignores complex motion, optical image stabilization, and changes in subject depth; it is used only to express a task constraint as an executable condition. Without a reliable motion estimate, using a conservative upper limit also incurs a cost in gain or brightness.

**Worked example 5-5: Motion constraint.** The target edge moves at 500 pixels/second, and an allowable blur of 3 pixels gives a time limit of 3/500 seconds, or 6 ms. Increasing gain cannot eliminate blur already formed during exposure. If illumination is insufficient, the conflict among noise, brightness, and motion requirements must be recorded.

## 5.3 Targets, Constraints, and Exposure Selection

### 5.3.1 Fixed Targets and Scene Targets

An AE target specifies what value the statistic should approach; it cannot be replaced by simply saying “correct exposure.” The brightness target depends on scene content, output intent, the subject, and highlight protection. The basic experiment fixes the target at 0.40 so that the algorithm comparison changes only the update rule; if both controllers also change the target, it is difficult to explain which factor caused the difference in trajectories.

Real targets may vary with the task, but the rules for varying them must also be documented. For example, portrait photography may assign greater weight to the subject; night scenes may preserve a darker appearance; detection tasks may prioritize avoiding motion blur. These are task strategies, and final brightness rankings produced using different targets cannot be used to rank control algorithms.

The target should also specify the time period for which it applies. If the same target is used before and after a step change, the brightness jump is attributed to the input; if the target itself changes at frame eight, this must be listed as a separate target event. If automatic scene recognition continually switches between night and normal modes, the target pursued by the controller may also be changing. Plotting only the output mean omits this. The minimal trajectory should place the target curve, measurement curve, and actual exposure curve on the same frame axis, and check which one changes first.

A target band may also fit the task better than a single point, but its definition should be given before looking at the results. If the subject mean is allowed to fall within an interval, the current setting can be held once it enters that interval, reducing unnecessary fine adjustments; when it leaves the interval, the same rule is applied. An interval is not a reason to tolerate errors after the fact; it represents a task requirement specified in advance. This chapter retains a single-point target and fixed percentage tolerance so that the two controllers use the same criterion for first entry and sustained confirmation.

### 5.3.2 Time Priority and Gain Allocation

The teaching time-priority strategy first sets gain to its minimum value, 1, then increases time within the allowed range, and uses gain only after the time limit is exceeded. The minimum time is 1 ms, the maximum time is 6 ms, the gain range is [1, 4], and the feasible product range is [1, 24] ms. Allocation first constrains the product, then decomposes it with time priority.

**Worked example 5-6: Feasible and infeasible cases.** The required target is E=8 ms; with an upper limit of 6 ms, t=6 and g=4/3. If g≤1.2 is additionally imposed, the maximum product is 7.2 ms, which reaches only 90% of the required value, leaving a relative error of −10%. Reaching the command limit does not mean the target has been met, and requesting more than the limit will not somehow produce more usable exposure.

Required product is 4×2 = 8 ms. Time priority reaches (6, 4/3); gain cap 1.2 permits at most 7.2 ms. The closest brightness is 7.2/8 = 90% of target, so residual is −10%. Transfer: can a faster controller remove an empty feasible intersection?

A different allocation order can be used if the priority is to shorten motion time. Keep the target and input the same for comparisons, and additionally report the cost in time, noise, or gain. Identical product trajectories do not guarantee identical real image quality; quantities that the basic model cannot evaluate should be listed as unmodeled.

### 5.3.3 Motion and Highlight Constraints

The time limit is set by motion or frame-budget constraints, the gain limit by the range or task strategy, and highlight protection may also limit the product. For a known, unsaturated highlight signal Lh, requiring its value not to exceed H means the product must satisfy E≤H/Lh. When the highlight is already saturated, its original magnitude is unknown, so the clipped 1 cannot be used directly as the true Lh to derive a safe upper limit.

**Worked example 5-7: The subject and the view outside the window cannot both meet their targets.** The subject has L=0.05/ms, the target is 0.40, and the required E=8 ms; the highlight has Lh=0.5/ms, the limit is 0.98, and the requirement is E≤1.96 ms. The two have no overlap: protecting the highlight means the subject can reach at most 0.098, and cannot reach 0.40. Report the conflict, choose a priority target, or change the capture plan, rather than hiding it with more aggressive control parameters.

The subject requires E = 0.40/0.05 = 8; the highlight allows E ≤ 0.98/0.5 = 1.96. At that bound subject brightness is 0.098, a −75.5% target error. Transfer: distinguish this single-value example from L05, whose maximum spatial coefficient 1.2 tightens the bound further.

The highlight-protection extension in L05 uses an unclipped upper bound for the highlight provided by the generator; this is a known condition for teaching. It cannot be claimed that real applications accurately recover this value from a saturated image. Single-frame tone compression can change how existing values are represented, but cannot recover highlight distinctions already lost by the ADC.

Check the intersection of the constraints before discussing the update speed. Motion imposes a time limit, highlights impose a product limit, and gain settings impose a feasible grid; real devices may also accept only discrete time and gain settings. A continuous solution lying within the feasible interval does not guarantee an exact combination of settings exists. An extended experiment can list the allowed settings, rank first by minimum target error, and use shorter time or lower gain as a predeclared tie-break rule. Setting quantization error should be reported separately from error caused by illumination changes.

Highlight priority also requires specifying what to protect. A specular reflection, important text outside a window, and an irrelevant lamp may have different values for the task. If only the brightest point is allowed to avoid clipping, one irrelevant lamp may keep the subject too dark for a long time. Changing the protected region is a form of target design and should be kept separate from the controller comparison. The known highlight upper bound in the basic setup is suitable for verifying constraint enforcement; for real captures, first distinguish regions that need to be preserved from occasional outliers, then discuss measurement uncertainty.

### 5.3.4 Infeasible Cases and Fallbacks

When constraints are infeasible, the output should include the actual settings, unmet error, triggered limit, and fallback. Possible responses include holding time at its limit and increasing gain within its constraints, lowering the task target, accepting highlight loss, or indicating that multiple exposures/frames are needed. These fallbacks change the target or capture conditions in different ways and must not be conflated as success by the same algorithm.

Insufficient observation and insufficient constraints must also be distinguished. In a black scene, Y=0 provides no valid brightness for ratio estimation; ε can only prevent division by zero and cannot prove that the exposure product should increase without limit. The basic program keeps the actual settings and marks `valid=False`; if a separate active probing strategy is used, its measurement budget and stopping rule should be specified, and not every arrival at maximum exposure should be called convergence.

## 5.4 Feedback, Delay, and Convergence

### 5.4.1 Brightness-Ratio Update

For valid, linear, unsaturated observations, the direct proportional update is given by Equation (5-3):

$$
E_{\mathrm{new}}=E_{\mathrm{actual}}\frac{Y_{\mathrm{target}}}{\max(Y,\varepsilon)}\tag{5-3}
$$

The baseline in the equation must be the actual exposure that produced Y. Under stable illumination and an exact model, one correction can propose the target product; whether the next frame reaches it also depends on when the command takes effect, the constraints, and changes in illumination. If Y is near zero or the subject is clipped, first enter the invalid-observation branch; do not blindly use the formula. Figure 5-1 shows the AE feedback loop used in this chapter.

```mermaid
flowchart LR
    I["Image and actual exposure"] --> S["Fixed ROI statistics and clipping check"]
    S --> U["Target ratio or log smoothing"]
    U --> C["Product constraint and time/gain allocation"]
    C --> Q["Request queue and effect frame"]
    Q --> A["Next valid capture"]
    A --> I
    T["Target, motion, highlights, and range"] -.-> C
    T -.-> U
```

*Figure 5-1: Teaching AE feedback loop. The request queue and actual settings are separate records.*

The proportional method can be understood as first estimating the current scene coefficient: divide this frame’s brightness by this frame’s actual product to obtain the scene signal in the linear model; then divide the target by this coefficient to find the required product. Expanding this step makes it clear why using the latest request as the denominator is wrong. A request has not yet produced an image and cannot help explain the current sample. If illumination changes during exposure, the estimate is for the average signal over that window, and is no guarantee of the illumination in the next frame.

When the observation is invalid, the controller still needs to output a complete record. The record includes the held settings, reason, number of valid samples, and condition for the next check. Holding does not mean that the judgment has stabilized; it only means there is insufficient evidence to apply the current proportional rule. Actively increasing exposure to search for a signal is a different strategy, which requires specified probe limits, number of attempts, and saturation protection; inserting a tiny number into the denominator cannot masquerade as such a strategy. The failure on the black scene in this chapter is used to check whether students mistake numerical computability for sufficient information.

### 5.4.2 Log-Domain Smoothing

Define dimensionless log exposure z=log₂((t/tref)g) using reference time tref; the product ratio then becomes an addition. The update with fixed smoothing coefficient β is given by Equation (5-4):

$$
z_{\mathrm{new}}=z_{\mathrm{actual}}+\beta\log_2\!\left(\frac{Y_{\mathrm{target}}}{Y}\right),\quad 0<\beta\le1\tag{5-4}
$$

β=1 gives a direct update, while β=0.5 corrects half the log error each time. Both groups share the target, samples, constraints, and allocation; do not let the smoothing group use longer exposure or automatic tone adjustment. Smoothing reduces the size of each individual action, but may result in a longer adaptation time and does not automatically improve control quality in every scene.

**Worked example 5-8: Geometric midpoint.** The current E=4 ms, target product 16 ms, and β=0.5 give Enew=4×√4=8 ms, the midpoint in the log domain; the linear average is 10 ms. The smoothing domain must be specified to reproduce the same-named “half-step update.”

Log₂(16/4) = 2 stops; correcting half gives one stop, so 4×2 = 8 ms. The arithmetic mean 10 changes the recurrence. Transfer: after another valid sample from the same stable scene, compute the next geometric step rather than averaging commands from different frames.

### 5.4.3 Command Delay and Effective Settings

In L05, frame numbering starts at 0. A command issued after measurement on frame k takes effect at k+1 with zero additional delay; with an additional delay of two frames, it takes effect at k+3, while k+1 and k+2 still use the old settings. Save the request ID, planned application frame, request ID applied on the current frame, and actual time/gain for every frame.

*Table 5-2: Local timeline for a direct update in a one-step dark-to-dark transition. A repeated recommendation is based on the old actual setting; it is not a reason to double it again.*

| Measurement frame | Current actual E | Measured Y this time | E issued | Application frame with two-frame delay |
|---|---|---|---|---|
| 8 | 8 | 0.20 | 16 | 11 |
| 9 | 8 | 0.20 | 16 | 12 |
| 10 | 8 | 0.20 | 16 | 13 |
| 11 | 16 | 0.40 | 16 | 14 |

**Worked example 5-9: Error from using the requested value as the baseline.** If frame 9 substitutes the most recently requested 16 for the actual 8, then multiplies by Ytarget/Y=2, it proposes 32; frame 10 may then propose 64. Multiplying an old statistic by a new command creates a growth demand that does not actually exist. L05's `--request-base` is explicitly presented as an error diagnosis, not as a second correct controller.

On frames 8–10 the actual product is 8, so Y/actual = 0.20/8 = 0.025/ms and every correct direct request is 16. Using requested 16 gives a false scene estimate 0.0125/ms and asks for 32. Transfer: annotate the request ID that produced each measurement before applying the update.

Delay does not necessarily cause oscillation. For the fixed linear input in this chapter, using actual exposure as the baseline cancels out the scale of a stable scene, so a direct update may only require waiting a few more frames. If oscillation is observed, check for input changes, baseline mismatch, clipping, or other control factors; do not treat “delay” as the sole cause of all fluctuations.

Old commands in the queue may also continue to take effect after a new scene appears. If illumination changes abruptly on frame eight, a command proposed on frame seven based on the old illumination may not yet have been executed; the new recommendation on frame eight is then queued behind it. When the trajectory has several turns, first connect each command's source frame to its application frame and check whether the turns simply reflect the queue being executed in order. Canceling old requests, waiting for stabilization before updating, and continuing to update frame by frame are different control rules; each requires saving its own command lifecycle, and cannot be represented by merely changing the curve label.

Offline replay must also preserve the meaning of the frame axis. Using valid frame numbers as the axis allows comparison of the number of updates, while sensor time is needed to compare actual adaptation time; when frames are dropped, the two are no longer equivalent. Callback arrival time also includes buffering and scheduling and cannot be directly treated as the exposure time. The basic program advances at a fixed interval per frame and has no dropped frames, so it reports only frame-based metrics. When porting to a device, add a valid time source and distinguish capture wait time from processing time.

The exact L05 order is: apply the newest due request; choose this frame's scene signal; integrate illumination over actual exposure; form and clip subject/background samples; validate the subject statistic; compute Erequest = Eactual×(target/Y)^β; constrain and allocate; enqueue for frame k+delay+1. Invalid observations use Eactual without a ratio. The queue continues through a scene change, so requests based on the previous scene can still arrive. This ordering is part of the model, not a timing measurement of a camera.

### 5.4.4 Error, Overshoot, and Sustained Convergence

Relative error is given by Equation (5-5):

$$
e_k=\frac{Y_k-Y_{\mathrm{target}}}{Y_{\mathrm{target}}}\tag{5-5}
$$

The target must be greater than zero. The tolerance in this chapter is |e|≤0.05, inclusive of the boundary; confirmation requires three consecutive frames. The first entry, the start of the three-frame window, and the confirmation frame are three distinct records. If the value later leaves the tolerance after confirmation, the fact that it was once confirmed remains a historical event; one cannot claim that it has remained stable ever since.

*Table 5-3: L05 metric definitions. The initial high value after illumination brightens is also counted as a positive deviation; it is not attributed entirely to additional overshoot caused by the controller.*

| Metric | Frozen definition |
|---|---|
| First entry | First frame after the step that satisfies the tolerance |
| Window start / confirmation frame | First / third frame of the earliest three consecutive frames |
| Sustained to the end | From some frame through the final frame, all within tolerance, for at least three frames |
| End-segment error | Mean relative error over the last five frames |
| Positive relative overshoot | After the step, max(0, max(e)) |
| Clipping cost | Proportion counted by sample number separately for subject and background |

**Worked example 5-10: First hit is not confirmation.** Target 0.40; the brightness values on frames 1—7 are [0.20, 0.32, 0.42, 0.39, 0.41, 0.40, 0.40]. Frame 3 is the first to enter the tolerance, frames 3—5 are within tolerance, and the confirmation frame is 5; the maximum positive relative overshoot is 5%. If the last three frames are used as required by the problem, their mean is 0.403333, with a relative error of approximately 0.8333%; this differs from L05's default last-five-frame definition, so the window must be stated.

**Classroom exercise E02: Exposure allocation.** Starting from 4 ms, g=1, find a combination for twice the brightness, then add t≤6 ms and g≤1.2 and assess feasibility separately.

**Classroom exercise E03: Sustained confirmation.** Recalculate Worked example 5-10; if frame 6 is changed to 0.35, distinguish between having once been confirmed and remaining within tolerance through the end.

**Classroom exercise E04: Delay correspondence.** For every frame in Table 5-2, fill in the actual request ID and explain why the latest command cannot be recursively doubled.

## 5.5 Flickering Light Sources, Motion, and High Dynamic Range Scenes

### 5.5.1 Periodic Illumination and Sampling Windows

The brightness of a light source may vary over time. Let L(u)=L₀[1+A sin(2πu/T+φ)] represent the signal using the teaching period T, amplitude A, and phase φ; exposure statistics use the window average (Equation (5-6)):

$$
\overline L(s,t)=\frac{1}{t}\int_s^{s+t}L(u)\,du\tag{5-6}
$$

Changing exposure time also changes the integration length; changing the frame start changes the phase. A frame that is darker does not necessarily mean that an AE command lowered exposure; it may simply have been captured at a light-source trough. Measuring the illumination waveform, recapturing with fixed exposure, and changing the starting phase are different checks for distinguishing changes in the input.

**Worked example 5-11: Average over a full period.** For a sinusoidal light with a period of 10 ms, when the exposure exactly covers 10 ms, the fluctuation term integrates to zero, yielding L₀ for any starting point; a window of 5 ms will generally still depend on phase. Here, the frequency is a specified light-source parameter, not an assumption that the grid frequency is the emission period of all LEDs. PWM, nonsinusoidal waveforms, and unstable drivers require separate models.

Periodic fluctuation checks should begin with the controller frozen. If frame means still vary with phase at fixed time and gain, then the input or sampling window contributes at least some of the fluctuation; this does not rule out the closed loop amplifying it as well. Then enable control while keeping the same light-source model, and compare actual exposure and error. What needs to be evaluated is their interaction, rather than combining fixed-exposure fluctuation and control overshoot into a single number. When changing the window length, preserve the light-source waveform and starting point; otherwise it is impossible to tell which change caused the fluctuation to decrease.

The average effect of integration over a period depends on phase. When an integer number of periods is covered, the ideal periodic component cancels; when the window deviates slightly from an integer multiple, the residual may still be substantial. Actual time quantization, light-source frequency drift, and the exposure limit constrain the available windows, so “choosing a whole-number period” is a conditional design note. For multiple lamps with different periods, a single window may also be unable to cover an integer number of periods for all of them. The basic extension provides only one known sinusoid, and the conclusion is limited to this input.

### 5.5.2 Rolling Shutter and Banding

The line-by-line start-time offsets of Chapter 2 mean that each row uses a different integration window. Some rows in the same frame may fall at a light-source peak and others at a trough, potentially producing banding; a similar whole-image average does not rule out banding. Evaluation should record not only the frame mean but also row profiles and their temporal relationship.

Anti-flicker settings do not automatically prove that the actual light-source period has been identified. The light source's modulation frequency, frame start, exposure length, and row-by-row time offsets all affect the result. The basic L05 simulates only the average over the same exposure window for each frame; it does not claim to generate actual rolling-shutter bands. The advanced group can add row start times while keeping all other parameters fixed.

### 5.5.3 Motion Constraints and Exposure Costs

Long exposure may suppress statistical fluctuations from a known period, but it may also violate the motion time limit. If 10 ms stabilizes the period average but the task permits only 6 ms, then one cannot choose both a full-period exposure and retain the original motion requirement. The light source, sampling timing, gain, or task tolerance can be changed; each choice changes the experimental conditions.

**Worked example 5-12: Conflict between flicker suppression and motion.** The light period is 10 ms and the allowable motion-blur time is 6 ms, so a full-period window is infeasible. Substituting 5 ms only guarantees the integration length for the specified model and does not eliminate fluctuations at arbitrary phases. The report must state the phase, window, and motion limit together; it is not enough to write “converges after anti-flicker is enabled.”

### 5.5.4 Backlighting and Single-Frame Information Limits

High dynamic range scenes contain both very dark and very bright regions, and a single-frame range may be insufficient. Meeting the subject target while increasing background clipping is a predictable cost; subjectively preferring a brighter face does not make it valid to call detail already lost in the background “recovered.”

Single-frame statistics, subsequent tone adjustment, and multi-exposure capture are different levels. Chapter 8 discusses complementary exposures, and Chapter 9 discusses multi-frame night scenes; this chapter only requires that unsatisfied requirements be recorded and that the reason for needing additional capture information next be explained, rather than merely changing the controller. For real captures without high-light ground truth, record the original upper limit and saturation mask; do not infer the unclipped magnitude from the displayed image.

**Classroom exercise E05: Causes of fluctuation.** For periodic fluctuation under fixed exposure, changing tracking ROI, and an error in the delayed-request baseline, propose one check for each. Change only one factor and explain what result could rule out a particular hypothesis.

## 5.6 Coordination with AF/AWB and Request/Result Verification

A backlighting case should preserve at least three kinds of evidence: whether subject statistics are within the target band, the clipping proportion of highlight samples, and whether actual time and gain have reached their limits. Submitting only a bright subject preview makes the cost invisible to the reader; submitting only the whole-image mean may conceal subject failure. Image comparisons can use same-coordinate crops of both regions, a consistent display mapping, and labels recorded before range limitation. Darkening the area outside the window on screen may change the appearance, but it does not undo clipping in the original capture.

Multiple exposures are not an unconditional solution either. They introduce motion between exposures, alignment, fusion, and additional capture time; new failure modes should be evaluated in later chapters. This chapter derives “the task or information source needs to change” from an empty intersection of constraints, rather than directly claiming that a particular fusion method will necessarily recover the scene. This provides motivation for subsequent learning while avoiding shifting requirements that the closed loop cannot satisfy into an unverified system guarantee.

### 5.6.1 Statistical Coupling and Isolation Conditions

AF changes details and regional content, AWB changes channel gains, and tone mapping changes statistical relationships. In L05, hold focus and color processing fixed while studying exposure. If brightness jumps after all three closed loops are enabled simultaneously, the AE state alone is not enough to explain it; the requests, actual values, and statistical domains of each control are needed.

Locking other controls does not mean that the entire processing pipeline is absolutely unchanged. For example, AE lock does not automatically disable local tone mapping, and AWB lock does not provide sensor spectral ground truth. An API switch cannot substitute for verifying the results. Metering and evaluation regions, as well as encoded and linear statistics, are still retained separately according to their contracts.

### 5.6.2 Frames, Requests, and Actual Results

Camera2 uses nanoseconds for `SENSOR_EXPOSURE_TIME` and ISO notation for `SENSOR_SENSITIVITY`; `SENSOR_FRAME_DURATION` describes the interval between sensor readouts. It must be recorded separately from exposure time and from measured differences between capture timestamps. Result metadata gives the values actually used for this frame; a request is only the desired value [3].

For a minimal manual observation, first verify capabilities and valid keys, then set `CONTROL_AE_MODE_OFF` in a supported mode and request exposure time and sensitivity; do not assume these manual requests take effect when AE is enabled. AE lock retains the current automatic result, but it does not mean that AE is disabled and any arbitrary new parameters are applied accurately. Verify specific modes and support ranges against the official interface and device results; this introductory textbook does not depend on newer priority modes.

### 5.6.3 Observation After Verifying Capabilities

Record the exposure/sensitivity ranges, available AE modes, and lock capability; then record the device, application version, camera ID, request identifier, result frame number, sensor timestamp, actual settings, AE state, and image timestamp. Mark fields that were not returned as missing; do not fill them in from the request as “measured” values. If clocks differ, first explain their time relationship.

The companion script [`capture_ch05.py`](../companion/chapter_05/capture_ch05.py) records requested and actual exposure, ISO, and frame duration for every frame of the real-device dataset (`ch05_p26`), including a manual exposure step that audits command-to-effect delay. An optional extension can hold the texture and subject fixed and separately observe dark-to-bright, bright-to-dark, and backlit conditions. The preview Y plane is not known linear data generated by this chapter’s model, so the teaching target 0.40 cannot be directly reused.

### 5.6.4 Connection to Subsequent Systems

When porting to a Qualcomm system, specific evidence is needed for the statistics source, gain path, control application timing, and resource budget. Ordinary application logs cannot identify all internal AE strategies, proprietary flash procedures, or analog/digital allocation; these access topics are continued in Chapter 15—Chapter 17.

This chapter delivers an interpretable protocol: what to measure, how to update, how to constrain, which frame to verify, and how to report when the target cannot be met. System extensions preserve this evidence chain, then add real noise, calibration, and joint control, rather than writing offline simulator parameters directly to a device.

**Worked example 5-13: Device example—AE Lock and Result Verification on R1.** In a Camera2 session on reference device R1 (a publicly sold retail phone on the Snapdragon 8 Gen 3 platform), enable AE and request a lock: AE lock retains the latest calculated AE settings. Because requests are in flight, wait for a result confirming the lock before copying its settings for manual use [3] [Public documentation]. The subsequent frame result metadata is returned paired with the request according to CaptureResult: let this frame’s `SENSOR_EXPOSURE_TIME` be 8 000 000 ns, `SENSOR_SENSITIVITY` be 100, and `SENSOR_FRAME_DURATION` be 33 333 333 ns [Teaching example values]. The reported sensor frame duration is 33 333 333 ns ≈ 33.3 ms, whereas exposure is only 8 ms; these fields describe different intervals. For twice the brightness, use this frame’s actual 8 ms as the baseline (as in Worked example 5-9): the linear model predicts 16 ms at unchanged gain. Applying that manual setting requires supported manual control and the appropriate AE mode; writing an exposure value while AE remains enabled and locked does not establish that it will take effect. Check the actual result. The values above are teaching examples; the actual usable exposure/sensitivity ranges and AE modes for R1 must be queried on a real device according to 5.6.3 and recorded. Device measurements fall within the scope of Chapters 15–17 and their labs. Classroom question: If 16 ms is requested directly while AE lock is active, will the result metadata change?

### 5.6.5 Real-Device Verification on T1 (`p26`, Qualcomm Platform)

**In plain terms.** A scene containing a bright lamp, a white card, and a dark card was captured at many exposures to test auto-exposure rules. Brightness must be measured on linear RAW values, because JPEG brightness does not double when exposure doubles. Exposure time and frame duration are separate settings: exposures longer than about 33 ms slow the frame rate. Trading a long exposure for a higher ISO keeps the brightness but adds noise. A controller that updates from the exposure actually applied converges without overshoot, and in a backlit scene no single exposure can satisfy both the dark subject and the bright background.

To test metering domains, `CONTROL_AE_LOCK`, `SENSOR_EXPOSURE_TIME` versus `SENSOR_FRAME_DURATION`, time-priority ISO allocation, backlit clipping limits, and delayed closed-loop convergence on live hardware, we captured a 28-frame `RAW_SENSOR` + `JPEG` dataset on our T1 Qualcomm `p26` test device (`AEOTS` / `vienna`, Android 16, Camera 0) using standard public Android Camera2 AE controls. The framed scene naturally spans a high dynamic range: an overhead ceiling light fixture at the left edge, a bright white test-target square, and a 4.65× darker matte black target square. All capture and analysis scripts live in [`english/companion/chapter_05/`](../companion/chapter_05/capture_ch05.py), and the complete archive is backed up on Google Drive (`ch05_p26`). Table 5-4 summarizes the real-device auto-exposure measurements.

*Table 5-4: Real-device Chapter 5 Auto Exposure verification summary on T1 (`p26`, Camera 0). Linear RAW values are normalized 10-bit `BGGR` green samples (`black = 64`, `white = 1023`).*

| Experiment / Condition | Returned Exposure / Frame Dur. / ISO | Linear RAW (Dark / White / Full) | HW-ISP JPEG / Clipping | Empirical Finding on Real `p26` |
|---|---|---|---|---|
| `5A` Auto-AE → AE Lock | `10.0 ms / 33.3 ms / ISO 50` | `0.0060 / 0.0284 / 0.0146` | `AE_STATE: 2 → 3`, `LOCK=1` | Exposure decoupled from 33.3 ms (30 fps) frame duration; lock holds steady |
| `5B` Metering `20 → 40 ms` | `20 → 40 ms` (`fd: 33.3 → 40.1 ms`), ISO 100 | Full RAW: `0.0561 → 0.1114` (**1.99×**) | Full JPEG: `0.350 → 0.497` (**1.42×**) | Linear RAW obeys proportionality; JPEG gamma compresses 2× steps to 1.42× |
| `5B` Backlit `150 ms` | `150.0 ms / 150.1 ms / ISO 100` | `0.1818 / 0.8369 / 0.4092` | White sat `0%`; Lamp sat **17.8%** | Dark target reaches 0.18 mid-gray while overhead lamp clips 17.8% |
| `5B` Backlit `250 ms` | `250.0 ms / 250.1 ms / ISO 100` | `0.3027 / 1.0000 / 0.6017` | White sat **100%**; Lamp sat **38.0%** | Pushing dark target toward 0.40 saturates 100% of white card |
| `5C` Equal Product `4000` | `40ms/100`, `10ms/400`, `5ms/800` | Full RAW: `0.1114 / 0.1118 / 0.1100` | White σ: `13.5 → 17.4 → 21.4 DN` | Identical brightness (±1.3%), trading 8× less motion blur & 30 fps for higher noise |
| Closed-Loop (`delay=2`) | `β=0.5` actual vs. buggy request base | Confirm F25 (`0.22%` err) vs. **no confirm** | Buggy overshoot **+183%** (`20.8%` tail err) | Actual-exposure baseline prevents delay-induced ringing |

Figure 5-2 plots the measured exposure sweep for each metering region.

![Real p26 Camera2 exposure sweep (1–250 ms at ISO 100)](../figures-en/ch05/ch05_ae_metering_p26.png)

*Figure 5-2: Real `p26` Camera2 exposure sweep (`1–250 ms` at `ISO 100`). Left: linear RAW trajectories for the dark subject, white card (`4.65×` brighter, 100% saturated at `250 ms`), overhead ceiling lamp (clipping from `10 ms` onward), and full-frame mean contrasted against the strongly compressed non-linear hardware-ISP JPEG luma curve. Right: `SENSOR_FRAME_DURATION` stays flat at the `33.3 ms` (`30 fps`) floor for exposures ≤ 33 ms and expands linearly above `33 ms`, alongside the three equal-product (`4000 ms·ISO`) allocations.*

Figure 5-3 shows closed-loop AE trajectories driven by the measured scene radiance.

![Top: closed-loop AE trajectories under delay = 2 frames driven by p26's measured scene radiance through a 4× darkening step at frame 8—both β = 0.5 and β =…](../figures-en/ch05/ch05_ae_control_p26.png)

*Figure 5-3: Top: closed-loop AE trajectories under `delay = 2` frames driven by `p26`'s measured scene radiance through a 4× darkening step at frame 8—both `β = 0.5` and `β = 1.0` converge cleanly with 0% overshoot when using the actual-exposure baseline, whereas using the unapplied request baseline triggers `+183%` ringing. Bottom: real `p26` captures at `5, 20, 80, and 250 ms` (`ISO 100`) illustrating the single-frame dynamic-range trade-off between dark subject brightness and highlight saturation.*

Four practical AE engineering insights follow directly from these `p26` captures:

1. **Meter in the linear domain, never raw JPEG luma (Section 5.1.1):** Doubling exposure from `20 ms` to `40 ms` increases linear RAW by `1.99×` (`0.0561 → 0.1114`) but increases JPEG luma by only `1.42×` (`0.350 → 0.497`). Proportional AE updates must operate on linear statistics (or explicitly invert the tone curve).
2. **`SENSOR_EXPOSURE_TIME` and `SENSOR_FRAME_DURATION` are distinct contracts (Worked example 5-13):** Below `33.3 ms`, `p26` holds `SENSOR_FRAME_DURATION = 33.33 ms` (`30 fps`) regardless of whether exposure is `1 ms` or `20 ms`; above `33.3 ms`, frame duration grows as `exposure + 0.13 ms` (dropping to `25 fps` at `40 ms` and `4 fps` at `250 ms`).
3. **Time-priority allocation trades frame rate and motion against noise (Section 5.3.2):** Holding exposure product at `4000 ms·ISO` across `40 ms/ISO 100`, `10 ms/ISO 400`, and `5 ms/ISO 800` preserves brightness within `1.3%`, restores `30 fps` cadence and cuts motion blur `8×`, while increasing white-patch noise σ from `13.5 → 21.4 DN`.
4. **Actual-exposure baselines stabilize delayed loops, while single-frame backlighting remains fundamentally constrained (Sections 5.4.3 & 5.5.4):** Updating from `applied_E` achieves `0%` overshoot under `delay = 2`, whereas using `latest_cmd` rings to `+183%` overshoot. On the backlit target (`4.65×` white/dark ratio), hitting a `0.30` dark-subject target clips `96.9%` of the white card unless multi-exposure HDR (Chapter 8) is introduced.

## Chapter Summary and Comprehension Check

Auto exposure (AE) is a feedback controller: its input is a brightness statistic and its outputs are exposure time and gain. The statistic needs a fixed data domain (linear RAW versus encoded JPEG), ROI, and estimator (mean, percentile, or saturation ratio), because each answers a different question. In the linear, unsaturated region, brightness scales with the product of time and gain, but equal products do not give equal images: longer time adds motion blur, and higher gain adds noise and lowers the saturation point. Allocation therefore follows motion and highlight constraints, and the controller must report when no setting meets the target. Updates should start from the actual (not the requested) settings, account for command delay, and be judged by sustained convergence rather than a first hit. Flicker, rolling-shutter banding, and backlit scenes show the limits of what a single frame can capture.

After completing this chapter, answer the following without looking at the text:

1. Which data domain and ROI does the brightness statistic belong to, and why does that change the exposure recommendation?
2. Does a given time-and-gain combination satisfy the motion, gain, and highlight constraints? What should be reported when no combination does?
3. Is the current error caused by the input, the command, the actual settings, or a processing change? How do you tell a single hit from sustained convergence?

## Homework

Undergraduates must complete H01—H06; graduate students additionally complete H07—H08.

**H01 Concept.** Distinguish the metered value, target, exposure time, teaching gain, and display brightness; explain the conditions under which a linear ratio holds.

**H02 Calculation.** Given current t=4 ms and g=1, find the unconstrained combination for twice the brightness, the time-priority combination with t≤6 ms, and the closest feasible combination with the additional constraint g≤1.2, along with the residual error; ignore saturation.

**H03 Calculation.** For Worked example 5-10, give the first entry, window start, confirmation frame, maximum positive relative overshoot, and mean relative error over the last three frames; indicate that tolerance boundaries are included.

**H04 Concept.** Explain why the same exposure product can still produce different noise, blur, and saturation outcomes; explain why ISO cannot substitute for all gain locations.

**H05 Diagnosis.** For brightness oscillation, a subject that remains dark, and extensive highlight clipping, list two causes for each and one check that can distinguish between the causes.

**H06 Design.** For a subject beside a window, specify a frozen ROI, target, time/gain ranges, sustained confirmation, and fallback when the target is infeasible; record the subject and highlight costs separately.

**H07 Research.** Under the same step, two-frame delay, target, and constraints, compare direct updates with β=0.5; then separately construct a request-baseline mismatch and define convergence, overshoot, constraints, and invalid observations in advance.

**H08 Research.** Design an experiment under known periodic illumination to distinguish control oscillation from sampling fluctuation, then add a motion limit; report the phase, window, feasible range, and failure conditions.

## Lab L05: Real-Device AE Metering, Allocation, and Constrained Closed-Loop Control

> **Companion code:** All Chapter 5 code lives in `english/companion/chapter_05/`: [`ae_control.py`](../companion/chapter_05/ae_control.py) (time-priority allocation, log-smoothed proportional updates, and delayed closed-loop evaluation), [`capture_ch05.py`](../companion/chapter_05/capture_ch05.py) (real Android Camera2 AE lock, metering sweep, allocation, flicker, and step-latency harness), [`analyze_ch05.py`](../companion/chapter_05/analyze_ch05.py), and [`run_lab_l05.py`](../companion/chapter_05/run_lab_l05.py) (Lab L05 real-data runner), alongside the T06 baseline controller in [`control.py`](../companion/chapter_04/control.py). Run: `PYTHONPATH=english python3 -m companion.chapter_05.ae_control --output /tmp/ch05-ae`.

This lab takes approximately 2 hours and uses **real Android Camera2 AE captures** rather than synthetic 4-pixel arrays. You will verify `CONTROL_AE_LOCK` and `SENSOR_FRAME_DURATION` contracts on real hardware, contrast linear RAW against hardware-ISP JPEG metering curves, test time-priority versus motion-limit ISO allocation, and drive a delayed closed-loop AE controller with real measured `p26` scene radiances.

### L05.1 Acquiring the Real AE Dataset (Two Routes)

Choose **either** live device capture (Route A) **or** the archived reference dataset captured on our Qualcomm `p26` test device (Route B).

#### Route A: Capture Live AE Sweeps & Lock Traces on Android (`adb`)

Mount a Camera2 `RAW`-capable Android phone facing a stationary high-contrast scene (ideally containing both a dark subject patch and a bright highlight or ceiling fixture), connect via USB (`adb devices`), and run:

```sh
# 1. Capture 28 frames (AE lock, 1-250 ms sweep, equal-product allocation, flicker, 10->60 ms step)
python3 english/companion/chapter_05/capture_ch05.py --serial <DEVICE_SERIAL> --out english/data/captures/ch05_p26

# 2. Extract ae-sweep.csv, closed-loop Table 5-3 metrics, and verification figures
python3 english/companion/chapter_05/analyze_ch05.py
```

#### Route B: Download the Archived `p26` Dataset from Google Drive

If you do not have an Android device attached, download the verified 28-frame `p26` archive (`ch05_p26_dataset.tar.gz`) from the `ch05_p26` folder inside the textbook Google Drive archive root:

- **Chapter 5 Drive folder (`ch05_p26`):** <https://drive.google.com/drive/folders/1UESlbp69Vu2x3IhFnJrfUAXo8jBtQa4u>
- **Textbook Drive archive root:** <https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx>

Extract into `english/data/captures/` (or run directly on the lightweight measured `ae-sweep.csv` committed in `english/data/captures/ch05_p26/`):

```sh
tar -xzf ch05_p26_dataset.tar.gz -C english/data/captures/
python3 english/companion/chapter_05/run_lab_l05.py --data-dir english/data/captures/ch05_p26
```

### L05.2 Procedure

**Step 1 — Contract and Prediction (15 minutes).** Inspect `capabilities.json` and `ae-sweep.csv` to record `p26`'s hardware exposure and ISO ranges (`0.034–278.5 ms`, `ISO 50–3100`), `CONTROL_AE_LOCK` behavior, and the `33.3 ms` (`30 fps`) frame-duration floor. Before running code, predict (a) the `40 ms / 20 ms` brightness ratio in linear RAW versus JPEG, (b) what happens to `white_sat_pct` when the dark subject is pushed toward `0.30`, and (c) how `delay = 2` behaves under an actual-exposure baseline versus a buggy request baseline.

**Step 2 — Metering Domain and Equal-Product Allocation Audit (30 minutes).** Run `run_lab_l05.py` on `ae-sweep.csv`. Verify `5A_auto_ae_baseline → 5A_ae_locked` (`AE_STATE: 2 → 3`), compare the `20 → 40 ms` linear RAW ratio (`1.985×`) against JPEG (`1.420×`), and compare the three `E = 4000 ms·ISO` allocations (`40 ms/ISO 100`, `10 ms/ISO 400`, `5 ms/ISO 800`) across brightness, `SENSOR_FRAME_DURATION`, and white-patch noise σ.

**Step 3 — Implement Allocation and Delayed Closed-Loop Control (35 minutes).** Implement `allocate_time_priority(...)`, `propose_exposure(...)`, and `simulate_ae_loop(...)` in [`english/companion/chapter_05/ae_control.py`](../companion/chapter_05/ae_control.py) (alongside `control.py` from Chapter 4). Drive the 40-frame loop using `p26`'s real measured `rad_white` (`0.00559 / ms`) and `rad_dark` (`0.00120 / ms`) radiances under `delay = 2`, comparing `β = 0.5` (actual baseline), `β = 1.0` (actual baseline), and `β = 0.5` with `request_base_bug=True`.

**Step 4 — Backlight Constraint Failure and Highlight Cap (25 minutes).** Run the backlit dark-subject simulation (`target = 0.30`, real `4.65×` white/dark ratio) both unconstrained (`96.9%` highlight clipping) and with `highlight_cap=True` (`0%` clipping, `29.7%` residual subject error). Record both subject error and highlight cost separately according to Table 5-3.

**Step 5 — Report (15 minutes).** Compile a 1–2-page Markdown report containing your contract, metering/allocation tables, Table 5-3 closed-loop metrics, and backlighting limitations.

### L05.3 Outputs, Failures, and Submission

Report constraint activation separately from convergence failure: a valid final segment staying within ±5% confirms brightness convergence; a highlight-capped or gain-limited tail with residual error demonstrates single-frame infeasibility; `hold_invalid` on clipped/zero inputs documents insufficient observation.

```markdown
# L05 Real-Device AE Control and Dynamic Scene Report

## Contract and predictions
Device, session ID / SHA-256, exposure/ISO bounds, frame-duration floor, and pre-run predictions.

## Metering and allocation evidence
AE lock check, linear RAW vs. JPEG 2x ratio, and equal-product (4000 ms*ISO) motion/noise table.

## Delayed closed-loop Table 5-3 metrics
First entry, sustained confirmation, tail-5 error, and overshoot for actual vs. request baseline under delay=2.

## Backlighting and limitations
Unconstrained vs. highlight-capped dark subject on p26 (4.65x ratio), lamp clipping, and motivation for Chapter 8 HDR.
```

Grading: predictions 15%, allocation & controller implementation 25%, reproducibility & metadata records 20%, real-device metering & Table 5-3 evaluation 25%, failure & backlighting analysis 15%. Graduate students should additionally compare `5D_flicker_*` consecutive frame pairs (`2.0` to `16.67 ms`) for temporal row-profile fluctuations and test tighter motion bounds (`t_max = 6 ms`, `g_max = 400`) on `simulate_ae_loop`.

## Project Starting Point and Key Terms

Deliver an “AE target, constraints, and timing card”: statistical domain, ROI, target, update, allocation, limits, delay, confirmation, infeasibility, and fallback. P01 integrates offline exposure decisions, P02 uses exposure sequences and a motion limit, P03 reuses request/actual logs, and P04 studies delay; Chapter 7 standardizes evaluation, while Chapter 8 and Chapter 9 add capture information. Table 5-5 lists the key terms and abbreviations introduced in this chapter.

*Table 5-5: Key terms and abbreviations in Chapter 5.*

| Term | Meaning in this chapter |
|---|---|
| Metering | Statistics with a fixed region, data domain, and weights |
| Exposure product E | Teaching t×g; not equivalent to the number of photoelectrons |
| Proportional update | Propose a command using the ratio of actual exposure to target |
| Log smoothing | Correct part of the error in the log₂ exposure domain |
| Sustained confirmation | Continuously satisfying the tolerance, not a single hit |
| Infeasible | No intersection between target requirements and the specified feasible set |
| Periodic sampling | Integration of time-varying illumination over the exposure window |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.

[2] ICC. *sRGB*, Three Component Color Encoding Registry: `https://registry.color.org/rgb-registry/srgb`. This chapter uses only the piecewise encoding to explain the distinction between linear and display values.

[3] Android Developers. *CaptureRequest*: `https://developer.android.com/reference/android/hardware/camera2/CaptureRequest`, exposure time, AE mode, and actual result values; the interface does not prove that the target device supports every control.

The formulas, allocation, and control thresholds are teaching derivations under the stated conditions. Answers and reference run values are provided to instructors separately.
