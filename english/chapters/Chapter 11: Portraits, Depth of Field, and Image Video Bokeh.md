# Chapter 11: Portraits, Depth of Field, and Image Video Bokeh

Once the person has been segmented, why do colored halos still appear along the hair edges, why does the background look unnatural through the glasses, and why does movement leave a trailing outline? These problems arise from different information gaps: class labels do not tell us each pixel’s coverage, depth does not tell us the colors of hidden background areas, and stable labels may lag behind actual motion. This chapter establishes a verifiable bokeh workflow using two linear RGB layers and given labels, then explains why this workflow cannot replace a complete optical or automatic portrait system.

**Learning objectives**

1. Distinguish segmentation, depth, alpha, and optical depth of field, and explain their sources, scales, and uncertainty.
2. Use a fixed depth-to-radius rule to compare whole-image masks with layered processing, and identify failures involving color mixing at edges, occlusion, and hidden regions.
3. Evaluate the subject, background, fixed boundary band, and short sequences, while also recording stability, latency, and resource use.

Allocate 15/20/15/20/10/10 minutes to the six theory sections, totaling 90 minutes; Allow 60–90 minutes of reading. Core L11 takes approximately 3 hours; depth buckets and temporal transfer add 1 hour. Core scope is layered filtering and a boundary failure; optical calibration and automatic matting remain advanced extensions. In undergraduate week 11, selected concepts from this chapter and Chapter 12 share one 90-minute session, with 45 minutes for each chapter. Prerequisites are Chapter 2 on depth of field, Chapter 3 on linear filtering, Chapter 7 on evaluation, and Chapter 10 or an equivalent introduction to depth.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_11/`](../companion/chapter_11/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_11)) — core modules [`portrait.py`](../companion/chapter_11/portrait.py); lab runner [`run_lab_l11.py`](../companion/chapter_11/run_lab_l11.py); device capture and analysis [`analyze_ch11.py`](../companion/chapter_11/analyze_ch11.py) and [`capture_ch11.py`](../companion/chapter_11/capture_ch11.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch11_kodiak/`](../data/captures/ch11_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 11 real-device report](../data/captures/ch11_kodiak/CH11_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 11 dataset folder (`ch11_kodiak`)](https://drive.google.com/drive/folders/1Wrgoc89V_sH9aS1w6jiGMRSAHu7yX0q7) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 11.1 Optical Depth of Field and Synthetic Bokeh

### 11.1.1 Focus and Defocus

Focusing causes points near the specified distance to form smaller image spots on the sensor; as the distance from that plane increases, the spots grow. The discussion of depth of field in Chapter 2 depends on focal length, aperture, distance, and the acceptable-sharpness criterion. Depth of field is not an instruction to uniformly blur a patch of background; it is a range determined jointly by imaging geometry and task tolerance.

Synthetic bokeh starts from an image that has already been sampled and changes its displayed appearance based on depth or labels. It can vary the blur strength, but it cannot automatically obtain the complete colors and occlusion relationships of every three-dimensional surface from a single image. Calling a computational result a “shallow depth-of-field effect” can describe the task, but does not mean that it reproduces all the bokeh of a particular lens. First define the instructional goal to avoid conflating appearance, optics, and reconstruction accuracy in a single metric.

### 11.1.2 Optical and Synthetic Kernels

An ordinary box or Gaussian kernel is a local average defined in the image domain. Actual defocus point spread is also affected by aperture shape, aberrations, position, and occlusion. Different point spread functions produce different highlight shapes and edges. The basic method uses an equally weighted box kernel to make color mixing easy for students to identify; the kernel shape itself is not a calibration of a real lens.

**Worked example 11-1: The same kernel does not mean the same optics.** Suppose two regions have the same depth, but one is occluded by the foreground while the other is fully visible. Applying the same kernel to them directly may produce different errors. The kernel specifies how to mix the input; it cannot determine which inputs come from the same visible surface. Optical bokeh and image post-processing have different information conditions, so any comparison must state whether the reference is a physical photograph or an instructional rendering.

### 11.1.3 Subject and Background Tasks

A portrait effect typically requires the subject’s key structures to remain clear, the background to be processed at a specified strength, and the boundary blending to look natural. These three goals do not necessarily align. Increasing the radius may soften the background, but also amplify edge contamination; strongly protecting the subject may leave background holes that should have been blurred. Looking only at whether the background is blurrier misses the task requirements for eyes, hair, and transparent regions.

Before inspection, specify the subject, background, and fixed boundary band. Within the subject, examine linear error or detail; at the boundary, examine color intrusion and contours; in the background, examine the difference from the specified bokeh target. For real portraits without a complete reference, use consistent display and cropping, and specify the observation task. Do not let the overall mean conceal the failure of a critical hair strand simply because most of the image is background.

### 11.1.4 Reference and Model Scope

The reference for L11 is generated independently from complete foreground and background layers and alpha, with the background blurred before compositing in a common linear domain. It is a reference for the specified two-layer model, not a complete ground truth for real bokeh. The basic method sees only the observed image and the given labels; it does not access the complete hidden background. This information gap is an important part of the experiment. Do not secretly give a candidate method the complete background and then claim that single-image reconstruction succeeded.

Figure 11-1, [Three types of labels](../figures-en/ch11/label-information.svg), separates category, distance, and coverage. **Classroom exercise E01:** For the person’s clothing, hair strands, and glasses, state what labels can tell us at each of these three kinds of locations. If students answer only “they are all foreground, ” ask whether a pixel can contain both the person and the background, and whether transmission through glasses is equivalent to binary coverage.

![Three types of labels](../figures-en/ch11/label-information.svg)

*Figure 11-1: Three types of labels. Category, distance, and coverage are separated.*

### 11.1.5 Inspection References and Task Tolerances

In class, first show three goals for the same input: soften only the background, preserve hair structure, and simulate a specified optical kernel. They require different references and tolerances. Background softening can be described through limited observation; protecting hair strands requires a fixed narrow-edge band; matching optics requires a lens and a capture reference. Do not rename the success metric for one goal and use it for another. The two-layer box-kernel experiment mainly supports reasoning about processing order and information boundaries; it does not cover every aspect of appearance.

If the reference comes from a long-lens or large-aperture photograph, it also requires the same pose, time, color, viewpoint, and focus; it cannot automatically serve as pixel-level ground truth. Differences in subject motion, depth of field, and illumination all contribute to error. A synthetic reference makes these conditions easier to standardize, but lacks real hair, transparency, and mirror-like phenomena. It is more assessable to report both the instructional aspects that can be checked precisely and the aspects still missing for real tasks than to describe all outputs as “natural bokeh.”

Task tolerances can be specified by region: background must not intrude into key subject structures, boundary color error must stay below a limit, the background must achieve the prescribed kernel effect, and temporal latency must not exceed its limit. Freeze the thresholds based on development inputs and task requirements, and retain failures in validation. This evaluation does not capture the entirety of subjective appearance, but it turns a broad goal into verifiable classroom evidence, showing students which behavior a given change improved.

## 11.2 Portrait Segmentation, Matting, and Sources of Depth

### 11.2.1 Class Masks and Boundaries

Semantic segmentation answers “what class does this location belong to?” A binary portrait mask can represent person versus non-person. A class boundary is not necessarily the same as a sampling mixture boundary: a fine hair strand may be smaller than a pixel, and the pixel may also cover the background; a lens may be labeled as part of the person while still transmitting background light. Even if the class is correct over a large area, local mixture information may still be missing.

Segmentation accuracy does not automatically equal bokeh quality. Misplacing a narrow boundary by one pixel has little effect on the overall pixel proportion, yet may produce a noticeable halo. If an application needs only coarse background replacement, its tolerance differs from that for fine hair compositing. The basic method uses generated labels provided in advance and does not implement an automatic network; if a model or automatic portrait interface is added as an extension, its inputs, outputs, licensing, and evaluation on real tasks must be documented separately.

### 11.2.2 Alpha and Foreground/Background Compositing

In a simplified blending model in linear RGB:

$$
I(p)=\alpha(p)F(p)+\left[1-\alpha(p)\right]B(p),\qquad0\leq\alpha\leq1.\tag{11-1}
$$

F and B are the foreground and background colors, and alpha represents coverage or blending weight in this instructional model. It is not automatically a class probability, nor does it automatically resolve refraction, reflection, or spatially varying transmission. A single RGB image has three values, but determining F and B requires six color values plus one alpha, for seven unknowns in total; without additional conditions, the decomposition is not unique. See [R11-1] for an introduction to natural matting; the basic method does not implement the paper’s linear-system solver.

**Worked example 11-2: Linear compositing.** F=(0.8, 0.2, 0.1), B=(0.1, 0.3, 0.9), alpha=0.25, giving I=(0.275, 0.275, 0.7). When alpha=0, the result is B; when alpha=1, it is F. This calculation can be checked channel by channel, but it does not tell us how to uniquely recover three unknowns from I. Actual estimation requires known regions, priors, additional frames, or other information.

**Reasoning and transfer.** Compute red .25×.8+.75×.1=.275, green .25×.2+.75×.3=.275 and blue .25×.1+.75×.9=.7. The blend belongs to a linear domain. Transfer: construct a different valid F/B pair for the same known alpha and observation.

### 11.2.3 Stereo, Monocular, and Given Depth

Depth represents distance or relative geometry and may come from calibrated stereo, other range measurements, or single-image prediction. The metric depth in Chapter 10 depends on baseline, focal length, matching, and validity; monocular output may provide only relative ordering, have scale ambiguity, or use a particular inverse-depth convention. Although both are called depth, their values cannot be used interchangeably.

The basic method uses positive metric depth for two layers: subject 2 m, background 4 m, and focus 2 m. These are generated labels; they do not mean that this experiment implements automatic depth estimation. If a real monocular model is connected, first check its output scale, direction, valid range, and version. Without scale calibration, do not interpret “0.6” as 0.6 m. Invalid-depth status must also be passed on to the radius calculation and application fallback, rather than passing only a colorized depth visualization.

### 11.2.4 Scale, Labels, and Failure

Category, alpha, and depth answer different questions. They can support one another, but cannot replace one another. alpha=0.3 does not indicate a distance of 0.3 m; depth 2 m does not indicate that the pixel contains only foreground; and the person class does not indicate the hidden background color at that location. Coloring all three outputs with the same heat map does not change their semantics; the data contract should specify their units and ranges.

**Worked example 11-3: Same class, different mixtures.** Both pixels are labeled as person. A is inside clothing, with alpha=1; B is a fine hair strand, with alpha=0.3. Forcing B to 1 completely pastes back its already-mixed observed color, leaving the background color in it; setting A to 0.3 lets the background intrude into the subject.

**Classroom exercise E02:** Work through equation (11-1) by hand, and give two different F/B/alpha examples that produce the same I to demonstrate underdetermination.

### 11.2.5 Why Knowing Alpha Is Still Not Enough

Even when alpha is known, a single pixel still has two unknown RGB values, F and B; three observations are not enough to uniquely determine six color values. For any feasible foreground candidate, one can often construct a corresponding background that satisfies the same blending equation; neighborhood information, known layers, or other priors are also needed. Given coverage resolves part of the blending relationship, but does not automatically provide a complete color decomposition. For a soft pixel, using I directly as F still carries the original background.

A pure scalar example can be used for verification: I=0.5, alpha=0.5, and both F=1/B=0 and F=0.6/B=0.4 are valid. If the background is replaced with another color, the two foreground interpretations produce different results. The inference I=F inside a binary mask applies only when alpha=1 and the model holds; it cannot be generalized to all edges. Hair, transparent lenses, and reflections may require more complex models, and the basic treatment can only retain these information gaps.

Known depth is also insufficient to fill in color. Distance can help determine layer order and radius, but the color of an occluded background remains invisible. Generating observation-consistent counterexamples from the same depth map but with two different hidden backgrounds lets students see the underdetermination directly. Automated models can use learned priors to produce candidates; when evaluating them, the source of generated versus observed content should be labeled. A model returning a complete image does not mean that every pixel has been genuinely recovered.

## 11.3 From Depth to Blur Radius

### 11.3.1 Focusing Distance and Inverse Depth

The basic treatment establishes a teaching radius using the difference in inverse distance; this is not presented as a complete derivation from lens optics:

$$
r(z)=\min\left(r_{\max},\kappa\left|\frac1z-\frac1{z_f}\right|\right),\qquad z>0,\quad z_f>0.\tag{11-2}
$$

z and z_f are in m, κ is in pixel·m, so r is in pixels. The absolute value indicates that defocus can occur on either side of the focus, but it does not include all differences in occlusion between foreground and background. κ, the cap, and the kernel shape are teaching settings and must be recorded. If the image is scaled down by half, the pixel radius must also be adjusted according to the sampling scale; the same value cannot be used at two resolutions and then claimed to produce the same strength.

### 11.3.2 Teaching Radius Rule

**Worked example 11-4: 1/2/4 m.** z_f=2 m, κ=12 pixel·m, and r_max=8 pixels. At z=1, r=6; at z=2, 0; and at z=4, 3. The same linear distance difference does not produce the same radius: 1 and 2 differ by 1 m, while 2 and 4 differ by 2 m, but under this rule they correspond to 6 and 3 pixels. The [depth–radius curve](../figures-en/ch11/depth-radius.svg) in Figure 11-2 marks the focus and the cap.

**Reasoning and transfer.** Inverse-depth differences are |1−.5|=.5, zero and |.25−.5|=.25 m⁻¹. Multiplication by 12 px·m gives 6, 0, 3 px. Transfer: move focus to 4 m and check which layer changes role without claiming a calibrated optical PSF.

![Depth–radius curve](../figures-en/ch11/depth-radius.svg)

*Figure 11-2: Depth–radius curve. Marks the focus and the cap.*

**Worked example 11-5: Capping.** At z=0.5 m, the uncapped value is 12×1.5=18, and the actual value is 8. Capping reduces the support and cost of strong blur, and also changes the appearance; it is not a lossless representation of the physically true radius. Keep κ, the upper limit, and image size the same when comparing methods; otherwise, differences between methods also include changes in strength.

**Reasoning and transfer.** Before the cap, |2−.5|×12=18 px; applying min(8, 18) gives 8. A large-radius cap can hide depth sensitivity while changing blur appearance. Transfer: report uncapped radius and bucket support as separate quantities.

### 11.3.3 Capping and Kernel Selection

Radius, diameter, standard deviation, and kernel width are not interchangeable terms. The basic r=3 corresponds to a 7×7 equally weighted box kernel, with support indices −3…3; r=0 is the original value. A Gaussian kernel with σ=3 requires a separately specified truncation range; one cannot assume that the same 7×7 support makes it equivalent to the box kernel. L11 uses two fixed-distance layers, with zero radius for the foreground and a three-pixel radius for the background, avoiding the introduction of continuous-depth rendering into the basic treatment.

**Worked example 11-6: Resolution and support.** At the original width of 640, r=3; if the image is scaled down by half with the same field of view, the continuous radius should be 1.5 pixels. For an actual integer kernel, the rounding or interpolation method must be specified. In this experiment, the small array uses a fixed r=3; it is not claimed to produce the same visual effect as the same r at arbitrary resolutions. Kernel support changes the range of edge mixing and the number of reads, so it should be an experimental parameter.

### 11.3.4 Uncertain Depth and Fallbacks

When z≤0, or depth is missing or its scale is unknown, Equation (11-2) does not apply. Assigning an extremely large distance directly will strongly blur unknown regions and may intrude into the subject. Conservative protection, a fixed small radius, or reverting to the original image are all definable strategies, but the reason for invalidity must be recorded. Stable display in an application and trustworthy geometry are different metrics; the absence of an error does not mean the depth input is correct.

Near the focus, depth error may cause the radius to jump from zero to a nonzero value; at far distances, depth error has a different effect through the inverse-depth relationship. Research groups can perturb depth independently, then observe changes to the background and boundaries with the same alpha. **Classroom exercise E03:** Complete the three-distance table and specify how invalid depth and relative depth are handled; do not use a small denominator to “fix” a unit problem.

### 11.3.5 Radius Perturbation and Edge Width

For fixed positive depth, the sensitivity of the uncapped radius to depth error is related to 1/z²; errors closer to the camera may cause larger radius changes. But at the focus, the absolute value introduces a directional branch, and at the cap the radius no longer grows linearly, so the same derivative cannot be assigned unconditionally to every pixel. The basic treatment checks several distances using the exact rule; when studying error propagation, distinguish regions near the focus, near layers, far layers, and the capped region.

A change in radius may cause the kernel to cross different boundaries, producing discontinuous changes in its discrete support. If r rounds from 2 to 3, the box kernel changes from 5×5 to 7×7; this is more than a slight adjustment in magnitude. A continuous-radius scheme can reduce jumps through interpolation or multiple kernels, but the method and boundaries must be specified. Saving the radius map alongside depth predictions makes it possible to see whether depth errors actually changed the processing, avoiding reliance on a depth heatmap alone.

The radius, boundary band, and kernel must also be made consistent after image resizing. If one algorithm uses the original size while another first scales the image down by half and then enlarges it, the same numerical radius does not mean the same processing; sampling and effective fine lines also change. This experiment fixes 24×40 and a three-pixel background kernel to check the small model; transferring it to phone-sized images requires redefining these according to the same-field-of-view scale and the task. One cannot directly claim that the quality or runtime of the small array scales proportionally.

## 11.4 Foreground–Background Occlusion and Edge Color Mixing

### 11.4.1 Blur the Entire Image, Then Apply the Mask

A simple baseline first blurs the observed image I, then composites the original and blurred images using alpha. It is easy to implement, and the original values are preserved inside the subject where alpha=1, but the blurred neighborhoods in the background have already incorporated subject colors. Applying the mask afterward cannot remove this mixing, because the contamination occurred during blurring. At soft boundaries, the original I is already a mixture, so compositing it back directly may still retain the old background.

**Worked example 11-7: Foreground color leakage.** One red foreground pixel and two blue background pixels in a one-dimensional, equally weighted three-point window produce an average of (1/3, 0, 2/3) on the background side. If alpha=0 at that background location, this purple value is used in full; protecting the subject on the other side again cannot correct it. The [two-layer processing order](../figures-en/ch11/layer-order.svg) in Figure 11-3 marks where color is first mixed in.

**Reasoning and transfer.** The blur mixes red into a location whose output alpha is zero, so later subject protection cannot remove the red third. Background-only support instead gives pure blue for this hard-edge example. Transfer: replace the red source alpha with a soft value and explain why its observed mixture still contaminates the estimate.

![Two-layer processing order](../figures-en/ch11/layer-order.svg)

*Figure 11-3: Two-layer processing order. Marks where color is first mixed in.*

### 11.4.2 Mask Normalization and Layering

A basic way to reduce foreground contamination is to filter the observed image using background weights:

$$
\widetilde B(p)=\frac{\sum_{q\in\Omega_p}K_{pq}\,[1-\alpha(q)]\,I(q)}{\sum_{q\in\Omega_p}K_{pq}\,[1-\alpha(q)]},\qquad\text{denominator}>0.\tag{11-3}
$$

The kernel K is nonnegative, and its support and boundary handling are fixed. With a hard alpha, foreground samples are excluded, so the background filtering no longer directly mixes them in. With a soft alpha, I(q) is already a mixture of F and B; multiplying it by the background weight still does not yield pure B. This equation is a teaching estimate for mask processing, not a complete matting decomposition or an optical rendering for arbitrary continuous depth.

L11 then uses the given alpha to composite the observed image and the estimated background. The hard foreground interior is protected, but residuals may remain at soft boundaries. If the denominator is empty, fall back to the observed value and record the empty support count.

**Worked example 11-8: No background evidence.** In a 7×7 window completely covered by the subject, all background weights are zero; Equation (11-3) has no background estimate. Adding ε to the denominator and outputting zero amounts to inventing a black background, not recovering missing information.

**Reasoning and transfer.** Background weights sum to zero; the numerator also vanishes. A black output from zero divided by epsilon invents a color. Transfer: preserve an unavailable-support flag even if final foreground alpha one makes the displayed output sharp and complete.

### 11.4.3 Hidden Background and the Complete-Layer Upper Bound

The background behind an object may be entirely absent from a single observed image. Local extrapolation, inpainting, or a generative model can provide a candidate, but its content comes from assumptions or learned priors and cannot automatically be called recovered observation. If a complete background layer is provided by a synthetic generator, it can serve as an ideal reference or an explicit oracle; it contains more information than the basic input.

The [hidden region and reference](../figures-en/ch11/hidden-background.svg) in Figure 11-4 distinguishes the visible background, occluded region, and complete layer.

**Worked example 11-9: Same observation, different hidden content.** Two scenes are identical outside the visible outline of a person, but behind the person one has a red wall and the other a blue wall. The observed images can be identical, yet the ideal result differs when background blur crosses the boundary. A single observed image is insufficient to guarantee which complete layer to choose, and an accurate mask cannot supply this missing information.

![Hidden region and reference](../figures-en/ch11/hidden-background.svg)

*Figure 11-4: Hidden region and reference. Distinguishes the visible background, occluded region, and complete layer.*

### 11.4.4 Fixed Reference and Processing-Order Diagnosis

The reference is generated from complete F/B/alpha using a predetermined kernel, while candidates read only I and the labels. When comparing whole-image masking, background weighting, and a complete-layer oracle, differences in input information must be stated. The complete-layer approach cannot be treated as a baseline that “layering algorithms obtain for free.” The basic treatment also does not solve continuous depth, refraction through semitransparent materials, or all real hair; it only examines processing order within a two-layer model.

**Classroom exercise E04:** Using a small array with a red foreground and blue background, draw three workflows: filtering the entire image first, isolating the background first, and using a complete-layer reference. Mark the step at which contamination enters. Then fill in the denominator and fallback for a fully foreground window. A good answer identifies both some hard edges that improve and some soft or hidden regions that still fail, without claiming that the problem is completely solved based on limited improvement.

### 11.4.5 Premultiplied Layers and Normalization Order

A more complete layered representation first stores the premultiplied foreground alpha F and premultiplied background (1−alpha)B, then processes them separately with the required kernels and considers coverage during compositing. This avoids directly filtering arbitrary colors in transparent regions as if they were pure foreground. However, this requires that F/B or their premultiplied layers actually be available. With only I and alpha, they cannot be obtained through symbolic manipulation; the basic Equation (11-3) in this chapter merely estimates the background using observed support.

If the same normalized kernel is applied within the mask, the denominator varies by location. This can reduce cross-layer color contamination, but it also changes the local averaging behavior at edges. An empty denominator requires a fallback, and a very small denominator may amplify noise. Research groups can record background support weights and the number of effective neighbors, and set a predetermined minimum support; however, difficult locations must not be removed to lower boundary MAE. The hard foreground interior has no background support; if it is fully protected in the final result, the empty support may not cause visible error, but it is still a hidden-information state.

The occlusion order in defocusing also depends on the front and back layers. Blurring the background and then compositing the sharp foreground on top is the goal of this experiment; blurring the foreground and then occluding the background presents a different coverage problem. A two-layer, fixed-kernel model cannot represent scattering at arbitrary continuous depths. A complete-layer oracle can show the result for this goal when all information is known, while the residuals of basic methods include both insufficient information and estimation approximations. Distinguishing the two allows students to report improvements at hard edges without exaggerating recovery of soft edges and hidden layers.

## 11.5 Video Consistency and Boundary Flicker

### 11.5.1 Label and Depth Fluctuations

When the subject is stationary, the given alpha or predicted depth may vary from frame to frame, causing fluctuations in blur strength and blending weights along the same boundary. Changes in exposure, color, or display can produce similar observations. Fix these conditions first, then perturb only the labels so that the changes can be attributed to the label stage. For real video, also inspect the capture and 3A logs.

L11 provides two types of seven-frame sequences: for a stationary subject, only the soft-edge alpha is perturbed by 0.18; for a moving subject, the subject shifts one pixel to the right in each frame, with no additional label jitter. Both types use the same kernel and colors. This makes it possible to observe whether smoothing reduces stationary-subject perturbations while also checking whether moving boundaries lag, without mistaking real motion for algorithmic jitter.

### 11.5.2 Same-Coordinate Smoothing and Motion

Causal smoothing uses only the current label and the previous state:

$$
\widetilde\alpha_k=(1-\beta)\widetilde\alpha_{k-1}+\beta\alpha_k,\qquad\widetilde\alpha_0=\alpha_0.\tag{11-4}
$$

Use a base β=0.5, computing independently at each coordinate, without using future frames. Label perturbations for stationary subjects may decrease, but moving contours will mix old and new positions, producing a trail. “Causal” means only that there is no look-ahead; it does not mean there is no response lag. The output still corresponds to the current frame, so evaluation must compare it with the current ground-truth contour.

**Worked example 11-10: A boundary that has just entered.** At a given pixel, the previous alpha is 0, the current ground-truth alpha is 1, and with β=0.5, smoothing gives 0.5. If the object remains there, subsequent values become 0.75 and 0.875. This lag can reduce estimation jumps, but it can also temporarily let the background show through a moving subject. Do not evaluate only the later, stable frames.

### 11.5.3 Fixed Temporal Rules and Lag

Same-coordinate smoothing does not compensate for motion. If reliable motion is available, the previous state can first be warped to the current coordinates and then smoothed; this introduces additional issues of transformation, coverage, occlusion, and estimation failure. Supplying perfect motion ground truth directly to the method constitutes an upper bound with extra information, and must not be presented as online automatic estimation. The basic implementation performs only causal label averaging; motion compensation is a H08 research proposal.

Figure 11-5, [Stationary and Moving Timelines](../figures-en/ch11/temporal-boundary.svg), plots jitter and trailing separately. L11 uses the horizontal centroid error of alpha as a clear proxy for displacement. Moving contours are evaluated against the ground truth for the current frame; inter-frame changes are not directly penalized as flicker. A centroid cannot describe all strands of hair and holes, so fixed-boundary color error and local images are also retained.

![Stationary and moving timelines](../figures-en/ch11/temporal-boundary.svg)

*Figure 11-5: Stationary and moving timelines. Jitter and trailing are plotted separately.*

### 11.5.4 Reference Time and Failure

**Worked example 11-11: Moving-centroid lag.** For an identical alpha shape shifting one pixel to the right in each frame, with β=0.5 and a correct initial state, the centroid errors are 0, −0.5, −0.75, and −0.875 in sequence, gradually approaching −1 pixel. There is no waiting for future frames, but there is a following lag of nearly one pixel. Recording only computation time would miss this quality cost.

**Reasoning and transfer.** With β = 0.5, the output centroid follows half the current step plus half the previous centroid. The error recurrence is e_k = 0.5(e_(k−1) − 1), yielding 0, −0.5, −0.75, −0.875. Transfer: compare current-edge error with static jitter rather than rewarding a frozen moving mask.

**Classroom exercise E05:** Given label sequences for stationary jitter and motion, choose evaluation methods for temporal variation, current-contour error, lag, and local color. Retain all frames, including the initial state; do not delete frames with missing labels and thereby alter the sequence. If smoothing uses future labels, separately state the required look-ahead and waiting time; it cannot still be called “causal.”

### 11.5.5 Separate Temporal Variation from Current Error

For a stationary sequence, measure the output’s temporal variance or adjacent-frame differences with the contour and color domain held fixed. For a moving sequence, first compare with the reference for the current frame. Simply reducing temporal differences across all pixels in a moving sequence rewards trailing or freezing the subject. A proper record should include at least stationary-subject variation, moving-subject current-contour error, and boundary color error. These may point to different conclusions; do not report only the most favorable column.

The alpha centroid proxy is suitable for this experiment’s translations of identical shapes, but cannot detect every local error. When the misclassified areas on either side happen to cancel, the centroid may be correct even though the contour is still heavily contaminated. Missing strands of hair, filled-in holes, or regions around glasses require fixed local bands and structural inspection. A research group may add contour-distance or coverage metrics, but should first define empty masks, how boundaries are determined, and the units, to avoid metrics that share a name but differ in practice.

The state for causal smoothing must be initialized on the first frame, and the fallback for missing labels must also be recorded. Using the previous label may reduce transient jumps but prolong motion lag; resetting may cause flicker. If future frames are used, count the look-ahead frames and waiting time separately. L11 keeps the input simple and complete, uses a moving sequence to demonstrate lag, and leaves exposure changes, motion estimation, and dropped frames in real video for separate validation.

## 11.6 Failure Cases, Evaluation, and Implementation Costs

### 11.6.1 Subject, Background, and Boundary Regions

Define the evaluation band in advance using the reference contour. L11 takes a three-pixel neighborhood around locations where the ground-truth alpha changes or around soft pixels as the fixed band; the subject interior and background far from the boundary are reported separately. A candidate must not use its own contour to shrink the evaluation band and exclude misclassified regions. Fixed-boundary MAE is the linear color metric for this experiment; it must not be relabeled as a complete matting benchmark score.

**Worked example 11-12: A small boundary proportion can still matter.** Only 5% of an image lies in the critical hair-strand band. A method keeps the error inside the subject at zero, but the band’s MAE reaches 0.1. The overall average may be only 0.005, yet local color intrusion remains conspicuous. If the task specifies a boundary limit of 0.02, the method fails. This example highlights that evaluation should match the task, rather than depend only on the area of the whole image.

**Reasoning and transfer.** An area-weighted whole-image error can be .05×.1=.005 while the boundary exceeds its .02 task limit fivefold. Transfer: retain a reference-defined band so a candidate cannot improve by excluding the hair it missed.

### 11.6.2 Synthetic References and Real-Capture Observations

Synthetic references provide complete layers and alpha, making it possible to report subject, boundary, and background errors; real single images usually have no such ground truth. The output of a device’s portrait mode can serve as a comparison, but cannot automatically be treated as a correct bokeh reference. Without a reference, report observations of hair strands, glasses, background halos, and other effects under fixed display conditions and local crops, and state the scope of observation.

Licensing and data sources must also be stated. L11 uses only rectangles, soft edges, and fine lines generated for this book. It contains no photographs of real people or training data, and does not imply automatic segmentation capability. It is suitable for explaining information and processing order, but cannot prove performance on all natural portraits. Research extensions must obtain appropriate inputs and labels, then define real-world matting, depth, or perceptual tasks.

### 11.6.3 Depth, Alpha, and Temporal Ablations

The baseline comparisons are the original image, a blurred full image composited with a mask, layered background weighting, and causal alpha smoothing added to the same layered method. The difference between the first two methods helps locate filter contamination; the latter two change only the temporal rule, keeping the kernel and colors unchanged. A research group may additionally perturb depth and alpha separately, without changing both at once. The complete-layer oracle is listed separately and must not be ranked alongside methods using observed inputs as though they had the same conditions.

The result may be: “Hard edges improve, but soft edges still show residual errors; stationary perturbations decrease, but motion lag increases.” Such partitioned conclusions are more verifiable than “the bokeh looks more natural.” Validate with new background textures and motion, and freeze thresholds and kernels on development inputs. Preserve the states for empty background support, missing labels, and temporal initialization; do not improve the average by cropping out difficult regions.

### 11.6.4 Kernels, Layers, and Resources

A direct box kernel with r=3 reads 49 neighbors per output pixel; background weighting also requires reading alpha and computing the denominator. Separable kernels or summed-area tables can change processing time and caching behavior, but the boundary handling and numerical results must still be checked for equivalence. The number of layers and temporary images affect memory; one cannot infer the runtime on a particular phone merely from a large radius.

A causal alpha state can be represented by a single H×W float32 plane; the actual memory used by Python objects in this experiment is counted separately. L11 records resources separately for the input image representation, previous state, and processing kernel; no end-to-end measurement on a phone was made. P03 receives a “portrait information and boundary card, ” including label source, depth scale, radius, layers, hidden regions, boundaries, and time points; Chapter 17 will then check actual model inference and deployment resources.

### 11.6.5 Executable Boundary Acceptance

For boundary acceptance, first lock down the reference band, then compare candidates. For every failed sample, one can save the input, given alpha, reference band, output, and difference image; this helps distinguish label errors, blending estimates, kernel order, and temporal state. If the candidate itself generates the boundary band, a method that misses hair strands may exclude its worst regions from the band and obtain artificially low error. A fixed reference is essential for fair comparison.

The resource table should list the input color image, label plane, depth, temporary layers, denominator, previous state, and output. The number of neighboring pixels read per pixel for direct filtering can be calculated; allocation and actual runtime depend on the implementation. A separable box kernel or summed-area computation changes the workload, but after optimization, verify that endpoint replication, weight normalization, and the empty-support branch remain the same. Optimization is no reason to waive numerical and information contracts.

The final report should give subject protection, boundary error, deviation from the background target, and temporal lag, rather than selecting only the best crop. The synthetic data’s license clearly states that it was independently generated for this book; real-person materials, model weights, and an automatic interface have not been provided. A research plan may describe future capture or inference, but must not record them as already completed. Only after completing acceptance for the limited two-layer case should the work proceed to real portraits and on-device inference, preserving the evidentiary scope of each conclusion.

When grading, also check whether the method exceeded the input boundary. If a report shows an extremely accurate background but directly reads the complete background layer, label it as an upper bound with extra information; if it reads only the observed image, residual errors can be explained by blending and hidden information. Producing program output does not mean the research task is complete: the reproduction command, frozen kernel, reference band, and failure evidence all affect whether the work can be reviewed. Teachers can first hide the complete-layer file, ask students to predict empty-support and soft-edge residuals, and then reveal the reference for scoring, preventing students from bringing answer information into the method.

**Worked example 11-13: Device example—real `f/1.68` focus distance, optical role-swap, and synthetic blur radius (`Pixel 11 Pro XL`, `kodiak`).** In a Camera2 session on an attached `Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37, `f/1.68`, `6.90 mm`), sweeping manual `LENS_FOCUS_DISTANCE` from `0.256 D` (`3.91 m`) to `5.486 D` (`0.18 m`) cleanly swaps optical sharpness across three real depth planes (`ch11_kodiak`): at **`4.519 D` (`0.22 m`)**, the near brown plush bat peaks at Laplacian variance `48.84×10⁻⁴` while the far office whiteboard drops to `0.98×10⁻⁴` (`69.8×` foreground gain over `0.26 D`); moving focus to **`0.256 D` (`3.91 m`)** swaps their roles completely — the far office whiteboard jumps **`26.1×`** to `25.53×10⁻⁴` while the plush bat blurs down to `0.70×10⁻⁴` (and the mid focus chart peaks at **`3.002 D` / `0.33 m`**, `208.46×10⁻⁴`, a `134.5×` swap!). Plugging those three depths (`0.22, 0.33, 3.0 m`) into Equation (11-2) (`κ = 2.0 px·m, r_max = 8 px`) yields `(0, 3.0, 8.0) px` when focused on the bat (`z_f = 0.22 m`) and `(8.0, 5.4, 0) px` when focused on the far office (`z_f = 3.0 m`). Classroom question: as `LENS_FOCUS_DISTANCE` sweeps continuously from `4.52 D` to `0.26 D`, why does the mid focus chart (`3.00 D`) first sharpen and then re-blur?

### 11.6.6 Real-Device `f/1.68` Optical DoF, Layered Bokeh Halos, and Temporal Lag (`Pixel 11 Pro XL`, `kodiak`)

**In plain terms.** A plush toy in front of a test chart was photographed with real optical shallow depth of field and then processed with the chapter's synthetic bokeh. Changing the focus distance makes each depth layer sharp in turn, which gives a real optical reference. Blurring the whole image and then pasting the subject back leaks the dark fur color into the bright background; layered blur reduces this leak about fourfold. Smoothing the subject mask over time removes most of the edge flicker but makes the mask lag behind a moving subject.

To compare real optical shallow depth of field directly against synthetic two-layer bokeh (`portrait.py`) on the exact same camera and geometry, we captured an 8-diopter manual focus sweep (`11A`, `0.256–5.486 D`, 17 frames), 3 simultaneous Wide+Ultrawide dual-physical pairs (`11B`, timestamp skew `−0.65` to `−3.91 ms`), and a 7-frame stationary sequence (`11C`) of a high-contrast portrait scene (dark-brown plush bat at `0.22 m` in front of a bright white focus chart at `0.33 m` and far office whiteboard at `~3.9 m`) on **`Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37, `f/1.68`)** via [`capture_ch11.py`](../companion/chapter_11/capture_ch11.py) and analyzed it with [`analyze_ch11.py`](../companion/chapter_11/analyze_ch11.py). The complete 49 MB archive is backed up in [Google Drive `ch11_kodiak`](https://drive.google.com/drive/folders/1Wrgoc89V_sH9aS1w6jiGMRSAHu7yX0q7), with compact linear layers and CSVs retained in `english/data/captures/ch11_kodiak/`.

- **Real optical DoF role-swap (`11A`, `Worked Ex. 11-13`):** Sweeping `LENS_FOCUS_DISTANCE` shifts peak sharpness cleanly across Far Office (`0.256 D`, `26.1×` swap), Mid Focus Chart (`3.002 D`, `134.5×` swap), and Near Plush Bat (`4.519 D`, `69.8×` swap), providing a real physical `f/1.68` optical bokeh reference (`4.52 D`) at identical image coordinates.
- **Foreground color-bleed halo vs. layered normalized blur (`Sec. 11.4`, `Worked Ex. 11-7 & 11-8`):** Applying `r = 7 px` linear blur to the all-in-focus real bat+chart composite reveals severe foreground contamination under **Naive Whole-Image Blur + Mask**: dark-brown fur bleeds across the bat ear/head into the bright white focus chart (`6 px` fixed background boundary band), dragging linear green luminance down by **`−15.5%`** (`MAE vs. real f/1.68 = 0.0909`). **`portrait.py`'s Normalized Layered Blur (`Eq. 11-3`)** cuts the luminance drop **`4.1×`** to **`−3.8%`** (`MAE = 0.0654`), while its remaining small residual vs. real `f/1.68` optics reflects the true physical information gap of Section 11.4.3 (real optics sample occluded white paper behind the bat's silhouette, whereas single-image post-processing cannot). Inside the hard bat interior (`20.4%` of frame), **`82.0%`** of foreground pixels (`32,960` px) have zero background support (`den == 0`), preserved as explicit unavailable-support flags (`Worked Ex. 11-8`).
- **Causal temporal alpha smoothing: jitter vs. lag (`11C`, `Sec. 11.5`, `Worked Ex. 11-10 & 11-11`):** On the 7-frame real-bat boundary sequence with `±0.18` soft-edge label jitter, causal smoothing (`Eq. 11-4`) slashes static jitter **`65%`** at `β = 0.5` (`0.214 → 0.075`) and **`85%`** at `β = 0.25` (`0.032`), while introducing exact moving-contour centroid lag of **`−0.984 px`** (`β = 0.5`, matching `0, −0.5, −0.75, −0.875, ...`) and **`−2.466 px`** (`β = 0.25`) under a `1 px/frame` shift.

Table 11-1 summarizes the real-device depth-of-field and bokeh measurements.

*Table 11-1: Real-device `Pixel 11 Pro XL` (`kodiak`, `f/1.68`) three-plane optical DoF focus sweep, white-chart boundary halo comparison, and 7-frame causal temporal smoothing trade-off (`ch11_kodiak`).*

| Test & Condition (`kodiak` `f/1.68`, `ch11_kodiak`) | Focus / Rule Setting | Metric 1 (Sharpness / Halo / Jitter) | Metric 2 (Swap / MAE / Lag) | Key Diagnostic Takeaway |
|---|---|---:|---:|---|
| `11A` Optical Far Focus (`3.91 m`) | `0.256 D` | Office `25.53` / Bat `0.70` | **`26.1×`** office swap | Far office sharp; foreground bat optically blurred |
| `11A` Optical Mid Focus (`0.33 m`) | `3.002 D` | Chart `208.46` / Office `1.30` | **`134.5×`** chart swap | Mid focus chart peaks; far office defocused |
| `11A` Optical Bat Focus (`0.22 m`) | `4.519 D` | Bat `48.84` / Chart `3.48` | **`69.8×`** bat swap | Real `f/1.68` optical bokeh reference |
| Naive Blur + Mask (`r = 7 px`, white-chart band) | `masked_blur(I, 1)` | Lum. drop **`−15.5%`** | MAE vs. `f/1.68`: `0.0909` | Dark brown fur bleeds visible halo into white chart |
| **Layered Blur `Eq. (11-3)` (`r = 7 px`)** | `render(I, α, r=7)` | Lum. drop **`−3.8%`** (`4.1×` less) | MAE vs. `f/1.68`: **`0.0654`** | Eliminates bleed; `82.0%` fg has `den == 0` flag |
| `11C` Temporal Unfiltered (`β = 1.0`, 7 frames) | No smoothing | Static jitter `0.214` | Moving lag `0.000 px` | Zero lag, heavy boundary flicker |
| `11C` Causal Smoothing (`β = 0.5`) | `Eq. (11-4)` | Static jitter **`0.075`** (`−65%`) | Moving lag **`−0.984 px`** | Exact `0 → −0.5 → −0.75 → −0.875` recurrence |
| `11C` Causal Smoothing (`β = 0.25`) | `Eq. (11-4)` | Static jitter **`0.032`** (`−85%`) | Moving lag **`−2.466 px`** | Smoothest static edges, severe moving trail |

![Real Pixel 11 Pro XL (kodiak) f/1.68 optical DoF role-swap, three-plane focus curves, and magnified foreground color-bleed comparison](../figures-en/ch11/ch11_real_kodiak_optical_dof_and_bokeh.png)

*Figure 11-6: Real `Pixel 11 Pro XL` (`kodiak`) `f/1.68` optical DoF role-swap, three-plane focus curves, and magnified foreground color-bleed comparison.*

![Boundary halo reduction, inverse-depth radius role-swap with invalid fallback, and causal temporal jitter-vs.-lag trade-off](../figures-en/ch11/ch11_bokeh_depth_buckets_and_temporal.png)

*Figure 11-7: Boundary halo reduction, inverse-depth radius role-swap with invalid fallback, and causal temporal jitter-vs.-lag trade-off.*

## Chapter Summary and Comprehension Check

Optical shallow depth of field comes from the lens; synthetic bokeh approximates it from labels. A segmentation class, an alpha coverage weight, and a depth value each answer a different question and carry their own uncertainty. This chapter maps depth to a blur radius through the inverse-depth difference from the focus distance, with a cap and a fallback when depth is missing or unreliable. Blurring the whole image and then compositing leaks foreground color into the background; layered processing with background weights reduces the leak, but background hidden behind the subject is simply not observed. In video, frame-to-frame label fluctuations make boundaries flicker, and causal smoothing trades flicker for lag on moving subjects. Evaluation must report the subject, the background, and a fixed boundary band separately, together with stability and cost.

After completing this chapter, answer the following without looking at the text:

1. Does a label represent a category, a distance, or a coverage?
2. Is there input evidence for the background hidden behind the subject?
3. Where does the fixed reference come from, and does stability come at the cost of motion lag?

## Homework

For undergraduate enrichment, select H01—H06 according to the course; for graduate students, add H07—H08. Table 11-2 lists the homework problems.

*Table 11-2: Chapter 11 homework problems (H01–H06 core; H07–H08 research extensions).*

| Problem no. | Problem | Deliverable |
|---|---|---|
| H01 / Concepts | Distinguish segmentation, depth, alpha, defocus, and compositing blur; explain what is still missing even with accurate binary segmentation. | Concept distinction card |
| H02 / Hand calculation | Given z_f=2 m, κ=12 pixels·m, and r_max=8, find the radii for z=1/2/4 m, and provide invalid-input and relative-depth branches. | Radius calculation table |
| H03 / Compositing | Given F=(0.8, 0.2, 0.1), B=(0.1, 0.3, 0.9), and alpha=0.25, find I and compare 0/1; explain how blending in the encoded domain differs. | Compositing arithmetic |
| H04 / Failure | Explain the color mixing caused by blurring the whole image and then applying a mask, and why a single image lacks the complete hidden background. | Failure explanation |
| H05 / Diagnosis | Give two causes each for missing hair, background halos, and motion trails, along with checks to distinguish them. | Diagnostic checklist |
| H06 / Contract | Freeze the labels, radius kernels, order, reference, boundaries, display, validation, and empty-region handling for both blur types. | Frozen checklist |
| H07 / Ablation | Perturb alpha and depth separately; evaluate by subject, boundary, and background; mark the full-layer oracle as using extra information. | Ablation design |
| H08 / Temporal behavior | Design a comparison of causal smoothing and motion compensation; report static fluctuation, current-motion error, lag, and resources. | Temporal comparison |

## Lab L11: Masks, Layering, and Boundary Temporal Behavior

**Companion code & dataset:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 11: [`portrait.py`](../companion/chapter_11/portrait.py) (alpha-masked two-layer blur, depth-to-radius mapping, and temporal alpha smoothing), [`capture_ch11.py`](../companion/chapter_11/capture_ch11.py) (Android Camera2 manual diopter sweep + dual-physical stereo + 7-frame sequence), [`analyze_ch11.py`](../companion/chapter_11/analyze_ch11.py) (real `f/1.68` optical DoF vs. layered bokeh halo analysis and Figures 11-6/11-7), [`run_lab_l11.py`](../companion/chapter_11/run_lab_l11.py) (offline Lab L11 verification), and [`isp.py`](../companion/chapter_03/isp.py). Full `Pixel 11 Pro XL` (`kodiak`) dataset (`49 MB`): [Google Drive `ch11_kodiak`](https://drive.google.com/drive/folders/1Wrgoc89V_sH9aS1w6jiGMRSAHu7yX0q7).

### L11.1 Inputs and Basic Information

The complete companion implementation lives in [`english/companion/chapter_11/`](../companion/README.md). `CH11-L11-V1` is 24×40, with linear RGB, two layers of metric depth, and given alpha. The foreground has a fixed color, while the background has texture; the contour includes a hard interior, 0.35 soft edge, and 0.6 thin lines. The subject is at 2 m, the background at 4 m, and the focus at 2 m, giving basic radii of 0/3 pixels, respectively.

The development seed is 11 and the validation seed is 111. Each contains static soft-edge label jitter and a seven-frame sequence shifting right by one pixel per frame. Complete F/B/alpha are used only to generate the reference; `process` does not read them, and the baseline uses I and the given labels. The foreground has zero radius; the background uses a fixed r=3 box kernel with endpoint replication. For the layered method, an empty denominator falls back to I, and the count is saved. Temporal β=0.5; the first frame initializes the process, which does not read the future.

### Assigned layered renderer and depth transfer

Implement [the portrait student functions](../companion/chapter_11/portrait.py): normalized background support, alpha composition, causal smoothing, depth/radius validity and bucketed rendering. A short hard-edge demonstration excludes a red foreground sample before averaging two blue background samples; the background stays blue. An all-foreground support window produces no background estimate and retains the original image with its availability state.

The assigned `portrait.py` route uses zero support outside the image, with numerator and denominator padded together. L11 uses endpoint replication. Interior outputs can agree while borders differ: freeze the boundary policy. `portrait.py`'s depth rule defaults to focus 1 m, scale 8 px·m and cap 6 px; L11's hand rule uses 2 m, 12 px·m and cap 8. `portrait.py` rounds continuous radii with NumPy `rint`, ties to even, then renders each integer bucket. Invalid depths retain a sharp fallback and false depth validity, not a fabricated distant value.

For transfer, insert invalid depth or perturb alpha independently. Report original depth validity, radius/buckets, support, fixed boundary error and current-frame lag. The depth interface from Chapter 10 must include coordinates, metric scale and validity. Generated complete background layers are evaluation/oracle data; they must not enter the assigned renderer. Submit functions, stage records, an isolated ablation, static/moving evidence and a failure report.

### L11.2 Three-Hour Procedure

1. Information and protocol 20 minutes: distinguish the three kinds of labels, calculate the radius by hand, and freeze the boundary and reference.
2. Static comparison 45 minutes: run whole-image masking and layering; save the input, alpha, output, and empty support.
3. Boundary failures 35 minutes: inspect soft edges, thin lines, and occlusions; identify the information advantage of the complete-layer reference and real `f/1.68` optics (`ch11_kodiak`).
4. Sequence validation 45 minutes: add causal smoothing to the same layered method; compare static jitter with moving-centroid error, and validate on the real 7-frame boundary sequence.
5. Report 35 minutes: submit fixed-boundary images, stage order, regional errors, lag, and resources.

```sh
# 1. Run end-to-end offline Lab L11 checks (Worked Examples 11-2..11-11, T12 layered bokeh & real kodiak layers):
PYTHONPATH=english python3 -m companion.chapter_11.run_lab_l11 --data english/data/captures/ch11_kodiak --output /tmp/ch11-l11

# 2. Run standalone T12 portrait renderer & temporal flicker check:
PYTHONPATH=english python3 -m companion.chapter_11.portrait --output /tmp/ch11-portrait

# 3. Optional live Android Camera2 focus-sweep + dual-physical stereo capture & full analysis:
PYTHONPATH=english python3 -m companion.chapter_11.capture_ch11 --serial <DEVICE_SERIAL> --out english/data/captures/ch11_live
PYTHONPATH=english python3 -m companion.chapter_11.analyze_ch11 --data english/data/captures/ch11_live --figures english/figures-en/ch11
```

The companion scripts write `portrait.json`, `naive.png`, `layered.png`, `ch11-focus-sweep.csv`, `ch11_summary.json`, `CH11_REPORT.md`, and Figures 11-6 and 11-7. Metrics are always computed on floating-point linear RGB and never recalculated from eight-bit viewing copies.

### L11.3 Submission and Evaluation

Submit 2—3 pages of Markdown, an information card, a kernel/radius table, at least two static methods, identical cropped boundaries, a short sequence, a single-factor ablation, failures, and commands. Scoring is based on problem statement 15%, method 25%, reproducibility 20%, evaluation 25%, and limitations 15%. Do not claim that automatic matting or hidden-background reconstruction is solved merely because an oracle reference is available.

Complete real-device focus-sweep tables, boundary halo measurements, and reproduction logs are archived in [`CH11_REPORT.md`](../data/captures/ch11_kodiak/CH11_REPORT.md) and [Google Drive `ch11_kodiak`](https://drive.google.com/drive/folders/1Wrgoc89V_sH9aS1w6jiGMRSAHu7yX0q7). Fine transparent hair/glasses matting and learned portrait segmentation networks remain research extensions.

## Project Starting Point and Key Terms

The portrait information and boundary card includes the source, units, and validity of category/alpha/depth; radius; processing layers; hidden regions; fixed band; and target time. It is for use with P03/P04; camera stabilization in Chapter 12 does not automatically correct label jitter.

Table 11-3 lists the key terms and abbreviations introduced in this chapter.

*Table 11-3: Key terms and abbreviations in Chapter 11.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| DoF | Depth of field | Range of distances that appears acceptably sharp |
| Bokeh | — | Appearance of out-of-focus regions; synthetic bokeh simulates it with image-domain kernels |
| Semantic segmentation | — | Assigns each pixel a class, such as person or background |
| Matting | — | Estimating the foreground–background mixture at each pixel under additional conditions |
| Alpha | α | Coverage weight specified by a compositing model |
| Blur radius | r | Kernel radius derived from the inverse-depth difference to the focus distance, capped at r_max |
| Hidden background | — | Background occluded by the subject and therefore not observed |
| Premultiplied layer | — | Color multiplied by its alpha before filtering, so that layers composite correctly |
| Oracle | — | Upper-bound method that uses ground-truth information unavailable in practice |
| Occlusion-aware | — | Handling the visibility relationships between surfaces |
| Boundary band | — | Fixed evaluation region around the reference contour |
| Lag | — | Delay with which the output follows actual changes |

## References and Further Reading

[R11-1] Levin, Lischinski, and Weiss, *A Closed-Form Solution to Natural Image Matting*, IEEE TPAMI, 2008. Used as an introduction to the compositing equation, underdetermination, and additional conditions; the paper’s solver is not reproduced.

See the [Companion Code Index](../companion/README.md), the [Chapter 11 Real-Device Bokeh Report](../data/captures/ch11_kodiak/CH11_REPORT.md), and the [Chapter 11 Google Drive Dataset Archive (`ch11_kodiak`)](https://drive.google.com/drive/folders/1Wrgoc89V_sH9aS1w6jiGMRSAHu7yX0q7) for complete focus-sweep tables, boundary profiles, and raw captures.
