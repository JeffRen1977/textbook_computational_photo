# Chapter 10: Multi-Camera Calibration, Depth, and Fusion

Two cameras see the same person, but the misalignment of a nearby finger differs from that of the distant background. After translating the background into alignment, the finger may still appear doubled; converting a disparity map into depth may also cause distant values to jump. Multi-camera problems therefore cannot simply be categorized as “one more input.” First clarify the viewpoints, coordinates, timing, and calibration; then ask whether the correspondences are reliable; finally decide whether the images can be fused from the target viewpoint.

**Learning objectives**

1. Define world, camera, and image coordinates, as well as intrinsics, extrinsics, distortion, and calibration units.
2. Under rectified parallel-stereo conditions, derive depth from disparity and analyze its error, while retaining occlusions, low-texture regions, and invalid matches.
3. Diagnose cross-camera fusion in terms of geometry, color, and time, and distinguish public interfaces, device capabilities, and evidence of actual results.

Allocate 10/20/20/15/15/10 minutes to the six theory sections, totaling 90 minutes. The advanced undergraduate version uses known parameters and fixed matching; the introductory undergraduate version can cover selected concepts. Allow 60–90 minutes of reading. Core L10 takes about 4 hours; calibration-uncertainty work adds 1 hour. Core scope is known-calibration depth, validity and a parameter mismatch; optimizing calibration or training a depth network from scratch is not required. Prerequisites are matrices, focal length from Chapter 2, color from Chapter 6, and evaluation from Chapter 7.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_10/`](../companion/chapter_10/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_10)) — core modules [`depth.py`](../companion/chapter_10/depth.py); lab runner [`run_lab_l10.py`](../companion/chapter_10/run_lab_l10.py); device capture and analysis [`analyze_ch10.py`](../companion/chapter_10/analyze_ch10.py) and [`capture_ch10.py`](../companion/chapter_10/capture_ch10.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch10_kodiak/`](../data/captures/ch10_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 10 real-device report](../data/captures/ch10_kodiak/CH10_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 10 dataset folder (`ch10_kodiak`)](https://drive.google.com/drive/folders/1yjg6TexThE2URbiM5e8nx25bl9QuT2lW) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 10.1 Multi-Camera Tasks and Field of View

### 10.1.1 Stereo and Multi-Camera Tasks

Stereo depth finds correspondences for the same 3D surface in two images and uses the known camera relationship to estimate distance. Cross-camera image fusion, by contrast, combines content for a specified target viewpoint; the goal may be detail, noise reduction, field of view, or zoom continuity. The two are related, but “low depth error” does not automatically mean that fusion seams look natural; nor does “invisible seams” prove that metric depth is accurate.

When choosing a task, first state the goal: is the output depth from the left-camera viewpoint, or a color image from a virtual viewpoint? Different goals entail different visible regions, references, and evaluation units. This chapter establishes left-view depth as the basic task; zoom fusion is introduced in 10.5. This allows students to establish coordinates and failure diagnosis through a geometrical task that can be checked, before discussing more complex applications, without calling arbitrary averaging of two streams multi-camera fusion.

### 10.1.2 Field of View, Resolution, and Overlap

Different lenses may have different fields of view and pixel focal lengths. Images of the same size do not imply that each pixel observes the same direction; enlarging a telephoto image to the size of a wide-angle image does not magically add coverage at the wide-angle edges. The available overlap for the target output viewpoint should be made explicit; peripheral regions sourced from one camera and interior regions sourced from both should be marked separately.

**Worked example 10-1: Information outside the field of view.** Suppose the wide-angle target is 100 pixels wide, and the telephoto reprojection covers only the middle 40 pixels of the target. The contributions from both cameras can be compared in the middle region; the peripheral 60 pixels cannot gain information from the telephoto image. If only the middle crop is shown and it is claimed that detail has improved across the entire field of view, the scope has been quietly changed. This pen-and-paper example does not concern the specifications of any particular lens; it shows that coverage should be reported alongside error.

### 10.1.3 Timing, Exposure, and Color

For multiple inputs, one must also observe the same time or define the temporal relationship. That two streams are enabled simultaneously, belong to the same request, and have callbacks close together is not enough to prove that their exposure centers coincide. Exposure duration, sensor timestamps, readout method, and synchronization capabilities need to be verified separately. Even with correct geometric calibration, moving objects incur additional correspondence error due to timing differences.

For color, first align the exposure response, black level, WB, target linear RGB, and encoding. A red code value from one camera cannot be directly treated as ground truth for the same reflectance in another camera. The basic synthesis uses strict synchronization and fixed color to isolate geometric error; color and temporal perturbations are independent research comparisons. The status or interface name of a joint 3A only indicates a control mechanism; the actual results still need to be checked.

### 10.1.4 Input Contract and Task Selection

Table 10-1 lists the fields of the multi-camera input contract and what to do when each is missing.

*Table 10-1: Multi-camera input contract: required fields, conventions, and handling when information is missing.*

| Field | Convention | Handling when missing |
|---|---|---|
| Camera and lens | Left/right ID, active region, dimensions | Do not reuse unknown parameters |
| Intrinsics and extrinsics | K, world-to-camera R/t, length unit | Do not report metric depth |
| Sampling domain | Black-level corrected, linear RGB, color and range | First verify comparability |
| Time | Exposure, timestamp, synchronization description | Mark dynamic scenes as uncertain |
| Target | Left viewpoint, rectified coordinates, disparity direction | Suspend error interpretation |
| Validity | Coverage, matching, occlusion, and rejection | Preserve status rather than filling in fictitious values |

The contract does not require every task to have all capabilities. If only permitted images are available, without a reliable baseline, pixel correspondences and seams can be studied, but real metric distances cannot be reported. If the device does not provide the required dual-stream input, T0 synthetic experiments can still fulfill this chapter’s learning objectives. **Classroom exercise E01:** Draw the left and right cameras and a 3D point; label each arrow with its coordinate system and unit, and check whether “focal length 800” means pixels or millimeters.

### 10.1.5 Define the Output Before Choosing the Input

Having many multi-camera inputs does not automatically define the goal. If the output is from the left-camera viewpoint, the target is the surface visible to the left camera at its time of capture; if the output is from a virtual intermediate viewpoint, some newly visible surfaces may be missing from both original streams. Missing states in depth estimation and rendering must be treated separately: a correspondence can support stereo depth estimation, but even with depth, the target pixel may not have complete color information. Drawing the target viewing rays and visible regions first can reveal, before execution, that some empty regions cannot be filled using the current inputs.

Divide zoom scenes into four types of region: the same surface is seen by both cameras; only the wide-angle camera sees it; only the telephoto camera sees it; neither camera has information about the target surface. In the first type, color and detail complementarity can be examined; in the second and third, only one camera provides support; the fourth depends on additional priors or generation. A single smooth weighting map cannot describe all four types as genuine fusion. A per-pixel weight map should also specify source coordinates, occlusion, and capture time; otherwise, a smooth seam image cannot prove that the data sources are correct.

Actual input selection must be considered together with resource constraints. Increasing resolution may improve matching localization, but it also increases dual-stream transfer, remapping, and cost computation; a telephoto viewpoint may narrow the overlap. Inferring geometric accuracy from image dimensions alone ignores focal length, texture, exposure, and synchronization conditions. The basic small-array setup fixes these variables. A research group can vary resolution individually and update K and the disparity range in the same coordinate system, then examine depth error and coverage, avoiding attribution of changes in multiple factors to “more pixels.”

Multi-camera tasks should also distinguish sampling resolution from output resolution. Combining two low-resolution images into a larger array does not prove that new high-frequency detail has been recovered; this requires support from the target viewpoint, actual sampling locations, and reference structure. If studying complementary sampling, first check fine texture against a known geometric upper bound, then introduce real matching error. If the task is only smooth lens switching, evaluating transitions, color, and composition is more appropriate. An algorithm may succeed at switching while failing at depth estimation; reports should describe each task separately and should not infer overall imaging benefits from output dimensions.

## 10.2 Pinhole Model, Distortion, and Calibration

### 10.2.1 Coordinates and Projection

Using column vectors, world point P_w is transformed into P_c by the world-to-camera transformation:

$$
P_c=R P_w+t,\qquad \lambda\begin{bmatrix}u\\v\\1\end{bmatrix}=K P_c.\tag{10-1}
$$

The third component of P_c is the camera-forward depth and must be positive; u and v are pixel coordinates on the current image grid; λ denotes the projection scale. The extrinsic translation t is not the camera center’s position in the world. Given this transformation, the camera center is −R transposed multiplied by t. Confusing these two quantities leads to errors in baseline direction and reprojection sign.

Equation (10-1) describes undistorted pinhole projection. Real images may also undergo distortion, cropping, scaling, and changes in pixel-coordinate convention. After a 3D point is projected to continuous coordinates, image sampling also involves interpolation and occlusion. A geometric function returns coordinates; it does not prove that the corresponding color is visible or reliable. Validity requires further assessment.

### 10.2.2 Intrinsics and Pixel Units

The basic intrinsics are written as in Equation (10-2):

$$
K=\begin{bmatrix}f_x&0&c_x\\0&f_y&c_y\\0&0&1\end{bmatrix}.\tag{10-2}
$$

f_x and f_y are measured in pixels, and c_x and c_y are the principal point. A physical focal length in millimeters can be converted to a pixel focal length only by taking pixel size and coordinate transformations into account. f_x=f_y is also not a condition that generally holds for every camera; the basic treatment assumes equal focal lengths to simplify the stereo derivation. 3D points and t must use the same length unit; one cannot be in mm while the other is in m.

**Worked example 10-2: Projection units.** f_x=f_y=800, principal point (320, 240), camera point (0.1, 0, 2) m. u=800×0.1/2+320=360, v=240. If X=100 mm and Z=2 m are directly divided in the same formula, the horizontal coordinate will be completely wrong. The scale in the homogeneous equation does not automatically unify length units for us.

**Reasoning and transfer.** The horizontal offset is 800×0.1/2=40 pixels, added to principal point 320. World translation and coordinates must share meters before projection. Transfer: back-project the output pixel with known Z and verify the original 3D point.

### 10.2.3 Extrinsics and Distortion

Extrinsic rotation R describes the orientation of the axes, and translation t describes the world-to-camera translation. In a stereo pair, if the left camera is taken as the world frame, the right camera center in left-camera coordinates is (+B, 0, 0), and parallel optical axes give the right-camera transformation t=(−B, 0, 0). The right camera being on the right while the transformation t is negative is a consequence of the coordinate definition. Figure 10-1 [Projection and Baseline](../figures-en/ch10/stereo-geometry.svg) fixes this relationship.

![Projection and baseline geometry](../figures-en/ch10/stereo-geometry.svg)

*Figure 10-1: Projection and baseline geometry. With parallel optical axes, the right-camera transformation is t=(−B, 0, 0), a consequence of the coordinate definition.*

Lens distortion describes the deviation of image locations from the chosen ideal model. Radial and tangential coefficients have different definitions and orderings; vectors from different software packages cannot be exchanged directly. Undistortion requires knowing the mapping direction, valid region, and output intrinsics. LSC in Chapter 3 only changes amplitude and cannot correct geometric distortion using its per-pixel gain. The basic L10 sets distortion to zero and demonstrates rectification using a known vertical mapping, without claiming to have completed real lens calibration.

### 10.2.4 Calibration, Scaling, and Error

Calibration estimates parameters from known geometry and image correspondences, then checks them using reprojection residuals. See [R10-1] for an introduction to planar calibration; L10 provides known parameters and does not implement full optimization. Low reprojection residuals on training or calibration samples only show that the data and model fit well. If distance, temperature, focus, or the active region changes, the parameters may still need to be revalidated.

**Worked example 10-3: Scaling and cropping.** Using the continuous-coordinate convention u'=s(u−a), v'=s(v−b), we obtain f'_x=sf_x and c'_x=s(c_x−a), with the analogous expressions vertically. For f_x=800, c_x=320, first crop 20 pixels from the left and then halve the size, yielding f'_x=400 and c'_x=150. If the software uses a half-pixel mapping based on pixel centers, update according to the actual mapping rather than mixing it with this simplified formula. If the focal length changes but disparity is not transformed in the same coordinate system, depth will no longer be consistent.

**Reasoning and transfer.** The image mapping first subtracts crop origin 20, then multiplies by 0.5; f becomes 400 and cx=(320−20)/2=150. Disparity must use the same scale. Transfer: verify depth remains unchanged when both f and d are halved.

### 10.2.5 Complete Checks for Coordinate Transformations

Intrinsic updates can be expressed using an image-coordinate transformation matrix A: if the homogeneous output pixel is p'=Ap, then the new projection is AKP_c, and therefore K'=AK. Simple scaling and translation/cropping are both included in this relationship. It links focal length, principal point, and coordinate mapping, avoiding the mistake of updating only the focal length and overlooking the principal point. If the software includes a pixel-center translation, it can also be written directly into A; first check the projection of the same 3D point on both grids, then confirm that the transformation is correct.

Extrinsic checks can use the camera center and a point in front of the camera. The left camera is the world frame; the right camera center is (+B, 0, 0), and the world origin in right-camera coordinates is (−B, 0, 0). A point with world Z>0 should have positive forward depth in both cameras. If not, check whether the world-to-camera and camera-to-world transforms have been swapped. The rotation matrix's orthogonality and determinant can also be checked, but passing these algebraic checks does not prove that the physical axes correspond correctly to the lens; evidence from known points and directions is still required.

Calibration errors can arise from image-point localization, calibration-target geometry, the valid region, focus changes, or an unsuitable model. Very low reprojection residuals but an incorrect distance scale may indicate that the object's dimensions or the baseline units are wrong; a systematic pattern in local image residuals may indicate a mismatch in the distortion model or coefficient order. Diagnose by grouping residuals by position, distance, and viewing angle, and validate against held-out calibration images; do not report only an average over the same points used for fitting. The fundamentals provide known parameters and explicitly do not complete these real-world calibration checks.

Back-projection also requires its conditions to be specified: given an undistorted pixel p and known positive depth Z, the camera point under this pinhole convention is ZK⁻¹p, which is then transformed back to world coordinates using the inverse extrinsic transform. Without depth, a pixel determines only a ray, not a unique 3D point. This ray interpretation helps distinguish “the corresponding direction is known” from “the distance is known.” Pixels that have not been undistorted cannot be directly substituted into the same K⁻¹; after cropping or scaling, the updated K must also be used. One can choose several known 3D points and perform a projection–back-projection round trip to check coordinates and scale; consistency on the round trip checks only the implementation and does not prove that the real calibration is accurate.

## 10.3 Epipolar Rectification, Matching, and Disparity

### 10.3.1 Correspondence Constraints and Rectification

In general stereo, correspondences for the same 3D point are constrained by epipolar lines, but those lines are not necessarily horizontal. Rectification remaps the two views into coordinates convenient for matching, so that ideal corresponding points lie on the same row. It changes the image grid and sampling, while also introducing boundaries and interpolation; it is not simply “straightening” the images, nor is it depth estimation itself. Rectified outputs need their own intrinsics and coverage.

L10 generates a rectified pinhole stereo pair, then shifts the right image downward by one pixel as a demonstration of the raw input. The provided rectification helper uses known parameters to shift it back and preserves a mask for the lost row. The [rectification row difference](../figures-en/ch10/rectification.svg) in Figure 10-2 shows that corresponding rows should be checked before matching. This known vertical mapping tests only the rectification workflow and direction; it cannot replace a complete epipolar solution for a real multi-camera system.

![Rectification row difference](../figures-en/ch10/rectification.svg)

*Figure 10-2: Rectification row difference. Corresponding rows should be checked before matching.*

### One calibrated synthetic correspondence

Take left-camera coordinates as world coordinates, with optical axis +Z, image columns +u rightward and rows +v downward. Let both views have f = 120 pixels, B = 0.06 m, shared principal point and no distortion. A point at X = 0.12 m, Z = 1.8 m projects at uL−cx = 8 and uR−cx = 4 pixels because right coordinates use X−B. Thus d = 4 pixels and depth 120×0.06/4 = 1.8 m. Forward/reverse matching must use source x−d/x+d, respectively.

This is the T11 generated reference geometry, distinct from L10's f = 80 and main-text f = 800 examples. A 3×3 full-support match is valid only if its source and reference windows are covered. A low-cost repeated texture can still produce ambiguous disparity. Preserve candidate cost, runner-up margin and reverse consistency before converting d to meters; those criteria are not a physical uncertainty calibration.

### 10.3.2 Disparity Direction and Range

Define a rectified parallel stereo pair with a shared pixel focal length, matched principal points, and the right camera center to the right of the left camera center (Equation (10-3)):

$$
d=u_l-u_r,\qquad B>0.\tag{10-3}
$$

Under these conditions, a point in front of the cameras has positive standard disparity. If the original images have different principal points or focal lengths, or have not been rectified, a simple pixel difference may not satisfy this formula. An implementation must not convert an arbitrary left-minus-right value into depth. The disparity search range also limits the identifiable distance interval; targets outside the range should be marked as having no solution, rather than forcibly clamped to the nearest endpoint.

**Worked example 10-4: Direction.** The left point is u_l=100 and the right point is u_r=94, giving a disparity of +6. With the left image as the target, for candidate d=6, read the right image at x−6; for reverse matching, read the left image from the right image at x+6. Left-right consistency checks use these two different directions. Writing the reverse direction as x−d as well would produce “inconsistency everywhere” under correct geometry.

**Reasoning and transfer.** Forward left-view matching samples right at x−6; reverse right-view matching samples left at x+6. These signs follow d=uL−uR, not a generic translation label. Transfer: use an impulse and asymmetric texture to expose a swapped source direction.

### 10.3.3 Fixed Block Matching

The fundamentals use 3×3 RGB SAD: at each candidate location, average the per-channel absolute differences over the window; search positive disparities from 1 to 8, choosing the smaller disparity in a tie. The window, cost, boundaries, and rules are all fixed. A large window may be more stable in textured regions, but is more likely to cross depth boundaries; a small window preserves boundaries, but may not provide enough evidence. This tradeoff cannot be captured simply by naming a window size.

**Worked example 10-5: Cost and ambiguity.** The three candidate costs are 0.08, 0.02, and 0.021. Although the minimum candidate is clear, it is only 0.001 below the runner-up. If all costs for a flat patch are 0, the tie-breaking rule will still output a disparity, but it has no geometric evidence. The [cost curve](../figures-en/ch10/matching-cost.svg) in Figure 10-3 distinguishes an isolated low minimum from several similar low minima; a low cost is not automatically a probability of correctness.

**Reasoning and transfer.** The uniqueness gap is 0.021−0.02=0.001, below the 0.01 L10 threshold. A deterministic minimum exists, but its acceptance is false. Transfer: make all candidate costs equal and explain why a tie break cannot create depth evidence.

![Cost curve](../figures-en/ch10/matching-cost.svg)

*Figure 10-3: Cost curve. An isolated low minimum is distinguished from several similar low minima; a low cost is not automatically a probability of correctness.*

### 10.3.4 Uniqueness, Occlusion, and Masks

L10 uses the runner-up cost minus the minimum cost as the uniqueness statistic, with threshold 0.01, and then requires the disparities of left-right correspondences to differ by no more than 1 pixel. These are deterministic criteria and must not be called calibrated probabilities. Repetitive structure may cause incorrect correspondences to be consistent in both directions; in real occlusions, there may be no corresponding point at all. Thus, the criteria reduce some errors but do not guarantee that all accepted points are correct.

Input boundaries, rectification coverage, search support, insufficient uniqueness, and left-right inconsistency are recorded separately. Occlusion ground truth is used only for scoring; the method cannot read it for free. **Classroom exercise E03:** For a flat cost curve and a double-minimum curve, fill in the rule-based output, confidence statistics, and invalidity reasons; then identify what conditions are still missing between “an integer d was output” and “reliable depth is available.”

### 10.3.5 Window Support and Cost Selection

Valid support for block matching is not determined just by the window center. Even if a candidate right-image center lies inside the image, its window may still extend beyond the boundary or include an invalid rectified row. Check the full support for every candidate before deciding whether it enters the cost comparison. If partial windows are used, the normalization and minimum sample count must be fixed; otherwise, a candidate based on only a few coincidentally similar points may receive an unfairly low cost. The fundamentals use full 3×3 support and evaluate all methods on a fixed interior rectangle.

SAD is sensitive to intensity differences. If the two views differ in exposure or color, the cost may increase even for a correct correspondence; an incorrect location with coincidentally similar brightness may instead win. A normalized cost or prior color correction can be used, but this changes the task and statistical conditions and must be ablated separately. The fundamentals fix same-color, noise-free texture to make it easier to check the geometry first. Introducing noise and color bias afterward and observing the best, runner-up, and left-right consistency can show which errors are caused by the image domain.

Repetitive texture allows multiple shifts to achieve low costs, and even a large window may span both near and far layers. Uniqueness rejection can reduce ambiguity but increase invalid regions; left-right checks can eliminate some asymmetric errors but accept certain mismatches that are consistent in both directions. The intersections of different criteria and the reasons for rejection should be recorded. Do not force every point to output depth to increase coverage, nor reject almost all points to obtain a low MAE. At a minimum, a proper report should include the fixed number of reference points, acceptance rate, error on visible points, and false acceptance in occluded regions, so readers can assess the tradeoffs.

## 10.4 Depth and Confidence

### 10.4.1 Triangulation for Parallel Stereo

For the rectified stereo model with matching principal points, the horizontal projections are fX/Z in the left image and f(X−B)/Z in the right image, measured relative to the principal point. Subtracting them gives:

$$
d=\frac{fB}{Z},\qquad Z=\frac{fB}{d},\qquad d>0.\tag{10-4}
$$

f and d are both in pixels, while B is in m, so Z is in m. This applies only under the rectification conditions just described; it is not a general division formula for arbitrary multi-camera systems. Invalid, zero, or negative disparities should produce invalid depth; substituting an arbitrary small positive number for the denominator generates a huge value without adding any evidence about distance.

**Worked example 10-6: 24 pixels.** f=800 pixels, B=0.06 m, and fB=48 pixels·m. For d=24, Z=2 m. If the baseline is mistakenly written as 60 while still claiming the unit is m, the result differs by a factor of one thousand. Correct units and valid matching are equally important input conditions.

### 10.4.2 Depth and Disparity Errors

For a small perturbation, with f and B fixed, compute the first-order change:

$$
\delta Z\approx-\frac{fB}{d^2}\delta d.\tag{10-5}
$$

The [disparity and distance](../figures-en/ch10/depth-disparity.svg) plot in Figure 10-4 shows that small disparities at long distances are more sensitive to pixel error. This first-order expression requires the perturbation to be sufficiently small relative to d; near zero, it should not be used to obscure matching instability. The exact value can always be checked using Equation (10-4).

![Disparity and distance](../figures-en/ch10/depth-disparity.svg)

*Figure 10-4: Disparity and distance. Small disparities at long distances are more sensitive to pixel error.*

**Worked example 10-7: Asymmetric error.** d=23 gives 48/23≈2.0869565 m, while d=25 gives 1.92 m. Relative to 2 m at d=24, the errors are +0.0869565/−0.08 m; the first-order estimate of ±1 gives approximately ∓0.083333 m, and the two sides are only approximately symmetric.

**Reasoning and transfer.** Depth changes are 48/23−2=2/23≈0.0869565 and 48/25−2=−0.08 m. Linearization uses −48/24² per pixel, giving −0.083333 for +1. Transfer: compare exact interval bounds when disparity uncertainty is no longer small.

**Worked example 10-8: Long range.** At d=8, Z=6 m; the first-order error for δd=+1 is −0.75 m. The exact value at d=9 is 5.333333 m, giving an error of −0.666667 m.

### 10.4.3 Confidence and Valid Rate

Depth evaluation should report at least the size of the fixed reference region, the number of accepted points, the number of those that are truly visible, disparity/depth error, and false acceptance in occluded regions. If all difficult points are rejected, the valid MAE may be small, but task coverage may be insufficient. A confidence map tells us how the algorithm selects points; it is not a map of known true errors.

**Worked example 10-9: Accuracy and coverage.** A region has 100 reference points. Method A accepts 90, with a visible-point MAE of 0.1 m; B accepts only 10, with an MAE of 0.01 m. The latter number alone is not enough to say that B is more suitable for complete portrait depth. A task can specify minimum coverage and maximum error, allowing both methods to fail. At occlusions, there are no correspondences visible in both the left and right views, and false acceptance should also be reported separately.

**Reasoning and transfer.** Acceptance fractions are 0.9 and 0.1. An application requiring ≥0.8 coverage and ≤0.05 m MAE rejects both. Transfer: keep the fixed reference denominator when reporting low-error accepted points.

### 10.4.4 Occlusion and Low-Texture Fallbacks

For invalid depth, one can preserve a null value, protect the subject, use a previous trusted estimate, or select a conservative application branch. Each fallback must specify the source and time of its information; a filled-in result must not be relabeled as matching ground truth. Even if a large flat wall is at a constant actual distance, the local images may not make it possible to identify the correct correspondence. Smooth inference uses an additional prior and should be distinguished from observational evidence.

L10 writes invalid depth as JSON null and does not use ε or an extremely distant value. The visualization marks invalid values in purple to avoid confusing them with near-zero disparity or genuinely distant regions. **Classroom exercise E02:** Complete the exact-depth and error table for 24/23/25; extend it to d=8 and explain why the effect of the same one-pixel error changes, rather than merely memorizing that “distant points are worse.”

### 10.4.5 Uncertainty and Distance Scale

Depth is an inverse function of disparity, so the same pixel interval corresponds to a wider distance interval at greater range. If d=24±1, the positive-depth interval is [48/25, 48/23], or approximately [1.92, 2.08696] m; if d=8±1, the interval is [48/9, 48/7], or approximately [5.33333, 6.85714] m. The interval is asymmetric; one cannot simply report “±the same number of meters” without noting the approximation. If the interval includes zero, the upper bound on distance may be unbounded, and a finite clamped value must not be presented as a definite range.

When calibration perturbations are also considered, the first-order relative change is approximately δZ/Z=δf/f+δB/B−δd/d. This expression follows from differentiating the product and reciprocal, and applies only to small errors; the signs also depend on the directions of the perturbations. If the errors in f, B, and d are correlated, the combined variance must also include covariance terms; one cannot simply add the squared errors. The basic H07 perturbs the parameters separately, keeping the other two fixed, and then compares the combined result; real calibration uncertainty requires independent data and an estimation mechanism.

Confidence statistics have a different source from the physical error intervals above. A large gap between the best and second-best costs does not directly yield a pixel standard deviation, and left-right consistency does not provide a reliable metric confidence probability. To calibrate statistics as error probabilities requires independent validation, stratification by distance and texture conditions, and coverage checks. The basic version keeps this as a deterministic selection rule. When passing depth to a bokeh application, also pass coordinates, scale, validity, and possible errors; otherwise, a heatmap with the same values cannot indicate whether the distance input is usable.

The tolerance for valid depth varies with the task. Coarse front-to-back ordering may tolerate larger metric errors, whereas precise reprojection may require smaller pixel residuals. A large metric error at long range does not necessarily mean the ordering is wrong, while even a small distance error nearby may cause a noticeable reprojection bias at a long focal length. Choose the depth, correspondence, or rendering task first, then specify units and thresholds. A low depth MAE in a region must not be directly described as accurate portrait boundaries. When Chapter 11 receives depth, alpha and hidden-information disclosures are also needed; geometric values are only part of the application input.

## 10.5 Zoom Fusion, Geometry, and Color Consistency

### 10.5.1 Target Viewpoint and Reprojection

To bring multiple color streams into a target viewpoint, one must know the 3D surfaces they correspond to, the target projection, and visibility. Known depth can be back-projected from the source image and then projected into the target, but multiple source points may land on the same pixel, or the target position may have no source data. Occlusion requires depth ordering and valid coverage; one cannot simply average all projected points.

The basic depth task differs from the task of continuous zoom on a full-featured phone. The latter must also select lenses, scale, exposure, transitions, and timing strategy. L10 establishes only geometric correspondence and provides two-layer counterexamples and a color comparison guide; full fusion is an advanced project. Having depth values does not automatically complete target resampling, color matching, or seam evaluation.

### 10.5.2 Planes, Rotation Approximation, and Disparity

A global homography can describe correspondences under conditions such as a specified plane or suitable pure rotation. In general 3D scenes, different depths produce different disparities, so a single plane model may not align both near and far layers. More model degrees of freedom are not a panacea either; a model may fit incorrect correspondences with very low residuals while distorting another layer.

**Worked example 10-10: Two-layer translation.** The background disparity is 2 pixels, and the foreground disparity is 6 pixels. If the whole image is aligned by compensating for the background's 2 pixels, the foreground is still off by 4 pixels; if compensation is made for the foreground's 6, the background is then off by 4. Figure 10-5, [Two layers and a seam](../figures-en/ch10/two-layer-fusion.svg), separates geometric residuals from intensity differences.

**Classroom exercise E04:** Choose a geometric model for this scene and explain what it cannot account for.

![Two layers and a seam](../figures-en/ch10/two-layer-fusion.svg)

*Figure 10-5: Two layers and a seam. Geometric residuals are separated from intensity differences.*

### 10.5.3 Color, Scale, and Weights

Even when geometric correspondence is correct, colors may still differ. First compare the shared linear color space and exposure scale, ruling out a mix of one already encoded image and another that is still linear. Simple per-channel gains represent only specific intensity changes and cannot automatically account for full spectral-response differences. Check color matrices and gamut limits against the conditions in Chapter 6.

**Worked example 10-11: Color seam.** The corresponding gray patches in the two streams are (0.4, 0.4, 0.4) and (0.48, 0.4, 0.36). Even if the pixel positions match perfectly, an equal-weight average still changes the hue; shifting the position of the right stream again will not resolve the intensity difference. Conversely, color gain cannot correct the foreground's four-pixel disparity. Fusion weights should record each position's contribution and reference fallback, making it possible to distinguish color-related causes from geometric ones.

### 10.5.4 Seams, Occlusion, and Fallback

A seam may be caused jointly by calibration, depth, resolution, color, time offsets, or occlusion. To diagnose it, first inspect near and far layers using a fixed crop, then examine color patches and timestamps. An ablation should change only one stage: enable/disable geometric correction, enable/disable color transformation, or change the time offset. If all stages are changed at once, “reduced seams” demonstrates only a change in the overall combination and does not support any single cause.

```mermaid
flowchart LR
  A[Dual-stream and timing contract] --> B[Target viewpoint and geometric coverage]
  B --> C[Shared color and intensity]
  C --> D[Valid weights and occlusion handling]
  D --> E[Fusion or reference fallback]
  E --> F[Near/far seams and resource evaluation]
```

*Figure 10-6: Multi-camera fusion pipeline. Each stage—timing contract, target viewpoint and coverage, shared color, valid weights and occlusion, fusion or fallback, and seam/resource evaluation—can fail independently and must record its reason.*

If any stage in Figure 10-6 fails, retain the reason and fallback rather than treating uncovered positions as successful fusion by default. Without trustworthy depth or synchronization, the application can reduce fusion strength or use a single stream; the tradeoff is reduced complementary benefit, which must still be accounted for.

### 10.5.5 Independent Experiments for Visibility and Color

Visibility in a two-layer composite can be established by depth ordering in the right-view depth map. If multiple left points project to the same right pixel, the nearer surface occludes the farther one; a far point still visible in the left image may therefore have no right-view correspondence. This label comes from the generator and is used only for scoring, not fed into matching. Comparing the method's rejection map with the true occlusion map distinguishes missed detections from false rejections. If the generated labels are read directly to filter points, the result is an ideal visibility upper bound and must be reported separately as using additional information.

For the color ablation, first fix correspondences using the known-geometry upper bound, then change only the gain of one channel and observe the seam; for the geometry ablation, fix the color and use an incorrect translation or calibration, then examine near- and far-layer residuals. For the timing ablation, move a person while keeping geometry and color fixed, and give the two streams different capture times. The three experiments locate three separate sources; timing misalignment and camera disparity must not both be attributed to calibration error. A full-fusion project can then combine these factors while retaining records for each stage.

Reprojection at occlusions also produces holes and duplicate projections. Forward splatting requires depth ordering to be determined, while inverse sampling requires target geometry and coverage; neither automatically restores hidden colors. Smoothing a seam may conceal double edges, and color adjustment may conceal brightness differences, but task geometry should still be evaluated using fixed edges or correspondences. A perceptual improvement over a limited range supports only an observation about that output; it does not prove true 3D structure or correct fusion at all distances. This distinction keeps the multi-camera depth thread clearly separate from the zoom application.

## 10.6 Calibration Errors, Occlusion, and Device Capability Limits

### 10.6.1 Geometry and Depth Metrics

Reprojection residual, disparity MAE, and depth MAE answer different questions. Reprojection checks image positions under given geometry; disparity is measured in pixels on the current grid; depth is measured in m, and at longer range the same disparity error has greater impact. The three columns cannot be used interchangeably just by renaming them. The criterion for a bad match must also be specified; for example, in this experiment the absolute disparity error must be greater than 1 pixel.

L10 is evaluated on a fixed interior rectangle and reported by low-texture, near-layer, far-layer, and overall regions. Accepted points that are truly occluded count as occlusion false acceptances; they are not mixed with the triangulation error for visible points into a single value. Input boundaries and invalid depth are still counted. If real captures have no reliable ground-truth depth, one can report only correspondences, proxy residuals, or limited observations, not produce a real MAE table.

### 10.6.2 Calibration, Color, and Timing Ablations

**Worked example 10-12: Focal-length error propagation.** Holding the correct d and B fixed, increasing f by 3% also increases Z by 3%. The 2 m at d=24 becomes 2.06 m, and the 6 m at d=8 becomes 6.18 m. If the perturbed parameter is the generated geometry or a rectification parameter, the matched d may also change, so this ratio alone can no longer explain the result. The basic ablation in L10 perturbs only f in the depth conversion, clearly isolating scale error.

**Reasoning and transfer.** Since Z=fB/d with d and B unchanged, f×1.03 multiplies Z by 1.03. Distances 2 and 6 become 2.06 and 6.18. Transfer: if wrong rectification also changes d, why is a pure three-percent interpretation incomplete?

A research group can also perturb the baseline, vertical rectification, color, and timing offset separately. Each time, keep the other inputs fixed to distinguish “the calibration supplied to the method was wrong” from “the generated scene actually changed.” Perturbation values are simulation settings, not device measurements. Trust in real calibration also requires data at different distances, focus settings, and operating conditions; success on one synthetic case does not establish usability on all devices.

### 10.6.3 Devices and Public Interfaces

Camera2 official multi-camera materials [R10-2] distinguish logical cameras from their physical cameras, and provide verification points such as capabilities, physical IDs, request keys, and synchronization types. The existence of a public API does not mean that all phones expose all lenses, nor that arbitrary combinations of dual-stream configurations can run simultaneously. An application should first enumerate the target device, check the required capabilities and valid sessions, and then measure actual exposure and timing relationships.

**Worked example 10-13: Device example—real multi-camera physical IDs, calibration, and disparity (`Pixel 11 Pro XL`, `kodiak`).** Querying Logical Camera `0` on an attached `Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37) via standard public Camera2 APIs (`Ch10MultiCamRunner.java`) returns `sensorSyncType = APPROXIMATE` and three physical camera IDs: **`2` (Wide, `6.90 mm`, `f = 2837.45 px`, `4080×3064`, origin)**, **`3` (Ultrawide, `2.02 mm`, `f = 1410.63 px`, `4032×3024`, `poseTranslation = [-16.79, +0.06, +0.87] mm`, baseline `B = 16.81 mm`)**, and **`4` (Telephoto, `19.52 mm`, `f = 12356.70 px`, `4032×3024`, `poseTranslation = [-30.05, -2.35, +5.76] mm`, baseline `B = 30.69 mm`)**. Capturing `Physical 2` and `Physical 3` simultaneously in one `SessionConfiguration` (`10A_wide_uw`), rectifying to `256×192` (`f = 178.04 px`, `fB = 2.993 px·m`), and running `depth.py`'s `stereo()` recovers median disparities **`d = 13 px`** on the near MIT bottle (`Z = 2.993 / 13 = 0.230 m`), **`d = 8 px`** on the mid focus chart (`Z = 0.374 m`), and **`d = 1 px`** on the far office (`Z = 2.993 m`, where a `0.5 px` error produces `±1.50 m` uncertainty via Eq. 10-5!). Simultaneously, `TotalCaptureResult.getPhysicalCameraTotalResults()` reveals real `APPROXIMATE` inter-camera timestamp skew of `−0.64` to `−6.11 ms` on Wide+UW and up to `+12.50 ms` on Wide+Tele during AE convergence. Classroom follow-up: if an application obtains only two physical IDs (`2`, `3`) and ignores both `poseTranslation` and the Logical-0 `1.18×` HAL crop scale, can it still report trustworthy metric depth?
The classroom device card records the system version, camera IDs, stream dimensions, formats, whether the required fields are readable, and the actual results. Documentation supports interface semantics, device logs support the current configuration, and real data supports algorithm performance; keep these three types of evidence separate. **Classroom exercise E05:** Audit a report that says only “dual-camera synchronization succeeded, ” and identify missing information about camera grouping, calibration, stream combinations, timestamps, and evaluation references.

### 10.6.4 Resources, Failures, and Transfer

The two RGB streams, rectified images, disparity, costs, validity maps, and output each consume resources. If all candidate costs are stored for every pixel, a larger search range may also increase temporary storage; streaming implementations that retain only the best and second-best candidates use a different representation. The bytes of the two input images alone cannot specify total peak memory. Processing time, acquisition span, and request waiting time must also be distinguished.

This chapter's T0 can verify signs, occlusion, rejection, and error propagation without device permissions. It does not represent an actual multicamera deployment. When passing depth to Chapter 11, also pass validity, scale, target viewpoint, and reference time; bokeh must not inherit the assumption that all depth values are accurate. P04 can investigate calibration and fusion errors, while the P03 device route first verifies public capabilities and the data contract.

### 10.6.5 From Documentation to Device Evidence

Device experiments establish evidence in three steps. First, confirm fields and stream rules from official documentation, recording versions and required capabilities. Second, query the specific device and save logical/physical groupings, stream dimensions, formats, and result fields. Third, perform actual capture and check frame numbers, exposure, timestamps, color, and image content. Documentation describes what can be expressed, queries describe what the device declares, and capture describes what occurred with the current configuration. No step can replace the other two.

A synchronization-type field cannot directly be described as proving that two optical capture times are identical. Dynamic scenes also require exposure intervals, intersensor timing differences, and row readout information; callbacks arriving close together may result from buffer scheduling. If the goal is depth for fine motion, demonstrate the conditions using actual data and clock semantics. Static calibration may allow a different timing tolerance. Write these requirements into the task card so that conclusions from the basic T0 are not mistakenly transferred into a claim that dual cameras on any phone are usable.

Resource validation also has layers: the bytes of two RGB float32 images form a tightly packed representation model, the number of SAD candidate reads forms an algorithmic work model, Python kernel time is a measurement of execution on the current computer, and phone memory and power require device tools. Keep failed real stream combinations, missing metadata, and insufficient valid coverage in the report. Final acceptance of the current experiment requires verifiable coordinates and units, visible occlusion and rejection, explainable parameter perturbations, and reproducible quality files; automatic calibration, actual synchronization, and continuous zoom remain separate follow-up tasks.

Validation files should preserve calibration coordinate conventions and versions, rather than matrix numbers alone. Comparing two 3×3 arrays directly is not fully meaningful if one describes the original grid and the other the rectified, cropped grid. Independent scenes require the same units and parameter-use rules; refitting on validation images cannot still be claimed as transfer of fixed calibration. If recalibration is performed, create a new configuration and record the data used. Whether intrinsic parameters are updated after a focus change or lens switch on a real device must also be confirmed from metadata and tests, rather than inferred from a correct projection in the preceding scene.

Null values for invalid matches must also be consistent across files: use null in JSON, empty fields in CSV, an explicit color in visualizations, and retain the reason in the application card. Do not retain null values at one stage and then default them to extremely distant depth at the next. Checking propagation from matching to depth and then to the application can reveal many apparent bokeh errors that actually originate in the loss of invalid states. This interface check is part of this chapter's acceptance criteria, alongside depth MAE.

### 10.6.6 Real-Device Dual-Physical-Camera Stereo, Sync Skew, and Zoom Fusion (`Pixel 11 Pro XL`, `kodiak`)

**In plain terms.** Two of the phone's physical cameras were streamed at the same time to test calibration, stereo depth, and zoom fusion. The two cameras were not perfectly synchronized (up to about 12 ms apart when their exposure times differed). The image the HAL delivers is cropped, so the calibration matrix must be adjusted to match it. Stereo matching recovered depth for textured objects but correctly refused the plain white desk, and the wide and telephoto cameras recorded different colors for the same gray fabric, so zoom fusion needs color matching as well as geometric alignment.

To verify Chapter 10's three-step device evidence procedure (documentation → capability/calibration query → real dual-physical capture), we extended `BookCamCapture` with [`Ch10MultiCamRunner.java`](../companion/common/android_app/src/com/book/camcapture/Ch10MultiCamRunner.java) using 100% public `OutputConfiguration.setPhysicalCameraId(...)` and `TotalCaptureResult.getPhysicalCameraTotalResults()` APIs, capturing simultaneous dual-physical streams (`ch10_kodiak`) of a three-layer indoor scene (near MIT bottle + notebook, mid focus/color chart on cubicle wall, far office partition, plus flat white desk) via [`capture_ch10.py`](../companion/chapter_10/capture_ch10.py) and analyzing them with [`analyze_ch10.py`](../companion/chapter_10/analyze_ch10.py). The complete 11 MB archive is backed up in [Google Drive `ch10_kodiak`](https://drive.google.com/drive/folders/1yjg6TexThE2URbiM5e8nx25bl9QuT2lW), with compact rectified stereo pairs and CSVs retained in `english/data/captures/ch10_kodiak/`.

- **Simultaneous physical streaming & `APPROXIMATE` sync skew (`Sec. 10.1.3`, `10.6.5`):** Logical Camera `0` (`sensorSyncType = APPROXIMATE`) streamed **both `10A` Wide+Ultrawide (`2+3`, 5 frames)** and **`10B` Wide+Telephoto (`2+4`, 3 frames)** simultaneously at `2048×1536`. Measured `SENSOR_TIMESTAMP` skew ranged from **`−0.64` to `−6.11 ms`** on `10A` and **`+11.99 / +12.50 ms`** on `10B` frames 1–2 (while Wide exposure `10.3–11.3 ms` differed from Tele `23.7–23.9 ms`), dropping to **`−0.84 ms`** once both exposures converged to `33.3 ms`.
- **HAL scaler crop vs. active-array intrinsics (`Sec. 10.2.4`, `Ex. 10-3`):** Full active-array focal ratio is `f_wide / f_uw = 2837.45 / 1410.63 = 2.01×`, yet Logical-0 `1×` streams crop Ultrawide so empirical magnification is **`1.18×`** — demonstrating why uncropped static `K` must be updated by `K' = A K` before rectification.
- **3-layer epipolar parallax along `poseTranslation` (`16.79 mm` vertical baseline):** Aligning the mid-plane focus chart (`med_dx = −0.07, med_dy = −0.01 px` at `1024×768`) reveals pure vertical parallax across depth layers: **Near Bottle `dy = +20.94 px`**, **Near Notebook `+21.90 px`**, and **Far Office `−26.74 px`** (`|dx| < 0.9 px`), matching Camera2's vertical `poseTranslation` (`[0.12, 16.79, −0.86] mm`).
- **Metric stereo depth & accuracy-vs.-coverage (`Sec. 10.4`, `Ex. 10-9`):** Running `depth.py`'s strict `3×3` SAD + uniqueness + L/R consistency directly on the rectified `256×192` pair (`f = 178.04 px`, `B = 16.81 mm`) recovers **`0.230 m`** (Near Bottle, `d = 13 px`), **`0.200 m`** (Near Notebook, `d = 15 px`), **`0.374 m`** (Mid Chart, `d = 8 px`), and **`2.993 m`** (Far Office, `d = 1 px`, `σ_Z = ±1.50 m` at `σ_d = 0.5 px`) at `5.8%` sparse coverage while cleanly rejecting **`98.5%`** of the flat white desk (`1.5%` valid). Dense `StereoSGBM` + texture/L-R filtering achieves **`47.1%`** valid coverage while masking occlusions and low-texture regions in explicit purple.
- **Wide+Tele FoV overlap & real cross-camera color seam (`Ex. 10-1`, `10-11`):** Telephoto (`f = 12356.7 px`, `B = 30.69 mm`) covers only **`23.0%`** linear (`5.3%` area) of Wide's FoV while delivering crisp `4.35×` weave detail. On the identical gray cubicle fabric captured simultaneously (`−0.84 ms` skew), Wide reads **`[0.523, 0.511, 0.499]`** while Tele reads **`[0.591, 0.564, 0.530]`** (`ΔRGB = [+0.068, +0.053, +0.031]`), proving why zoom fusion requires cross-camera color matching independently of geometric alignment.

Table 10-2 summarizes the real-device calibration, synchronization, depth, and color-seam measurements.

*Table 10-2: Real-device `Pixel 11 Pro XL` (`kodiak`) physical-camera calibration, `APPROXIMATE` sync skew, `depth.py` metric stereo depth & uncertainty, and Wide+Tele FoV/color seam audit (`ch10_kodiak`).*

| Physical Camera / Region (`kodiak` Logical `0`) | Focal / Scale or ROI | Valid Coverage | Measured Parallax or `d` | Metric Depth `Z` (m) | `σ_Z` (`0.5 px`) / `+3% f` | Key Multi-Camera Finding |
|---|---|---:|---:|---:|---:|---|
| Physical `2` Wide (Primary origin) | `6.90 mm` (`f=2837.5 px`) | `100%` target | `B = 0.00 mm` | — | — | Reference coordinate frame (`PRIMARY_CAMERA`) |
| Physical `3` Ultrawide (`10A` sim. `2+3`) | `2.02 mm` (`f=1410.6 px`) | `1.18×` HAL crop | `B = 16.81 mm` | — | Skew `−0.6..−6.1 ms` | Vertical baseline along sensor Y axis |
| Physical `4` Telephoto (`10B` sim. `2+4`) | `19.52 mm` (`f=12356.7 px`) | **`23.0%` lin. FoV** | `B = 30.69 mm` | — | Skew `−0.8..+12.5 ms` | Real color seam `ΔRGB=[+.068, +.053, +.031]` |
| `10A` Near Notebook (`depth.py` `256×192`) | High-tex foreground | `13.4%` | `d = 15 px` | **`0.200 m`** | `±0.007 m` / `0.206 m` | Closest marble pattern; tight uncertainty |
| `10A` Near MIT Bottle (`depth.py`) | Crisp red text | `4.8%` | `d = 13 px` | **`0.230 m`** | `±0.009 m` / `0.237 m` | Text accepted; flat white bottle rejected |
| `10A` Mid Chart & Wall (`depth.py`) | Focus/color chart | `7.7%` | `d = 8 px` | **`0.374 m`** | `±0.023 m` / `0.385 m` | Matches AF focus distance (`2.2 D ≈ 0.45 m`) |
| `10A` Far Left Office (`depth.py`) | Distant partition | `6.7%` | `d = 1 px` | **`2.993 m`** | **`±1.497 m`** / `3.083 m` | `1/d²` uncertainty explodes `167×` vs. bottle |
| `10A` Flat White Desk (`depth.py`) | Low-texture plane | **`1.5%`** | — | — | **`98.5%` rejected** | Low-texture ambiguity gate working cleanly |

![Real Pixel 11 Pro XL (kodiak) dual-physical stereo rectification, three-layer vertical parallax, dense disparity with purple invalid masking, and depth.py…](../figures-en/ch10/ch10_real_kodiak_stereo_depth.png)

*Figure 10-7: Real `Pixel 11 Pro XL` (`kodiak`) dual-physical stereo rectification, three-layer vertical parallax, dense disparity with purple invalid masking, and `depth.py` metric depth uncertainty.*

![Real Wide+Telephoto FoV/color seam, measured APPROXIMATE sensor timestamp skew, and focal-length scale-error propagation](../figures-en/ch10/ch10_multicam_zoom_sync_and_ablation.png)

*Figure 10-8: Real Wide+Telephoto FoV/color seam, measured `APPROXIMATE` sensor timestamp skew, and focal-length scale-error propagation.*

## Chapter Summary and Comprehension Check

Multi-camera processing needs a geometry contract before any algorithm. The pinhole model maps camera coordinates to pixels through the intrinsics K, the extrinsics R and t relate coordinate systems, and distortion and calibration must use consistent units. After rectification, corresponding points lie on the same row, and depth follows from disparity as Z = fB/d. Because depth is inversely proportional to disparity, a fixed pixel error causes much larger depth errors at long range. Block matching must also reject ambiguous, occluded, and low-texture matches, and coverage should be reported alongside accuracy. Fusing streams for zoom adds color and timing contracts: geometric alignment does not remove color seams, and unsynchronized streams make moving scenes inconsistent. On the real device, the logical/physical camera API, the measured synchronization skew, and the Wide+Tele color difference illustrate each contract.

After completing this chapter, answer the following without looking at the text:

1. Which coordinate system does each point belong to, and are f and d expressed in units of the same pixel grid?
2. Do the rectification conditions required by the disparity-to-depth formula actually hold?
3. Are depth error and valid coverage both reported?

## Homework

Advanced undergraduates may choose H01–H06; graduate students add H07–H08. For selected conceptual teaching, the instructor assigns conceptual questions. Table 10-3 lists the homework problems.

*Table 10-3: Chapter 10 homework problems (H01–H06 core; H07–H08 research extensions).*

| ID | Question |
|---|---|
| H01 | Distinguish intrinsic and extrinsic parameters, distortion, rectification, disparity, and depth. Draw the coordinates and explain the effects of scaling/cropping. |
| H02 | Given f=800, B=0.06 m, and d=24/23/25, calculate depth and the exact error relative to 2 m. |
| H03 | With δd=+1, compare first-order and exact errors at d=24 and 8; discuss reliability near zero disparity. |
| H04 | Why do low reprojection residuals, low matching costs, or high confidence statistics fail to prove complete correctness? |
| H05 | Give two causes and distinguishing checks for each of near/far misalignment, depth jumps, and cross-camera seams. |
| H06 | Freeze coordinates, search, boundaries, rejection, occlusion, metrics, and development/validation for stereo with known calibration. |
| H07 | Perturb f, B, and rectification parameters separately with the same input; distinguish label error from estimation error and report propagation. |
| H08 | Ablate geometry, color, and timing in fusion; score near/far and occluded regions separately, and verify the device and resources. |

## Lab L10: Known Calibration, Disparity, and Depth

**Companion code & dataset:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 10: [`depth.py`](../companion/chapter_10/depth.py) (rectified disparity matching, left-right consistency, and depth uncertainty), [`capture_ch10.py`](../companion/chapter_10/capture_ch10.py) (simultaneous Android Camera2 dual-physical capture via [`Ch10MultiCamRunner.java`](../companion/common/android_app/src/com/book/camcapture/Ch10MultiCamRunner.java)), [`analyze_ch10.py`](../companion/chapter_10/analyze_ch10.py) (real multi-camera rectification, `Z = fB/d`, sync skew, zoom seam, and Figures 10-7/10-8), and [`run_lab_l10.py`](../companion/chapter_10/run_lab_l10.py) (offline Lab L10 verification), plus [`registration.py`](../companion/chapter_08/registration.py) and [`data_pack.py`](../companion/chapter_18/data_pack.py). Full `Pixel 11 Pro XL` (`kodiak`) dual-physical dataset (`11 MB`): [Google Drive `ch10_kodiak`](https://drive.google.com/drive/folders/1yjg6TexThE2URbiM5e8nx25bl9QuT2lW).

### L10.1 Input and Fixed Configuration

The complete companion implementation lives in [`english/companion/chapter_10/`](../companion/README.md). `CH10-L10-V1` is a two-layer synthetic pinhole stereo pair at 24×40, with f=80 pixels and B=0.06 m. Disparities 2/6 correspond to 2.4/0.8 m. These parameters suit small arrays and must not be mixed with the 800-pixel worked example in the main text. The development seed is 10 and the validation seed is 110; the data includes random texture, flat patches, and occlusion.

The generator uses depth ordering in the right viewpoint and saves the true visibility of each left-image point; method inputs do not include true disparity or occlusion labels. The right input has already been shifted down one row; the helper rectifies it using the given parameters and retains coverage. Fix RGB SAD at 3×3, d=1…8, a tie rule favoring smaller d, a second-best cost gap of 0.01, and a left–right difference limit of 1. Evaluate the interior rectangle x∈[9,38), y∈[2,22), rather than allowing each method to crop freely.

### Assigned depth and calibration transfer

Implement [the stereo/depth interfaces](../companion/chapter_10/depth.py): positive-disparity matching, reverse consistency, invalid-depth propagation and first-order uncertainty. A short demonstration maps d = [4, 0, −1] with f = 120, B = 0.06 and valid flags to depth [1.8, invalid, invalid]. The zero/negative values must not become distant finite depths. For sigma_d = 0.25 pixels, the valid first-order sigma_Z is 0.1125 m.

The assigned [`depth.py`](../companion/chapter_10/depth.py) route uses 24×32 scalar images, f = 120, B = 0.06, d≤6 and a 0.5-pixel consistency threshold; original L10 uses RGB, d=1..8, f = 80 and a one-pixel threshold. Do not combine their result scales. For transfer, increase only the conversion focal length from 120 to 132: the same matched d = 4 yields 1.98 m. Keep truth and matching fixed to isolate calibration scale error.

Submit source/target coordinate diagrams, disparity/validity/costs, fixed-region error and coverage, one mismatch ablation and an occlusion failure. The real-device `ch10_kodiak` captures verify physical calibration queries, dual-stream `APPROXIMATE` sync skew, three-layer stereo depth, and Wide+Tele FoV/color seams; full automatic multi-camera calibration optimization and continuous zoom blending remain advanced projects.

### L10.2 Four-Hour Procedure

1. Contract and hand calculations, 25 minutes: draw coordinates and verify positive disparity, meters, and pixels.
2. Rectification checks, 55 minutes: compare the original and rectified right images; inspect row differences, masks, and intrinsic parameters.
3. Matching and depth, 65 minutes: run direct matching and uniqueness/consistency rejection, retaining costs and null values.
4. Error ablation, 60 minutes: evaluate textured/low-texture/occluded regions separately; increase only the f used for depth conversion by 3% (and 10%), then validate on real `ch10_kodiak` rectified Wide+Ultrawide pairs.
5. Report, 35 minutes: submit geometry diagrams, stages, regional coverage and error, failures, and resources.

```sh
# 1. Run end-to-end offline Lab L10 checks (Worked Examples 10-2..10-12, T11 stereo & real kodiak Wide+UW pair):
PYTHONPATH=english python3 -m companion.chapter_10.run_lab_l10 --data english/data/captures/ch10_kodiak --output /tmp/ch10-l10

# 2. Run standalone T11 synthetic stereo & focal-perturbation module:
PYTHONPATH=english python3 -m companion.chapter_10.depth --output /tmp/ch10-depth

# 3. Optional live Android Camera2 simultaneous dual-physical capture & full analysis:
PYTHONPATH=english python3 -m companion.chapter_10.capture_ch10 --serial <DEVICE_SERIAL> --out english/data/captures/ch10_live --install-apk
PYTHONPATH=english python3 -m companion.chapter_10.analyze_ch10 --data english/data/captures/ch10_live --figures english/figures-en/ch10
```

The companion scripts write `depth.json`, `stereo.npz`, `ch10-sync-skew.csv`, `ch10-stereo-regions.csv`, `ch10_summary.json`, `CH10_REPORT.md`, and Figures 10-7 and 10-8. Invalid depth entries remain explicit `NaN`/`null` and render in purple rather than being filled with distant finite values.

### L10.3 Submission and Boundaries

Submit a 2–3-page report, rectification comparisons, a coordinate and calibration card, disparity/depth/confidence statistics, valid coverage and false acceptance of occlusions, one ablation, and failures. Grading weights are problem 15%, method 25%, reproduction 20%, evaluation 25%, and limitations 15%. Graduate students may replace some operations with rectification perturbation or fusion, but must still state the basic depth conditions clearly.

Complete real-device calibration tables, timestamp skew logs, and stereo depth metrics are archived in [`CH10_REPORT.md`](../data/captures/ch10_kodiak/CH10_REPORT.md) and [Google Drive `ch10_kodiak`](https://drive.google.com/drive/folders/1yjg6TexThE2URbiM5e8nx25bl9QuT2lW). Full multi-view bundle adjustment and learned stereo networks remain research extensions.

## Project Starting Point and Key Terms

Deliver a multicamera geometry and correspondence card covering coordinates, K/R/t, timing, color, target viewpoint, match validity, and occlusion. Chapter 11 uses it to select branches where depth is usable; the device route first verifies input capabilities.

Table 10-4 lists the key terms and abbreviations introduced in this chapter.

*Table 10-4: Key terms and abbreviations in Chapter 10.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Intrinsic parameters | K | Parameters projecting camera coordinates to pixels (focal length in pixels, principal point) |
| Extrinsic parameters | R, t | Rigid rotation and translation between coordinate systems |
| Lens distortion | — | Deviation of real projection from the pinhole model |
| Reprojection residual | — | Pixel distance between observed points and points predicted by the calibrated model |
| Rectification | — | Remapping that places correspondences on the same image row |
| Disparity | d | Horizontal position difference between correspondences in rectified coordinates |
| Baseline | B | Distance between the two camera centers |
| SAD block matching | Sum of absolute differences | Window-based cost used to search for correspondences |
| Uniqueness statistic | — | Separation between the best and runner-up costs; not a probability |
| Left–right consistency | — | Check that matches found from each image agree |
| Occlusion | — | A surface that is visible from one viewpoint but not the other |
| Logical / physical camera | — | A Camera2 logical device and the individual physical cameras behind it |

## References and Further Reading

[R10-1] Zhang, *A Flexible New Technique for Camera Calibration*, IEEE TPAMI, 2000; author's technical report MSR-TR-98-71. Used as an introduction to calibration tasks and projection.

[R10-2] Android Developers, *Multi-camera API*. An entry point for logical/physical cameras and capability verification; specific devices require separate testing.

See the [Companion Code Index](../companion/README.md), the [Chapter 10 Real-Device Multi-Camera Report](../data/captures/ch10_kodiak/CH10_REPORT.md), and the [Chapter 10 Google Drive Dataset Archive (`ch10_kodiak`)](https://drive.google.com/drive/folders/1yjg6TexThE2URbiM5e8nx25bl9QuT2lW) for complete calibration dumps, sync skew logs, and raw dual-physical pairs.
