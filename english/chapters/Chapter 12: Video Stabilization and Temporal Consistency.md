# Chapter 12: Video Stabilization and Temporal Consistency

A handheld video may have a smoother background after processing, yet its field of view may shrink, the foreground may warp, or a frame may arrive late. The goal of stabilization is not to freeze all motion, but to remove changes that are not intended to be preserved under the specified shooting intent. To evaluate this goal, image-motion estimation, target-trajectory design, and remapping must be considered separately, and future frames, cropping, model mismatch, and temporal cost must then be included in the evaluation.

**Learning objectives**

1. Distinguish inter-frame image displacement, cumulative trajectory, target trajectory, and 3D camera motion, and explain the limitations posed by foreground objects and parallax.
2. Calculate centered-window and causal smoothing, compensation, and inverse sampling, while preserving valid masks and a common crop.
3. Evaluate background jitter, panning intent, field of view, distortion, failure, and waiting/processing resources together.

Allocate 15/20/20/15/10/10 minutes to the six theory sections, totaling 90 minutes; L12 takes about 3 hours. The undergraduate conceptual treatment and Chapter 11 share 90 minutes in Week 11; this chapter can take 45 minutes, with the complete lab optional. The basic treatment uses synthetic translation and image-based estimation, without assuming an IMU or proprietary EIS calibration.

Prerequisites: Chapter 8 registration signs/validity and Chapter 10 coordinates. Allow 60–90 minutes reading and three hours core lab; a clock/row extension adds one hour. Core scope is translation estimation, target design and masked remapping; gyroscope fusion and rolling-shutter compensation are conceptual research extensions.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_12/`](../companion/chapter_12/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_12)) — core modules [`video.py`](../companion/chapter_12/video.py); lab runner [`run_lab_l12.py`](../companion/chapter_12/run_lab_l12.py); device capture and analysis [`analyze_ch12.py`](../companion/chapter_12/analyze_ch12.py) and [`capture_ch12.py`](../companion/chapter_12/capture_ch12.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch12_kodiak/`](../data/captures/ch12_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 12 real-device report](../data/captures/ch12_kodiak/CH12_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 12 dataset folder (`ch12_kodiak`)](https://drive.google.com/drive/folders/108xfJjkhSF82JUrI-zpdCAW68ku9iSyB) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 12.1 Hand Shake, Motion, and Geometric Models

### 12.1.1 Observation and Shooting Intent

When panning to follow a person, continuous image translation may be an action we want to preserve; brief back-and-forth handheld shake may not be. Evaluating stabilization starts by specifying which motions are the target and which are errors. Freezing the entire image may lower one trajectory statistic, but it can also undermine composition, motion intent, and content coverage. The target should come from the task, not be defined arbitrarily only after seeing the algorithm's result.

The basic treatment distinguishes four input types: jitter against a static background, steady panning with jitter, an independently moving foreground, and weak texture. The generator records the true content displacement and the trajectory intended to be preserved, for scoring only. The algorithm takes images, coverage, and frame rate as input; it does not get the correct camera motion for free. This makes it possible to check whether a smooth trajectory comes from a correct estimate or from an incorrect estimate that happens to vary little.

### 12.1.2 Global Translation, Rotation, and Homography

An image-translation model describes only a common change in 2D content position. Rotation, scale, or a homography has more degrees of freedom and can express more projection relationships, but it may also fit unreliable correspondences as distortions. Model selection should be consistent with the scene, viewpoint, and camera-motion conditions. A homography is not necessarily suitable for arbitrary 3D motion just because it has more parameters.

**Worked example 12-1: What a translation can represent.** In a pair of frames, the entire background shifts two pixels to the right, while a person shifts five pixels to the right. The background translation is +2, and the person also moves +3 relative to the background. A global +2 can account for the background, but cannot bring both types of content back to their original positions at the same time. [Sources of motion](../figures-en/ch12/motion-sources.svg) in Figure 12-1 separates background, foreground, and near/far parallax, avoiding the mistake of calling every observation a camera trajectory.

![Sources of motion](../figures-en/ch12/motion-sources.svg)

*Figure 12-1: Sources of motion. Separating background, foreground, and near/far parallax avoids treating every observation as a camera trajectory.*

### 12.1.3 Foreground and Parallax

When the foreground occupies most of the image, matching may follow a person rather than the background; when a scene has near/far parallax, a single global model may fit only one layer even if all objects are static. A stabilized background with a distorted foreground may result from this model mismatch, or from local remapping. For diagnosis, first inspect correspondence residuals and the estimated sample set in fixed regions, rather than looking only at the smoothness of the full image.

Independent motion of a person should not be incorrectly removed by a stabilization algorithm. If the task is to stabilize the camera background, the foreground should continue moving at the current time. If the task changes to locking onto the person, the target and evaluation must also change; the same result cannot be claimed to succeed universally across both tasks. The basic L12 fixes the intent as background stabilization and retains the moving person as a model-mismatch check.

### 12.1.4 Image, Sensor, and Reference Coordinates

Image displacement is not a direct measurement of 3D camera translation. Projection depends on focal length, depth, rotation, and time; the same pixel change can correspond to multiple kinds of physical motion. OIS changes the optical path or the relative relationship between the sensor and other components during capture, whereas EIS changes the output through estimation and image remapping; a combined system must coordinate the two as well. The name alone does not prove what capabilities a device has or whether their effects have been measured.

In this chapter, q denotes cumulative pixel translation of content relative to frame 0, with a fixed top-left grid and positive direction to the right. It is a synthetic 2D observation, not a value to be rewritten as true camera displacement in meters. **Classroom exercise E01:** For a moving person, a background that moves as a whole, different motion at near and far depths, and rapid row-wise distortion, write down candidate sources and checks that could distinguish them, and state which of these the current global-translation model can represent.

### 12.1.5 Defining Stabilization with a Target Trajectory

The same motion may serve different shooting tasks. A background-locking task aims for a nearly constant trajectory; a panning task aims to preserve a steady moving trajectory; and tracking a person may instead target the subject's position relative to the frame. Evaluation first selects one of these and fixes the reference time and composition. The target should not be set directly to the candidate output; otherwise, every method could have zero error against its own target, creating the same self-reference loop as in Chapter 7.

A classroom input can be generated from an ideal translation trajectory plus high-frequency perturbations, while separately storing the intended trajectory. The algorithm sees only the images and does not know this decomposition. Scoring compares the true q plus the compensation actually applied against the intended trajectory, making it possible to detect estimation drift and incorrect freezing. The smoothed s is only the algorithm's choice; it cannot replace the true output-background trajectory, which differs when the estimate is wrong. This distinction is a common evaluation loophole in stabilization experiments.

When a real handheld video has no complete trajectory, fixed background points or static regions can be used as proxies, but it should be stated that these also depend on matching and the scene. People and near/far parallax can make the proxy differ from physical camera motion. Specifying same-time observations, field of view, and composition can still provide limited evidence of effectiveness, but cannot supply a ground-truth score for generated content. The basic treatment keeps the 2D model verifiable; a subsequent real-world experiment can add lens and temporal conditions without directly expressing image displacement as a 3D pose.

Model selection can first be checked using three noise-free counterexamples: a uniform translation of a same-depth background, different translations at near and far depths, and an independent foreground occupying most of the image. The first suits a basic global model, the second exposes parallax, and the third exposes the distinction between the majority motion and the shooting target. Applying the same estimator to all three and retaining the residuals reveals the model's boundaries rather than using an average score to hide the differences. If the task changes to locking onto a subject, the target and reference must be specified anew; the background-task metrics cannot be reused. Real videos can also be examined in similar groups, but without ground truth, only proxies and qualified conclusions should be reported.

## 12.2 Feature Matching, Optical Flow, and Robust Estimation

### 12.2.1 Correspondences and Inter-Frame Motion

To estimate inter-frame motion, first define the direction of correspondence. If a background point is at x in frame k−1 and at x+δ_k in the current frame, then the current content increment is +δ_k. When accumulating, add this increment to the past trajectory; when remapping, calculate the compensation from the target trajectory. Directly treating the transform that moves the current frame back to the previous frame as a positive increment for accumulation will produce the wrong sign.

The basic treatment first checks the direction using a single bright point and a known displacement, then proceeds to image-based estimation. Ground truth generated by the system and estimated results are stored in separate files; the method must not simply substitute ground truth for matching.

**Worked example 12-2: Increment sign.** The bright point moves from 10 to 13, so δ=+3; the forward image compensation that returns it to the previous frame is −3. Although accumulation and correction come from the same pair of frames, they are values with different meanings.

**Reasoning and transfer.** A point at 10 arrives at 13, so observed content displacement is +3 px. To return it to 10, forward compensation is −3 and inverse lookup at output 10 reads input 13. Transfer: use a negative displacement and check both mappings.

### 12.2.2 Feature and Optical-Flow Inputs

A feature-based approach selects locatable points and searches for their correspondences in neighboring frames; an optical-flow approach estimates denser local motion. Both require image information and search or optimization conditions, and both are affected by noise, weak texture, repeated patterns, and blur. Local correspondences do not automatically yield camera motion; they still need to be aggregated using a global model and a valid set.

L12 uses a fixed global-translation search for ease of verification, rather than implementing full feature matching or dense optical flow. Search within ±3 pixels, use the common interior region and RGB mean-brightness residual, and calculate the cost using the lower 70% of residuals; in a tie, prefer the smaller displacement magnitude, then a fixed direction order. Use the same region for all candidates; do not select favorable samples separately for any displacement. This is a teaching estimator. Mature methods are further reading and must not be misrepresented as fully reproduced.

### 12.2.3 Robust Global Estimation

A truncated residual can reduce the influence of a few moving objects or outliers, but it assumes that the remaining structure is sufficient to support the background estimate. If the foreground occupies most of the image, the texture is repetitive, or all pixels are flat, a low cost does not guarantee correctness. Robust estimation always depends on the data distribution and model conditions; it is not true that “outliers can always be removed whenever they occur.”

**Worked example 12-3: A majority is not automatically the camera.** Of ten correspondences, seven come from an independently moving person and three from the background. A majority-consensus displacement will follow the person, even though it is statistically more stable. Estimating the background requires additional task information, regions, or models; the majority output cannot simply be interpreted as camera motion. The basic treatment saves residuals, sample counts, and estimation status for diagnosing this kind of mismatch.

### 12.2.4 Low Evidence, Failure, and Fallback

With weak texture, there is insufficient evidence for localization. The fixed criterion in L12 requires at least 40 samples in the common region and a reference-brightness range greater than 0.03; on failure, the current increment is set to zero and the cumulative value remains at its previous value. This is an observable fallback, not proof that the real camera did not move. The frame and failure status are still retained; they must not be deleted in a way that changes the video timeline.

**Worked example 12-4: Drift caused by an incorrect increment.** The true increments are [2, −1, 2], but the second step is incorrectly estimated as 0. The true cumulative trajectory is [0, 2, 1, 3], while the estimated trajectory is [0, 2, 2, 4]. One error can affect the entire subsequent trajectory, even if all later increments are correct. Smoothing cannot automatically correct this cumulative bias. Both increment error and cumulative error must be checked, not just the smoothed curve.

**Reasoning and transfer.** The second estimated increment is one pixel too large. Summation carries that error into all subsequent positions: true q=[0, 2, 1, 3], estimated q=[0, 2, 2, 4]. Transfer: retain the weak-frame failure and plot later drift rather than deleting the frame.

### 12.2.5 Conditions and Failure of Robust Costs

Trimming retains only smaller residuals, implicitly assuming that enough correct correspondences are consistent. If an incorrect candidate happens to align with a flat region or repetitive texture, it may also incur a low trimmed cost. Check the sample distribution, effective count, and texture for each candidate rather than looking only at the minimum. Keep the comparison grid and trimming ratio fixed in the baseline to prevent candidates from shrinking the region to suit themselves; a study improvement may add a background prior, but must state its source.

Weak texture in the reference makes the costs for all displacements similar, while weak texture in the current frame also leaves the true match without evidence. Detecting only the reference span does not cover every failure, and the baseline retains this limitation. Failure criteria can be strengthened independently by checking texture in both frames, the gap between the best costs, cost thresholds, and motion range, then validated on new weak-texture scenes. Acceptance cannot be decided directly from whether the ground-truth displacement is wrong, or evaluation labels will have entered the algorithm.

Cumulative error also propagates with failures. A fallback that sets δ to zero preserves the trajectory; it does not mean the real camera stopped. Subsequent correct increments may still carry the old bias. Reports distinguish current matching failure, cumulative drift, and residual motion in the stabilized output. Keyframe resets or image-based loop closure can reduce drift, but add reference-selection and state rules and require a separate ablation. Failed frames cannot be deleted from a complete video and the frames renumbered, because both the time intervals and trajectory would be changed.

The search range itself is a task constraint. When the true inter-frame displacement exceeds ±3, the minimum cost may occur at a boundary candidate; this does not mean the true motion is exactly three pixels. Retain boundary hits and residuals; the research group may define a search-expansion or failure rule. Expanding the search increases cost computation and may also increase incorrect candidates from repetitive textures, so it cannot be treated as a free fix. The baseline displacement and input design are suitable for checking a small range. Validation of fast motion should be labeled out of range; do not adjust the current-frame search by reading ground truth and then still claim automatic estimation.

## 12.3 Trajectory Accumulation and Smoothing

### 12.3.1 Incremental and Cumulative Coordinates

The baseline restricts motion to translation, so the values can be added term by term:

$$
q_0=0,\qquad q_k=q_{k-1}+\delta_k,\qquad c_k=s_k-q_k.\tag{12-1}
$$

q is the observed cumulative trajectory, s is the desired output trajectory, and c is the forward compensation applied to the input content. The actual output content position becomes q+c. If q is estimated incorrectly, computing c from the estimated q leaves error in the actual output trajectory. Score target smoothing and motion estimation separately.

General rotations or homographies should be composed as matrix transformations, not added arbitrarily parameter by parameter. The transformation order and reference coordinates affect the result. The baseline uses translation so the signs and temporal relationships can be checked by hand; matrix accumulation is an extension. Do not directly generalize formulas (12-1) to all EIS.

### 12.3.2 Offline Centered Window

For interior frames, a three-point centered mean uses the past, current, and future values; the original q is retained at the endpoints (Equation (12-2)):

$$
s_k=\frac{q_{k-1}+q_k+q_{k+1}}3,\qquad 1\leq k\leq K-2.\tag{12-2}
$$

**Worked example 12-5: Centered window.** q=[0, 3, 0, 3, 0], giving s=[0, 1, 2, 1, 0] and compensation c=[0, −2, 2, −2, 0]. The endpoint rule affects the final statistics; this example retains the original first and last samples. Padding a three-point window at the endpoints would define a different filter and must be documented separately. Figure 12-2, [Trajectory and compensation](../figures-en/ch12/trajectory.svg), labels each array for easy checking.

**Reasoning and transfer.** Interior sums are 3, 6, 3; division by three gives 1, 2, 1. The endpoints remain 0 by contract. Subtracting q gives c=[0, −2, 2, −2, 0]. Transfer: replicate endpoints instead and report the changed score as a separate boundary rule.

![Trajectory and compensation](../figures-en/ch12/trajectory.svg)

*Figure 12-2: Trajectory and compensation. Each array is labeled for easy checking.*

The centered average can reduce this alternating variation, but does not guarantee that the target is suitable for all motion. During a sharp turn or at the start of a pan, future samples affect earlier outputs; a causal implementation does not have this information. Choose a smoothing form with both task intent and available input in mind, rather than comparing only the visual smoothness of a curve.

### 12.3.3 Causal Smoothing and Lookahead Buffering

The causal comparison is given by Equation (12-3):

$$
s_0=q_0,\qquad s_k=(1-a)s_{k-1}+a q_k,\qquad0<a\leq1.\tag{12-3}
$$

**Worked example 12-6: a=0.5.** For the same q, s=[0, 1.5, 0.75, 1.875, 0.9375] and c=[0, −1.5, 0.75, −1.125, 0.9375]. It uses only q up to and including the current time, but may lag behind a real pan. Causal does not mean completely latency-free response, nor does it mean zero end-to-end time.

**Reasoning and transfer.** Starting s0=0, apply half previous target plus half current q: 1.5, .75, 1.875, .9375. Subtraction gives the stated compensation. Transfer: for a constant one-pixel/frame pan, derive the steady lag −(1−a)/a; a=.25 yields −3 px.

**Worked example 12-7: Lookahead.** Producing the output for frame k with a three-point centered window requires waiting for frame k+1. At 30 fps, the nominal lookahead is 1000/30≈33.333 ms; exposure, readout, scheduling, processing, and display add further time. Figure 12-3, [Available-frame timeline](../figures-en/ch12/lookahead.svg), shows future frames.

**Classroom exercise E02/E03:** Hand-calculate the two arrays and compensation, marking which frames are used at each step. Do not describe an offline centered window as zero-latency online processing.

![Available-frame timeline](../figures-en/ch12/lookahead.svg)

*Figure 12-3: Available-frame timeline. Producing a centered-window output requires waiting for future frames.*

### 12.3.4 Compensation and Preserving Intent

If the desired result is stationary, s can be close to a constant; if a steady pan is to be preserved, s should follow the corresponding low-frequency trajectory. Smoothing itself does not recognize filming intent. Even when the second difference is very low, the trajectory may have eliminated a translation that should have been preserved. L12 Score against the intended trajectory recorded separately by the generator, rather than generating a new target from the algorithm's own s.

**Worked example 12-8: The false success of complete freezing.** For an ideal pan, q_k=k pixels and the second difference is zero; if the output is frozen completely at zero, the second difference is still zero, but the output moves farther from the task trajectory with every frame. High-frequency statistics alone cannot distinguish the two. Retain intent error, field of view, and content distortion to determine whether “greater stability” is consistent with the task.

### 12.3.5 Smoothing Response and Intent Error

When the exponential-smoothing coefficient a is close to 1, the target follows the current input more closely and retains more jitter; when a is smaller, changes are slower and high frequencies may be suppressed, but the target may lag behind a pan. For a constant-velocity trajectory q_k=vk and a correct initial value, the steady-state target error tends toward −v(1−a)/a. This derivation describes only this simple trajectory and filter; it is not the end-to-end latency of a complete video. It explains why a causal approach without future-frame buffering still has positional lag.

For example, with v=1 pixels/frame and a=0.5, the target eventually lags by about one pixel; with a=0.25, it lags by about three pixels. If the task is to preserve a constant-velocity pan, this error should be included; do not reward greater smoothness solely through the second difference. A centered window can preserve the trajectory in the interior of an indefinitely long constant-velocity sequence, but the endpoints and turns are affected by boundary rules, and it also uses future input. The target error, lookahead, and composition together determine whether either approach is acceptable.

Smoothing parameters can be scanned using development trajectories while keeping the crop and latency limit fixed. If a small a requires a larger compensation range, the field of view may shrink; if the centered window is lengthened, lookahead buffering also increases. Do not choose the optimal coefficient after inspecting validation trajectories and still call the result independent validation. The baseline fixes a=0.5 and a three-point window; research H07 tests the choice using new pan and jitter inputs, retains the absence of any feasible candidate, and does not call the lowest score on a single teaching trajectory universally stable.

The centered window's endpoint-retention rule means the endpoints are not smoothed to the same degree; in short sequences, they can have a marked effect on metrics. Using endpoint-replicated means or shortening the window produces a different result, and must not be changed only in the implementation. When studying lookahead length, fix the endpoints and timeline, then record the frame range used for each output. For online output, the handling of the final frames before the future frames arrive also requires a branch. The baseline file-based tool has access to the complete sequence, but still states the endpoint rule explicitly to avoid concealing, as online initialization, the advantage of being able to see where the offline sequence ends.

## 12.4 Remapping, Cropping, and Black Borders

### 12.4.1 Transformation Direction

Forward compensation maps input coordinates to output coordinates (Equation (12-4)):

$$
x_{\mathrm{out}}=x_{\mathrm{in}}+c_k,\qquad x_{\mathrm{in}}=x_{\mathrm{out}}-c_k.\tag{12-4}
$$

Remapping usually executes the right-hand expression at each output location, avoiding the holes and repeated writes caused by forward scattering; the same applies vertically. The variables denote image coordinates, not gyroscope angular velocity. First check a single point: an input point at 12, with compensation −2, should appear in the output at 10; at output location 10, read input location 12. The sign here is consistent with the positive content increment in 12.2.

**Worked example 12-9: Wrong direction.** The current content shifts right by +3, and the desired output has q=0, so c=−3. Inverse remapping should read x+3; if it mistakenly reads x−3, the content shifts right by three more cells, ending up at +6. The result is still a valid-looking image, but it completely violates the target trajectory, showing that checking only whether the program generated an image is not enough.

**Reasoning and transfer.** Content at x0 becomes x0+3. Correct lookup reads output x plus 3 and places it at x0; wrong lookup reads x minus 3, placing it at x0+6. Transfer: test fractional shifts and propagate every contributing source mask.

### 12.4.2 Inverse Sampling and Interpolation

Non-integer compensation uses bilinear sampling, with each output color formed from a combination of neighboring inputs. Remapping can produce smoothness and correlated noise, and may also increase error on fine textures. Thus, a correct trajectory does not guarantee lossless color recovery. Check integer displacements and small arrays first, then compare original and stabilized results using the same interpolation; do not apply a more favorable filter only to the stabilized image.

The valid mask must account for whether the output mapping falls inside the image, whether the input was valid in the first place, and whether the interpolation kernel's support is complete. Filling with black or copying boundary values can only serve as a display fallback; it cannot count as real coverage. In L12, propagate input coverage and verify every sample in the bilinear interpolation support. Retain the output mask for metrics and fixed cropping so that black-border filling is not miscounted as valid scene content.

### 12.4.3 Per-frame Valid Regions and Common Cropping

**Worked example 12-10: Single-frame field of view.** On a 640×480 grid, ignoring kernel support, a forward translation of (+12, +8) leaves a valid width and height of 628×472, an area of 296, 416, and a proportion of approximately 0.964895833. For this rightward and downward shift, the uncovered output borders are on the left and top; enlarging the image directly to fill it changes the field of view and sampling, and must be recorded separately.

**Worked example 12-11: Full-sequence intersection.** With compensation x∈[−12, 12] and y∈[−8, 8], the width and height common to all frames are 616×464, with an area of 285, 824 and a proportion of approximately 0.930416667. This is smaller than the valid region of any individual frame. Figure 12-4, [Common crop](../figures-en/ch12/common-crop.svg), shows the intersection; the actual interpolation kernel may further reduce the support.

**Classroom exercise E04:** Correct the report that compares stabilization after each of two methods crops its own most favorable region.

**Reasoning and transfer.** The intersection discards 12 pixels on each horizontal side and 8 on each vertical side: (640−24)(480−16)=285824. Divide by 307200 to obtain .930416667. Transfer: for x in[0, 12] only, derive width 628 rather than 616 and retain kernel support.

![Common crop](../figures-en/ch12/common-crop.svg)

*Figure 12-4: Common crop. The intersection of valid regions across the full sequence.*

### 12.4.4 Field of View, Scaling, and Boundaries

A fixed crop facilitates comparison; dynamic cropping can alter coverage but may cause the image to “breathe”; scaling to fill the frame also changes object size and detail. These can be explicit strategies, but must be evaluated separately from fixed cropping. Do not attribute the benefit of an additional field-of-view reduction in one approach to trajectory design for free.

All baseline methods share the target crop x∈[5, 35), y∈[4, 20), while also reporting minimum coverage for the full image and the crop. If any frame cannot cover it completely, retain the failure rather than dynamically shrinking the target. Bytes and area for a single model are geometric/representation calculations, not actual peak memory on a phone or optical field-of-view in degrees; interpreting a pixel ratio as an angle requires lens-projection conditions.

### 12.4.5 Intersection Cropping and Sampling Degradation

For a horizontal translation c with fixed width W, the valid output region is the intersection of the original interval and the translated interval. The left and right boundaries of the intersection across the full sequence are constrained separately by the maximum and minimum compensation; they cannot be replaced by simply multiplying the worst single-frame absolute value once. For symmetric ±m, the interior width is W−2m; for a rightward-only range [0, m], the width is W−m. If the range exceeds the image width, the common region may be empty, and the task must be marked as failed.

A two-dimensional intersection also requires the vertical range and interpolation support to be considered. When generated frames have already lost edges due to capture motion, a stabilization mapping may fall within the current array yet still sample locations that were previously filled with black. L12 propagates the original valid image through the bilinear support, avoiding treating zeros inside the array as scene content. This check differs from simply checking the warped output boundaries; real data also requires validity information for bad pixels, cropping, or local grids. Common cropping is used only for fair comparison; it must not erase the full-frame coverage records for each frame.

Resampling may occur multiple times. Distortion correction followed by stabilization and then scaling means that each interpolation step changes fine texture and noise correlation; a fused mapping can reduce the number of steps, but the combined coordinates and support must be validated. A correct trajectory score does not prove that the image is lossless. Therefore, the report retains same-crop color error, edge profiles, warp inspection, and coverage. Enlarging to fill black borders changes object scale, while dynamic cropping may cause breathing; these should be explicit variables rather than free post-processing.

Area ratio and task content must also be considered together. A fixed crop that retains 93% of the pixels does not mean that all important people or text are retained; they may happen to be right at the cropped-off edge. A task can additionally specify key-region coverage or composition constraints, in which case the stabilization algorithm may have no feasible crop. Dynamic cropping that follows the subject changes the problem, but introduces changes in field of view and sampling, so it should not be compared under the same name as fixed cropping. First check the common area and failed frames; projects can then add target regions, avoiding the use of “most pixels retained” as a substitute for content completeness.

## 12.5 Rolling shutter, gyroscope, and synchronization concepts

### 12.5.1 Row exposure time

Line-by-line readout means that different positions in a frame may correspond to different times. For teaching, the row start times can be written as in Equation (12-5):

$$
t(y)=t_0+y\,\Delta t_{\mathrm{row}}.\tag{12-5}
$$

This describes only the fixed time interval between rows; exposure intervals and readout order still require device information. [Row start-time illustration](../figures-en/ch12/row-time.svg) marks the span from the first to the last row. During rapid rotation, the camera poses sampled by different rows differ, so a single frame-level global translation cannot accurately explain every row. The rolling-shutter concept in Chapter 2 becomes a limitation of the stabilization model here, rather than something seen only as skew in the final image. Figure 12-5 illustrates how row start times vary across the frame.

![Row start-time illustration](../figures-en/ch12/row-time.svg)

*Figure 12-5: Row start-time illustration. The span from the first to the last row is marked.*

**Worked example 12-12: Row span.** Height 480, row start-time interval 20 μs; the difference between the start times of the first and last rows is 479×20=9580 μs, or 9.58 ms. It is not 480×20, nor is it the full frame-rate period. If the angular velocity is 1 rad/s, the pose may change by about 0.00958 rad during this interval, but this still cannot be directly treated as pixel displacement; lens projection and axes must be defined separately.

**Reasoning and transfer.** There are 479 intervals between 480 row starts. Their span is .00958 seconds; at 1 rad/s the angular change is .00958 rad. Transfer: add a 2 ms camera/IMU clock offset and show why angle integration and projection need separate calibration.

### 12.5.2 Frame-level model mismatch

Changes in pose between rows, near-far disparity, foreground motion, and blur during exposure can all cause a frame-level model to leave local distortions. A smooth trajectory can reduce global jitter, but cannot necessarily correct these effects. More complex row-level or grid models require time information, calibration, constraints, and sufficient observations; otherwise, increased degrees of freedom may also introduce local stretching.

The basic L12 does not generate a complete physical rolling-shutter model or perform row-level compensation. H08 first defines row times and a rotation model, then compares frame-level and row-level approaches while keeping the target crop and display unchanged. Parameter settings are kept separate from measurements of real devices; entering only a row-time constant does not automatically justify claiming that real rolling shutter has been corrected.

### 12.5.3 Gyroscope and camera coordinates

A gyroscope outputs angular velocity, which must be integrated over time and transformed into camera coordinates, then combined with lens geometry to describe pixel motion. An error in any of the axes, sign, units, bias, or time source can produce compensation in the wrong direction or drift. The camera-coordinate right, down, and forward directions do not necessarily match the sensor coordinates; simply swapping three array positions cannot be called calibration.

Translation and near-far disparity also cannot be fully determined from angular velocity alone. An IMU can supplement image estimation, but does not eliminate the need for a scene model and synchronization. The basic version does not assume an IMU; a device extension should be implemented only after obtaining the required data, calibration, and official time semantics. Missing fields should remain missing; an “measured” time should not be written back based on what the algorithm expects.

### 12.5.4 Time offset, bias, and calibration

Callback arrival time differs from exposure time. An offset between different time sources can pair a correct angular velocity with the wrong frame; integrating bias can accumulate drift over time. To distinguish the two, independently vary the time offset and constant bias in the teaching model, then examine phase and cumulative error, rather than changing both at once and looking only at the final trajectory.

**Classroom exercise E05:** Audit a table containing frame times, row times, gyroscope samples, and callback times; list the time sources, axes, units, and calibration that need to be checked. For missing items, state the limits of the conclusions that can be supported. Actual EIS initialization, grids, and device logs belong to subsequent platform practice; do not infer the configuration or capabilities of a particular piece of hardware from this chapter’s translation model.

### 12.5.5 Checking clocks and motion models

When combining gyroscope and image data, first establish a common time base. Gyroscope timestamps indicate sample times, while image timestamps may refer to the start or center of exposure or have another meaning; callback arrival time is merely the time of a software-receive event. If a fixed time offset exists, the integration window should be converted according to the calibration relationship; if the clock drifts, it must also be checked over time. Similar timestamp numbers alone are not enough to prove that they correspond to the same physical moment.

Check axes and projection separately. Apply a small rotation in a known direction and compare the direction of static points in the image with the prediction to check the sign and the camera-to-gyroscope rotation. Angular velocity units of rad/s and deg/s must not be mixed, and the integration interval must use consistent seconds. If camera motion includes translation and depth variation, a model based only on angular velocity will leave disparity, which is not necessarily a synchronization error. In diagnosis, vary time offset, bias, axes, and scene model separately to avoid mixing all causes into a single final curve.

A row-level experiment must specify the time and pose for each row, while a frame-level experiment uses the prescribed representative time. Both use the same input, target crop, and display, then compare row residuals and sampling errors. The basic version discusses models and hand calculations only; it does not simulate a complete lens or real readout, and research results must not be written back as though device calibration were complete. Real deployment also requires checking exposure intervals, readout direction, lens parameters, OIS state, IMU extrinsics, and clocks; missing items should be retained as data still needed for the next step.

A rolling-shutter model also requires exposure integration, not just row start times. If pose continues to change throughout a row’s exposure, a representative-time transform can reduce geometric skew but cannot recover motion blur already integrated into the image. Short and long exposures may have different sharpness even when their row start times are the same. Research experiments should distinguish pose differences between rows, within-row integration, and inter-frame displacement, changing one factor at a time before combining them. Straightening lines alone is not enough to prove that detail has been recovered; fixed edge profiles and images shown at the same scale can supplement this limited check.

## 12.6 Online/offline stabilization and temporal consistency evaluation

### 12.6.1 Target trajectory and residual jitter

At a fixed frame rate, the teaching high-frequency proxy is the mean square of the second difference of the background trajectory:

$$
J(q)=\frac{1}{K-2}\sum_{k=1}^{K-2}\left(q_{k+1}-2q_k+q_{k-1}\right)^2,\qquad K\geq3.\tag{12-6}
$$

The unit is pixels²; if the frame rate changes, this cannot be called physical acceleration without conversion. It is not a complete perceptual stabilization score and does not cover rotation, distortion, cropping, or intent. Endpoints participate only in adjacent differences; no extra frames are invented. The basic version scores actual compensation using trajectories from real content, rather than using only the algorithm’s own s score.

For q=[0, 3, 0, 3, 0], J=36; for the centered window s=[0, 1, 2, 1, 0], J=4/3; for the causal array, J=4.27734375. These values come from the definition of a small array and are not device performance. A lower J must also meet intent and field-of-view requirements. See the teacher materials for actual L12 results, drift, and failures.

### 12.6.2 Background, foreground, and intent

The original/stabilized comparison uses the same time, frame rate, display, and crop; speed must not be changed independently to make stabilized video look smoother. Background jitter, genuine person motion, and model mismatch are examined separately. The basic metrics include intent trajectory MSE, estimated cumulative error, common-crop image error, and minimum coverage; there is also a frame-by-frame regional table for the background and fixed foreground bands. Independent foreground motion is checked using stage diagrams and fixed regions; its reasonable movement is not directly penalized as camera jitter.

For handheld video without a ground-truth trajectory, a fixed-background proxy and observation at the same time can be used, but ground-truth error for generated content cannot be filled in. The raw camera-motion estimate should not automatically be treated as a real reference either. If a plan’s target curve is smooth but the background still jumps, first check estimation error and compensation sign; if the background is stable but the foreground is distorted, check the model and local resampling.

### 12.6.3 Information available online and latency

A centered window uses one future frame, while causal filtering uses past state and the current frame; their information sets differ. A full-file runner is an offline tool, even if its causal function does not read future data, and does not constitute a real online camera deployment. A report may state “inputs available to the causal rule, ” but must not directly claim “zero-latency smartphone operation has been validated.”

Separate resources for look-ahead waiting, capture and requests, processing kernel, queues, display, and input/temporary buffers. L12 records one frame of RGB float32 model bytes and the extra look-ahead frames for a centered window; it cannot be used to infer actual Python memory use. Stabilization, field of view, intent, and latency should be considered together; future frames are not a cost-free algorithmic advantage.

### 12.6.4 Failures, resources, and reproduction

Explore development scenes a, then freeze the search and cropping before validating on new textures, panning, and weak textures. Retain failed frames; cumulative rollback may affect subsequent trajectories, so check the entire period. If thresholds are changed and a rerun is performed, create a new version rather than overwriting the old failures. Save the original input, ground truth, estimates, target, compensation, and validity map separately to facilitate review.

Further reading [R12-1] uses constrained optimization for camera paths; the center mean and exponential smoothing in this chapter are only a hand-computable foundation and do not implement its L1 optimization. Further research on learning-based stabilization, gyroscope fusion, and real EIS is listed separately. P03 receives the video motion and timing card; the complete pipeline, power consumption, and device measurements are added in Chapters 15/17, while Chapter 13 defines a separate video restoration objective.

### 12.6.5 Complete Timing Report and Acceptance

A complete report can give δ, estimated q, target s, compensation c, valid coverage, and failure status for each frame, then summarize J, intent error, common-crop error, and minimum coverage by sequence. The summary must not include only successful frames; fallback on weak texture affects the timing of the entire sequence and may also increase subsequent drift. Report the upper bound using known q separately; it tests the path and sampling, not successful image estimation. If matching logs for the original video were generated for diagnosis, they should not be recorded as inputs on which it actually depends.

Record look-ahead waiting and processing time separately: one future frame in a centered window is an information cost, kernel time is a computational measurement, and queues and display are system costs. Even if an offline file tool's causal function does not read future frames, that does not demonstrate online threading, buffer release, or end-to-end completion. State the memory model in terms of input RGB, additional look-ahead, state trajectories, and temporary remapping images; tightly packed float32 bytes cannot stand in for Python objects or mobile RSS.

Final acceptance should first confirm the hand-computed arrays, signs, and coverage, then examine failures in each scene and independent validation, and only afterward discuss real devices. Reproducible quality files should save input hashes and frozen configurations, with timing saved separately along with the environment and repetitions. If a new pan or foreground causes search/model failure, state the transfer limitations clearly. P03 The interface and resource measurements in Chapters 15/17 can build on these records; a research plan can add a model based on current evidence, but cannot skip validation of real-time performance and input capabilities.

Deterministic reproduction and performance repetitions are different. The same input hash and configuration should yield the same trajectory, mask, and quality table; processing time requires warm-up and repetitions, and environmental load may vary. Running a deterministic process twice does not increase the number of real scenes, but can reveal hidden randomness or state that was not reset. Only different seeds and new pans provide limited independent validation. With quality and resource files separated, readers can first check the mathematics and behavior, then remeasure timing on their own devices; a single-kernel ranking for T0 cannot be generalized to end-to-end mobile video or power-consumption rankings.

Also check that output frame numbers correspond one-to-one with input frames. Waiting for future frames in a centered window does not mean deleting the current frame, and causal fallback does not mean reusing the previous time label. If frames are omitted or mislabeled in a same-time comparison, both trajectory metrics and visual inspection may be misleading. Preserve frame numbers, reference times, compensation, and failure status so readers can verify the input conditions for every output and avoid having a smooth curve conceal errors on the timeline.

**Worked example 12-13: Device example—frame duration, rolling shutter, and hardware OIS/EIS on Pixel 11 Pro XL (`kodiak`).** In Android Camera2, `SENSOR_FRAME_DURATION` and `SENSOR_TIMESTAMP` report sensor readout spacing in nanoseconds, and `SENSOR_ROLLING_SHUTTER_SKEW` reports the first-to-last row readout span. First check the nominal teaching case: at 30 fps (`33.333 ms` period) with horizontal background positions `q = [0, 3, 0, 3, 0]` pixels, the peak inter-frame displacement of `3` pixels corresponds to `3 / 0.033333 ≈ 90 px/s`, and Equation (12-6) yields second differences `[−6, 6, −6]` and `J = (36 + 36 + 36) / 3 = 36 px²`, matching Section 12.6.1. Now compare against a real Camera2 `[30, 30]` fps capture on **Google Pixel 11 Pro XL (`kodiak`, Camera 0, `640×480` lossless `I420`, `SENSOR_INFO_TIMESTAMP_SOURCE = REALTIME`)**: across 120 frames (`0` dropped) in handheld static take `12A_static_off` (`OIS OFF`, `EIS OFF`), measured `SENSOR_TIMESTAMP` spacing is **`33.3409 ± 0.00001 ms`** (`29.993 fps`), `SENSOR_ROLLING_SHUTTER_SKEW` is **`3.845 ms`** across `480` rows (**`8.03 µs/row`** over `479` intervals — `2.5×` faster than the `20 µs/row` teaching assumption in Worked Example 12-12), and raw handheld acceleration jitter is **`J_2d = 0.5208 px²`**. Enabling Camera2 hardware `LENS_OPTICAL_STABILIZATION_MODE = ON (1)` and `CONTROL_VIDEO_STABILIZATION_MODE = PREVIEW_STABILIZATION (2)` in take `12C_static_ois_eis` cuts `J_2d` by **`142.7×`** to **`0.0037 px²`** and attenuates gyro-to-image transfer gain by **`66.9%`** (`548 → 181 px/rad`), at a measured pipeline cost of **`+23.98 ms`** extra callback arrival latency (`56.37 → 80.35 ms` after `SENSOR_TIMESTAMP`). Classroom question: If the frame rate doubles to 60 fps (`16.667 ms`), how do the pixel-per-second velocity for the same pixel displacement and the nominal one-frame lookahead time change?

### 12.6.6 Real-Device Empirical Study: Google Pixel 11 Pro XL (`kodiak`)

**In plain terms.** Four 4-second handheld clips with gyroscope data compare stabilization methods. A centered filter that waits for two future frames keeps an intended pan while removing most of the shake and losing almost no field of view; a filter with no lookahead lags behind the pan, and freezing the image destroys the pan altogether. The gyroscope matches image motion only when both use the same clock, and image-based estimation fails when a moving hand fills much of the frame, whereas the gyroscope does not. Hardware OIS+EIS removes far more shake (about 143×) but adds about 24 ms of latency.

To test every Chapter 12 mechanism end-to-end on real mobile hardware using 100% public Android APIs (`Camera2` + `SensorManager.TYPE_GYROSCOPE`), we recorded four 4-second (`120`-frame, `640×480` lossless `I420`) handheld clips at locked `[30, 30]` fps on **Google Pixel 11 Pro XL (`kodiak`, Camera 0, `f_px = 445.1 px` at `640×480`)** with concurrent **`396.1 Hz`** hardware gyroscope logging on the shared `REALTIME` (`CLOCK_BOOTTIME`) clock (Table 12-1):

*Table 12-1: Measured real-device stabilization clips on `Pixel 11 Pro XL` (`kodiak`, Camera 0, `640×480`, `396.1 Hz` gyroscope): OIS/EIS mode, frame timing, exposure, rolling-shutter skew, callback latency, raw 2-D jitter `J_2d`, and gyro–optical agreement `r_y`.*

| Clip | Camera2 OIS / EIS | Measured FPS (`Δt` ms) | Exposure (ms) / ISO | RS Skew (ms) | Callback − Sensor TS (ms) | Raw `J_2d` (`px²`) | Gyro–Optical `r_y` |
|---|---|---|---|---|---|---|---|
| `12A_static_off` | `OFF (0)` / `OFF (0)` | `29.993` (`33.341`) | `6.64` / `324` | `3.845` (`8.03 µs/row`) | `56.37` | **`0.5208`** | **`+0.9784`** |
| `12B_pan_off` | `OFF (0)` / `OFF (0)` | `29.993` (`33.341`) | `9.96` / `126` | `3.845` (`8.03 µs/row`) | `58.31` | **`0.2023`** | **`+0.9951`** |
| `12C_static_ois_eis` | `ON (1)` / `PREVIEW (2)` | `29.993` (`33.341`) | `33.25` / `57` | `3.845` (`8.03 µs/row`) | `80.35` | **`0.0037`** | `+0.6035` |
| `12D_fg_motion_off` | `OFF (0)` / `OFF (0)` | `30.014` (`33.318`) | `11.10` / `181` | `3.845` (`8.03 µs/row`) | `60.26` | `186.24`* | `+0.2162`* |

*\*In `12D_fg_motion_off`, an independently moving foreground hand occupies >40% of the frame, pulling global optical estimation away from the true camera trajectory (`396.1 Hz` gyroscope `J_2d = 0.264 px²`).*

![Real-device video stabilization on Google Pixel 11 Pro XL (kodiak, 640×480 @ 29.993 fps)](../figures-en/ch12/ch12_real_kodiak_trajectories_and_smoothing.png)

*Figure 12-6: Real-device video stabilization on Google Pixel 11 Pro XL (`kodiak`, `640×480` @ `29.993 fps`). (a) Static handheld aim (`12A` OIS/EIS OFF vs. software causal/centered smoothing vs. `12C` hardware OIS+EIS ON, cutting `J_2d` by 143× at +24.0 ms latency). (b) Smooth handheld pan (`12B`, `110.2 px`): centered 5-pt (`L=2`, `66.7 ms` lookahead) preserves pan intent with `98.9%` FoV, causal `a=0.10` (`0 ms`) incurs `32.3 px` peak lag (`90.7%` FoV), and false freezing (`s=0`) hits `J=0` while discarding `26.4%` FoV (`87.6 px` intent RMSE). (c) Stabilization–FoV–lookahead Pareto curve on `12B`. (d) Representative upright frames from `12A`–`12D` (yellow dashed box marks `12B` causal `a=0.10` common crop).*

Four quantitative lessons emerge directly from Figures 12-6 and 12-7:

1. **Pan intent vs. causal lag and false freezing (`12B_pan_off`, Worked Example 12-8):** Across the `110.2 px` (`7.44°`) handheld pan, a centered 5-point filter (`L = 2`, `66.7 ms` lookahead) cuts `J_2d` by **`77.6%`** (`0.2023 → 0.0453 px²`) while retaining **`98.9%`** of the `640×480` frame (`638×476`, max compensation `2.6 px`). A zero-lookahead causal filter with `a = 0.10` cuts `J_2d` by **`94.0%`**, but builds **`32.3 px`** of steady pan lag, shrinks the common crop to **`90.7%`** (`633×440`), and doubles pan intent RMSE (`14.45 px` vs. `6.88 px`). Freezing the output (`s_k = 0`) achieves `J = 0` yet destroys the pan (`87.60 px` RMSE) and discards **`26.4%`** of the image (`613×369`, `73.6%` FoV).
2. **Camera–IMU clock synchronization and wrist-pivot parallax (Sections 12.1.4 & 12.5.3–12.5.5):** Integrating the `396.1 Hz` gyroscope between `SENSOR_TIMESTAMP + exp/2 + skew/2` mid-exposure times achieves Pearson correlation **`r = +0.9784`** on `12A` and **`r = +0.9951`** on `12B`, peaking sharply at **`Δt = 0 ms`** (Figure 12-7b). Substituting software `callback_arrival_elapsed_ns` (`+50.6 ms` late from mid-exposure) drops `12A` correlation to **`r = +0.7284`**. Moreover, the empirical optical-to-gyro slope (`548 px/rad` in `12A`, `686 px/rad` in `12B`) exceeds pure focal-length rotation `f_px = 445.1 px/rad` because handheld wrist pivoting adds real 3D camera translation over close desk targets.
3. **Foreground majority pull and robust-estimator breakdown (`12D_fg_motion_off`, Worked Example 12-3):** When the moving hand covers >40% of the frame, both full-frame L1 (`r = −0.392`, cumulative drift `−493 px`) and 70%-trimmed L1 (`r = −0.411`, `−486 px`) fail simultaneously because trimming only the worst 30% of pixels cannot reject a >40% moving foreground—compounded by continuous AF focus breathing (`2.96 → 7.69 D`) blurring the background chart. Throughout the clip, the synchronized gyroscope remains completely immune (`±12 px` equivalent camera tremor, `J_2d = 0.264 px²`).
4. **Hardware OIS+EIS trade-offs and companion `video.py` verification:** Enabling `OIS ON + PREVIEW_STABILIZATION` (`12C`) reduces `J_2d` by `142.7×` and allows AE to lengthen exposure (`6.64 → 33.25 ms`) and lower ISO (`324 → 57`) for cleaner video, while adding `+23.98 ms` to callback arrival latency (`56.37 → 80.35 ms`). Running `companion.chapter_12.video.stabilize()` directly on an 18-frame `40×40` real `12A` checkerboard crop succeeds with `J: 0.875 → 0.028` (causal `k = 0.25`) and `0.027` (`lookahead = 2`) over common crop `(1, 1, 39, 39)` (`90.25%` FoV), while `registration.estimate()` cleanly rejects `12A`'s blank cubicle trim (`texture = 0.00965 < 0.01`, `success = False`).

![Gyroscope synchronization, clock-offset audit, foreground mismatch, and real Camera2 timing on Pixel 11 Pro XL (kodiak)](../figures-en/ch12/ch12_gyro_sync_clock_and_fg_mismatch.png)

*Figure 12-7: Gyroscope synchronization, clock-offset audit, foreground mismatch, and real Camera2 timing on Pixel 11 Pro XL (`kodiak`). (a) Inter-frame optical displacement vs. synchronized `396.1 Hz` gyroscope rotation (`r = 0.9784` in `12A`, `0.9951` in `12B`; slope above `f_px = 445.1 px/rad` reveals wrist-pivot translation). (b) Clock-offset sweep confirming peak alignment at `Δt = 0 ms` on `SENSOR_TIMESTAMP` vs. sharp correlation loss (`r = 0.728`) when using `callback_arrival_elapsed_ns`. (c) `12D` moving foreground hand breaking both full-frame and 70%-trimmed L1 matching alongside AF focus breathing (`2.96 → 7.69 D`), while the gyroscope tracks true camera motion. (d) Measured `3.845 ms` rolling-shutter readout (`8.03 µs/row`, `0.49 / 0.42 px` max skew in `12A`/`12B`), exposure, `33.341 ms` frame period, and OIS+EIS latency cost.*

## Chapter Summary and Comprehension Check

Stabilization starts by deciding which motion to keep: a deliberate pan is intent, whereas handheld shake is not. Inter-frame motion is estimated from features or optical flow with robust costs, accumulated into a trajectory, smoothed into a target trajectory, and the difference is applied as compensation by inverse sampling. Offline centered windows can use future frames; causal filters must balance smoothness against responsiveness without lookahead. Compensation shifts each frame's valid region, so a common crop costs field of view. Rolling shutter makes different rows correspond to different times, and gyroscope data helps only after time offset, bias, and coordinate mapping are calibrated on a common clock. Evaluation reports residual jitter, intent error, coverage, failures, and latency together; on the real device, hardware OIS+EIS cuts measured jitter by about 143× but adds about 24 ms of latency.

After completing this chapter, answer the following without looking at the text:

1. What type of motion is being estimated, and does the target trajectory preserve the intended pan?
2. Are the accumulation and compensation directions correct?
3. Are future frames (lookahead), cropping, and failures accounted for in the cost?

## Homework

Table 12-2 indexes the classroom exercises; see the corresponding sections in the main text for details.

*Table 12-2: Chapter 12 classroom exercise index (E02/E03 are combined into one exercise in the main text).*

| Exercise | Location | Key task | Assessment |
|---|---|---|---|
| E01/Classifying motion sources | 12.1 | For subject motion, background translation, different near/far motion, and rapid row-wise deformation, write down candidate causes and distinguishing checks | Scope of global-translation representation |
| E02 Centered-window hand calculation | 12.3 | Hand-calculate two arrays and the compensation, labeling the frames used at each step | An offline centered window does not mean zero latency |
| E03 Causal hand calculation | 12.3 | Use the same problem statement and label the inputs available under the causal rule | Causal processing has no look-ahead but does have lag |
| E04/Comparing crops | 12.4 | Correct a comparison that uses each method’s most favorable crop; use a common fixed crop and report full-frame coverage | Evaluation contract |
| E05/Timing-source audit | 12.5 | List the timing sources, axes, units, and calibration that need checking | Limits of the conclusions |

For advanced undergraduate work, assign H01–H06 according to the course; for graduate work, add H07–H08. Table 12-3 lists the homework problems.

*Table 12-3: Chapter 12 homework problems (H01–H06 core; H07–H08 research extensions).*

| Question | Problem |
|---|---|
| H01/Concept | Distinguish increments, cumulative motion, the target, and 3D camera motion; explain the model limitations for foreground motion/disparity. |
| H02/Calculation | Given q=[0, 3, 0, 3, 0], calculate centered-window s/c while preserving the endpoints, then calculate a=0.5 causal array and look-ahead for 30 fps. |
| H03/Calculation | For 640×480, find the single-frame (+12, +8) and the whole-sequence intersection ratio for x±12/y±8; explain the kernel and scaling costs. |
| H04/Concept | Why can low- and high-frequency changes still harm pans, field of view, and geometry? Explain the future inputs required by a centered window. |
| H05/Concept | Give two causes and distinguishing checks for foreground pull, black borders/breathing, and rapid row-wise deformation. |
| H06/Design | Freeze the estimation, reference, trajectory, boundary, cropping, display, metrics, validation, and latency for the original video, centered-window, and causal approaches. |
| H07/Research | Sweep causal coefficients and look-ahead, select based on stability/intent/cropping/latency, and validate on new trajectories. |
| H08/Research | Define a row-time and gyroscope-coordinate model, independently perturb time offset or bias, compare frame-level and row-level approaches, and list the calibration needs for real deployment. |

### Assigned trajectory and coverage functions

Implement [the video student interface](../companion/chapter_12/video.py): causal/windowed path smoothing, largest supported common rectangle and image-only stabilization using Chapter 8 registration. A two-point sign check precedes any sequence: content+3 needs forward−3 and inverse+3. Submit estimated/desired paths, compensation, failure status, masks, fixed-crop error and full-frame coverage. Add a moving foreground or weak-texture transfer and preserve its failure.

L12 accumulates adjacent-frame estimates, holds the cumulative position on failed matching and keeps centered endpoints. T13 instead matches every frame to frame zero, raises on unreliable matching, defaults to causal coefficient .25, and uses shortened symmetric windows at endpoints for lookahead. Its lookahead 2 route waits two nominal frames, 66.667 ms; its largest rectangle is a descriptive output, not permission to compare each method on a different crop. For comparison, fix a common rectangle across both method mask stacks and retain full coverage. These different defaults must remain visible in reports.

A failed T13 match needs an explicit segmentation/recovery policy before continued processing; do not silently switch to known transforms. Generated truth paths enter evaluation only. The whole-file runner does not test online queues or device timing. Temporal proxy J uses pixels² at fixed frame rate; dividing displacement by measured seconds gives velocity, while physical acceleration needs a second time derivative.

## Lab L12: Trajectories, Remapping, and Field of View/Latency

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 12:
- [`video.py`](../companion/chapter_12/video.py) — T13 translation trajectories, causal/noncausal path smoothing (`smooth_path`), largest valid common crop (`common_crop`), and image-only stabilization (`stabilize`), built on [`registration.py`](../companion/chapter_08/registration.py) and [`motion.py`](../companion/chapter_08/motion.py).
- [`capture_ch12.py`](../companion/chapter_12/capture_ch12.py) + [`Ch12VideoRunner.java`](../companion/common/android_app/src/com/book/camcapture/Ch12VideoRunner.java) — live Android Camera2 + `SensorManager.TYPE_GYROSCOPE` 30 fps capture harness (`12A` static OFF, `12B` pan OFF, `12C` OIS+EIS ON, `12D` moving foreground OFF) using 100% standard public Android APIs.
- [`analyze_ch12.py`](../companion/chapter_12/analyze_ch12.py) — full real-device trajectory, smoothing/crop Pareto, gyro clock-offset audit, foreground-pull breakdown, and figure generator (produces Figures 12-6 and 12-7).
- [`run_lab_l12.py`](../companion/chapter_12/run_lab_l12.py) — offline & real-device 8-check Lab L12 verification runner (executes directly on the lightweight repository CSVs/JSONs and compact `ch12_kodiak_compact.npz` crop pack without requiring the raw `I420` video binaries).

**Real-device dataset (`ch12_kodiak`, Google Pixel 11 Pro XL):** The complete 4-take lossless `640×480` `I420` + `396.1 Hz` gyroscope archive (`ch12_kodiak_dataset.tar.gz`, `121 MB`) plus summary CSVs, report, and figures is hosted on Google Drive: [Chapter 12 Dataset Folder (`ch12_kodiak`)](https://drive.google.com/drive/folders/108xfJjkhSF82JUrI-zpdCAW68ku9iSyB). Lightweight trajectory CSVs, ablation tables, JSON summaries, and `ch12_kodiak_compact.npz` (`636 KB`) are checked directly into `english/data/captures/ch12_kodiak/`.

### L12.1 Inputs and Fixed Rules

Lab L12 combines two complementary tracks:
1. **Deterministic T13 baseline (`video.py`):** 18-frame synthetic translation sequence (`24×32`, 30 fps) with known ground-truth trajectory, causal (`k = 0.25`, `0 ms` lookahead) vs. centered (`lookahead = 2`, `66.67 ms`) smoothing, strict valid-mask propagation, and largest valid common crop.
2. **Real-device `ch12_kodiak` verification (`run_lab_l12.py` & `analyze_ch12.py`):** Four 120-frame (`4.0 s` @ `29.993 fps`) handheld clips on Pixel 11 Pro XL (`12A` static OFF, `12B` pan OFF, `12C` OIS+EIS ON, `12D` moving foreground OFF) with synchronized `396.1 Hz` gyroscope logs on the `REALTIME` clock. Ground-truth optical motion is unavailable in real video; instead, synchronized hardware gyroscope rotation serves as an independent physical camera-motion proxy while explicitly documenting wrist-pivot translation and near-scene parallax.

### L12.2 Three-Hour Procedure

1. **Protocol and hand calculation (20 min):** Verify Equations (12-1)–(12-6), two-point sign convention (`+3` shift → forward `−3` / inverse lookup `+3` in `registration.remap`), and `640×480` intersection cropping (`616×464`, `93.04%`).
2. **Capture or download real handheld clips (35 min):** Either record your own 4 takes on an attached Android device with `capture_ch12.py`, or download `ch12_kodiak_dataset.tar.gz` from Google Drive (or run directly on the checked-in offline bundle in `english/data/captures/ch12_kodiak/`):

```sh
# Optional live Android capture (4 takes, ~4 s each @ 30 fps + 396 Hz gyro)
PYTHONPATH=english python3 -m companion.chapter_12.capture_ch12 --take 12A --install-apk
PYTHONPATH=english python3 -m companion.chapter_12.capture_ch12 --take 12B
PYTHONPATH=english python3 -m companion.chapter_12.capture_ch12 --take 12C
PYTHONPATH=english python3 -m companion.chapter_12.capture_ch12 --take 12D
```

3. **Run T13 baseline and offline real-device Lab L12 verification (45 min):**

```sh
# T13 synthetic translation stabilization baseline
PYTHONPATH=english python3 -m companion.chapter_12.video --output /tmp/ch12-video

# Full 8-check offline + real kodiak Lab L12 verification
PYTHONPATH=english python3 -m companion.chapter_12.run_lab_l12 --data-dir english/data/captures/ch12_kodiak
```

*(If you downloaded or captured the raw `*_frames_i420.bin` clips, regenerate all CSVs, reports, and Figures 12-6 / 12-7 with `PYTHONPATH=english python3 -m companion.chapter_12.analyze_ch12`.)*

4. **Evaluate trade-offs and failure modes (50 min):** Compare causal (`a = 0.50, 0.25, 0.10`) vs. centered (`L = 1, 2, 4, 7`) vs. false freeze (`s = 0`) on `12A` and `12B`, audit hardware `OIS+EIS` (`12C`) jitter reduction vs. `+24.0 ms` latency cost, reproduce the camera–IMU clock-offset sweep (`Δt = 0 ms` vs. `callback_arrival_elapsed_ns`), and inspect the `12D` foreground majority-pull breakdown and `12A` weak-texture rejection.
5. **Report (30 min):** Submit the motion/timing card, trajectory and FoV-Pareto plots, clock-offset audit, failure logs, and reproduction commands.

### L12.3 Submission and Evaluation

Submit 2–3 pages of Markdown, a motion/timing card, estimation and target curves, same-time comparisons, coverage/cropping tables, clock-offset and foreground-mismatch failure audits, lookahead/processing latency accounting, one single-variable ablation, and the exact commands used. Grading rubric: Problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%. Research groups may extend `analyze_ch12.py` to row-level rolling-shutter compensation (`8.03 µs/row`) or gyro-fused homography stabilization, but may not omit failures, common-crop FoV cost, or shooting intent.

## Project Starting Points and Key Terms

The video motion and timing card records direction, reference time, target intent, available frames, interpolation, cropping, mismatch, and latency. P03 reuses the interface and records; P04 can investigate causal trajectories and synchronization.

Table 12-4 lists the key terms and abbreviations introduced in this chapter.

*Table 12-4: Key terms and abbreviations in Chapter 12.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Inter-frame motion | δ | Image motion between consecutive frames |
| Cumulative trajectory | q | Composition of inter-frame motion under a specified reference |
| Target trajectory | s | Motion intended to be preserved in the output, such as a pan |
| Compensation | c | Correction that moves content from the cumulative to the target trajectory |
| Lookahead | — | Number of future input frames that must be awaited |
| Causal filter | — | Filter that uses only past and current frames |
| Inverse sampling | — | For each output pixel, sampling the corresponding input location |
| Valid coverage / common crop | — | Locations with real sampling support after remapping; their intersection across the sequence |
| Rolling shutter | — | Readout in which different rows correspond to different times |
| OIS / EIS | Optical / electronic image stabilization | Physical lens or sensor shift versus digital crop-and-warp |
| Gyroscope time offset | — | Clock difference between gyroscope samples and frame exposure times |
| Intent error | — | Deviation of output motion from the intended trajectory |

## References and Further Reading

[R12-1] Grundmann, Kwatra, and Essa, *Auto-Directed Video Stabilization with Robust L1 Optimal Camera Paths*, CVPR, 2011. Used to distinguish estimation, path design, and output constraints; the paper's optimizer is not reproduced.

See the [Companion Code Index](../companion/README.md), the [Chapter 12 Real-Device Stabilization Report](../data/captures/ch12_kodiak/CH12_REPORT.md), and the [Chapter 12 Google Drive Dataset Archive (`ch12_kodiak`)](https://drive.google.com/drive/folders/108xfJjkhSF82JUrI-zpdCAW68ku9iSyB).
