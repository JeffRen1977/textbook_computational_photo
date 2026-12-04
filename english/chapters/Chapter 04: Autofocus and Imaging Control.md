# Chapter 04: Autofocus and Imaging Control

Return to the portrait by the window: the face is nearby, the buildings outside the window are far away, and the person may also move slightly. The camera has already measured sharpness at several lens positions; where should it move next? If the previous frame looks sharper, did the lens find the correct position, or was exposure increased, sharpening strengthened, or the measurement region shifted to the window frame? If a high score is read immediately after issuing a command to a new position, can it be attributed to that new position? This chapter starts from these questions and organizes autofocus (AF) as a closed loop of “observation → decision → execution → wait → observe again.”

**Learning objectives**

After completing this chapter, you should be able to:

1. Explain the different observations provided by contrast detection and phase detection, and state the conditions connecting sharpness scores, phase error, and true focus.
2. Design a full scan or coarse-to-fine search for a given stack of focus positions, recording the read order, number of measurements, stopping conditions, and failure fallback.
3. Diagnose focus problems caused by weak texture, multiple depths, motion, or execution delays based on image, position, and timing records, and propose checks that distinguish among candidate causes.

Prerequisites are the imaging blur and sensor concepts in CH02, and the data domains and local processing in CH03. The fundamentals require only array operations and function curves; control theory or driver development is not required. Allow 60–90 minutes for reading, 90 minutes for discussion and approximately 2 hours for core Lab L04; calibration/recovery adds about 1 hour. These estimates await a student trial. Core scope is CDAF, frame association and failure evidence; fitted PDAF and optional device logging are advanced. The historical L04 route connects to [T06 control](../units/t06-control.md), but AF's lens-position contract differs from AE's exposure controller. All position curves, blur parameters, and control thresholds are instructional constructs; position indices 0–8 are not millimeters, diopters, or motor codes for any particular phone. Device observations are an optional task after checking device capabilities, and student and instructor materials are maintained separately.

## 4.1 Imaging Blur and Sharpness Metrics

### 4.1.1 Defocus, Motion, and Processed Edges

The thin-lens model in CH02 explains that when the image distance is set for one object distance, a point at another object distance may form a circle of confusion on the sensor. Changing the lens-group position changes which depths have points close to the ideal image plane. The target of focusing must therefore include the subject: focusing on the face and focusing on the buildings outside the window are two different tasks. Lens position is only one control variable; it cannot eliminate all imaging blur.

Motion blur is caused by relative motion during exposure. Even when the optical focus is correct, the outline of a moving person may streak in the direction of motion; shortening exposure or reducing relative motion changes this, whereas simply moving the lens may not help. Smoothing in CH03 may weaken edges, while unsharp masking may create overshoot and bright halos. These processing differences also change how sharp an image appears, but do not add spatial information actually captured in the same exposure.

First inspect a local profile, then list possible causes. For example, a narrow edge becoming a broad transition may result from defocus, motion, smoothing, or resizing; bright and dark bands on either side of an edge may be related to sharpening. If only the final JPEGs are compared, and it is unknown whether exposure, processing, and resizing were the same, the difference cannot be uniquely attributed to AF. The following experiment first holds these factors fixed and uses reconstructible images to establish an inspectable observation interface.

```mermaid
flowchart LR
    S["Subject and fixed ROI"] --> I["Image in specified data domain"]
    I --> O["Sharpness or phase observation"]
    O --> D["Candidate, confidence, and stop decision"]
    D --> C["Position command"]
    C --> A["Actuator movement"]
    A --> W["Wait for stabilization and frame pairing"]
    W --> I
    M["Exposure, gain, processing, scene changes"] -.-> I
    W -.-> O
```

*Figure 4-1 Instructional AF closed loop. Execution and waiting occur between the position command and a valid observation; disturbances can also change the image.*

### 4.1.2 Sharpness Statistics with a Fixed Domain and ROI

This chapter first computes adjacent differences on a normalized linear-luminance array. For a one-dimensional array x of length n, only interior adjacent elements are used: no zero padding, and the end is not connected to the beginning:

<!-- equation-source
$$
F(x)=\frac{1}{n-1}\sum_{i=0}^{n-2}(x_{i+1}-x_i)^2\tag{4-1}
$$
-->
![Equation (4-1)](../figures/equations/ch04-4-1.svg)

This is the average gradient energy and reflects the strength of changes between adjacent samples. If x is dimensionless, F is also dimensionless; if x is in DN, F has a scale of DN². Changing the normalization scale also changes the score, so thresholds for the two scales cannot be directly interchanged.

The two-dimensional statistic uses horizontal and vertical adjacent pairs inside a rectangular region of interest (ROI). Let E be the set of all such adjacent pairs, with each pair counted once:

<!-- equation-source
$$
F_\Omega=\frac{1}{\lvert E\rvert}\sum_{(u,v)\in E}(x(v)-x(u))^2\tag{4-2}
$$
-->
![Equation (4-2)](../figures/equations/ch04-4-2.svg)

The ROI uses left-inclusive, right-exclusive coordinate ranges, with coordinates starting at 0; differences are formed only within the region, not across the ROI boundary. An h×w rectangle contains h(w−1)+(h−1)w pairs. The L04 16×16 ROI has 480 pairs, with 240 each in the horizontal and vertical directions. Freezing the boundary this way prevents another implementation from producing a different score through zero padding or by counting boundary pairs more than once.

**Worked example 4-1: Two transitions of the same step edge.** The sharp array [0, 0, 1] has adjacent differences [0, 1], F=0.5; the blurred array [0, 0.5, 1] has adjacent differences [0.5, 0.5], F=0.25. In this example, with the same scale, region, and edge amplitude, the broader transition has the lower score. This supports the local comparison here, but does not prove that scores strictly decrease with defocus for all natural images.

The squared differences are [0, 1] and [0.25, 0.25]. Dividing by two keeps the pair count fixed. An array [0, 0, 2] scores 2: amplitude alone changes the value fourfold. Transfer: can a resized or brighter edge be ranked without repeating the normalization contract?

### 4.1.3 Confounding from Noise, Texture, and Sharpening

**Worked example 4-2: A flat region can also score highly.** [0.5, 0.5, 0.5] has F=0; after adding an alternating perturbation it becomes [0.4, 0.6, 0.4], F=0.04. There are no new subject edges here; the score comes entirely from the perturbation. If independent zero-mean noise with variance σ² is added to each sample, the noise variance in each difference is 2σ²; when the cross-term expectation is zero:

<!-- equation-source
$$
\mathbb{E}[F(x+e)]=F(x)+2\sigma^2\tag{4-3}
$$
-->
![Equation (4-3)](../figures/equations/ch04-4-3.svg)

This expectation assumes independent adjacent noise with equal variance, and does not directly apply to correlated noise created by denoising. The actual score over a finite region still fluctuates. Therefore, an increase in score may be due to stronger edges or increased noise. When exposure, analog gain, or processing changes, check these conditions first before interpreting focus changes.

**Worked example 4-3: Overshoot raises the proxy score.** Change [0, 0, 1] to the processed [0, −0.25, 1.25], for which F=(0.0625+2.25)/2=1.15625, higher than the original 0.5. If it is then clipped back to [0, 1], the result of this three-point example returns to [0, 0, 1]. Thus, the stage at which the score is measured is also part of the experimental contract; do not mix an unclipped sharpened output with another final image.

Texture also determines the score scale. Even when a checkerboard, window frame, and skin region are all accurately in focus, their gradient scores may differ. A high score for the window frame does not mean that it is more suitable as the subject than the face. For a flat region without sufficient variation, allow for “insufficient observation” rather than forcing a unique focus position from nearly identical scores.

**Classroom exercise E01: Score and blur.** Calculate F for [0, 0, 1], [0, 0.5, 1], and [0.4, 0.6, 0.4]. For each, explain what interpretation the score difference supports and which fixed conditions are still missing; what error would be made by labeling the third array “sharpest”?

## 4.2 Contrast Detection and Coarse-to-Fine Search

### 4.2.1 From Score Curves to CDAF

Contrast-detection autofocus (CDAF) compares image statistics at different positions and proposes candidates through a search. A single score usually does not indicate the direction of movement; multiple positions must be compared, or previous valid observations must be used to establish a local trend. The result is a “candidate under the current task, current ROI, and current score definition, ” not an unconditional answer for the true object distance.

Below, discrete positions and scores specified by the agenda are used. Each position corresponds to one stabilized, correctly paired observation; noise is not included initially.

| Position index p | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| Single-peak score | 2 | 5 | 9 | 16 | 25 | 18 | 10 | 6 | 3 |
| Plateau score | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| Double-peak counterexample score | 2 | 22 | 12 | 10 | 18 | 15 | 14 | 8 | 2 |

*Figure 4-2 Discrete curve table showing a single peak, a plateau, and a double peak. The three rows are instructional inputs, and the scores are in a stipulated arbitrary scale; they cannot be directly compared with the absolute values of image gradients in L04.*

“Single peak” here means that, moving along the discrete positions toward the unique maximum, the score strictly increases, and strictly decreases after passing it. Real-world plateaus, noise, and different depths can violate this condition. A search design should first state when the single-peak condition can be used, and then include inputs that violate it in failure diagnosis.

### 4.2.2 Full-Scan Baseline

A full scan reads 0, 1, 2, 3, 4, 5, 6, 7, 8, updating the current best candidate each time. In the event of a tie, this chapter selects the smaller position index as a temporary value while retaining the tie information; this rule is only for reproducibility and does not turn a tie into a unique focus. After reading the complete discrete interval, the maximum score within that interval can be determined; positions outside the interval that were not measured are not covered by this conclusion.

**Worked example 4-4: Baseline with nine observations.** The candidates along the single-peak curve are, in order, 0, 1, 2, 3, 4, 4, 4, 4, 4, ending at p=4, F=25. The search used 9 valid observations at 9 distinct positions. The last measurement position is 8, and the best candidate is 4; in actual operation, the lens must also return to the candidate for confirmation. This step is not part of the H02 reads in the nine-measurement search; L04 lists the confirmation read and return wait separately.

The cached candidate maximizes only observations seen so far. After five reads it happens to equal the eventual answer, but four positions remain uncovered. Full coverage costs nine captures, and independent confirmation costs a tenth. Transfer: if a six-read budget stops at 5, which conclusion survives and which state must be withheld?

A full scan provides both an algorithmic baseline and a way to detect curve shapes. But “scanning all positions” still does not guarantee the correct subject: if the ROI contains a more textured background, the full scan may reliably find the background's score peak. It eliminates one kind of uncertainty—missing discrete positions—but does not eliminate errors in the task or observation definition.

### 4.2.3 Coarse Scan and Local Refinement

The coarse-to-fine method first reads the even positions 0, 2, 4, 6, 8, then reads the as-yet-unmeasured adjacent positions on both sides of the best coarse candidate, in ascending index order. Measured values are stored in a cache; when an old value is needed, it is read directly from the cache, and only another image capture counts as a repeated observation.

**Worked example 4-5: Candidate with seven observations.** The coarse-stage scores on the single-peak curve are 2, 9, 25, 10, 3, and the coarse candidate is 4. The adjacent positions 3, 5 have not yet been measured; reading them gives 16, 18. The complete trajectory is 0, 2, 4, 6, 8, 3, 5, and the final candidate remains 4. This uses 7 observations at 7 distinct positions, 2 fewer than a full scan. For a strictly single-peaked discrete input, the unmeasured fine positions adjacent to the best coarse position are sufficient to cover any fine position that could be better than it; this conclusion requires the curve to remain unchanged.

There are five coarse captures and two new neighbor captures. A cache lookup at 4 adds no frame, whereas returning and confirming requires a capture and possibly settling. Transfer: if the coarse winner is endpoint 0, why is only neighbor 1 added, and why can six reads still lack separation?

| Step | Requested position | Score this time | Current candidate | New measurement/cache | Cumulative search observations |
|---|---|---|---|---|---|
| 1—5 | 0, 2, 4, 6, 8 | 2, 9, 25, 10, 3 | 4 | All newly measured | 5 |
| 6 | 3 | 16 | 4 | Newly measured | 6 |
| 7 | 5 | 18 | 4 | Newly measured | 7 |
| Candidate check | 4 | 25 | 4 | Cache | 7 |
| Confirmation after return | 4 | Remeasurement | To be checked | Newly measured | Search 7, confirmation 1 |

*Table 4-1 Example search trajectory. The last row is confirmation after execution; it cannot be treated as a free cache read.*

### 4.2.4 Stopping, Repetition, and Fallback

**Worked example 4-6: Reading fewer times can still miss a peak.** For the bimodal counterexample in Figure 4-2, the coarse stage selects p=4, F=18, and still selects 4 after the local reads 3 and 5. A complete full scan, however, selects p=1, F=22. The second peak lies between two coarse sampling points, and the local refinement does not visit it. If the generated label defines the valid positions as {1}, the selected position is 3 index steps from the valid set. Even if the measured sample has a prominent peak, this cannot be called a success.

The stopping protocol must at least specify the search interval, step size, cache validity period, measurement budget, frame budget, and final confirmation. The default protocol for L04 uses the interval [0, 8], coarse step size 2, and fine step size 1; after completing the search trajectory, it confirms the candidate with one independent observation. Each valid measurement consumes one unit of the measurement budget, while waiting for stabilization consumes only frame budget. When the budget is exhausted, return the current candidate and the reason for incompletion; do not silently label it as locked.

Repeated observations are used to estimate variation or to check whether a candidate still holds after returning to it. If three frames are averaged at each position, the number of distinct positions can still be 7, while the total number of measurements is 21; final confirmation must also be counted separately. Repetition measures the same conditions only when the scene, processing, ROI, and temporal correspondence are fixed and reliable. After the subject changes, combining an old cache with new images to form a curve will create a nonexistent peak.

This chapter uses the separation between the peak scores of measured samples as one kind of teaching confidence measure: the difference between the best score and the second-highest score, divided by the absolute value of the best score; when the denominator is close to zero, low texture is assessed separately. This is not a probability of success, nor can it prove that no higher peak exists in an unvisited region. On a plateau, the separation is zero; a high score with a small difference may also indicate a plateau, noise, or multiple valid positions within the depth of field. Thresholds must be reassessed for the statistical domain, noise, and task.

One explicit fallback is to continue visiting all unmeasured positions after the coarse-to-fine method finishes, completing coverage of the entire interval. If there is no scene change and no need for repetition, the total number of search observations returns to 9, rather than 7+9; this is the value of caching. If the scene or ROI has changed, the cache is invalid and the count must be restarted. For a static plateau, widening the scan will not automatically produce texture; report insufficient evidence or retain the last trusted position.

**Classroom exercise E02: Compare search trajectories.** Using a unimodal curve, list the read order, candidate updates, and number of observations for both methods. Then switch to the bimodal counterexample and identify the true highest position that the coarse-to-fine method did not visit. If using a full-interval fallback, which additional reads are needed?

## 4.3 Intuition and Calibration for Phase Detection

### 4.3.1 Two Observations and Relative Displacement

Phase-detection autofocus (PDAF) uses two observations from different parts of the lens aperture to compare the relative displacement of the same local texture. A conceptual diagram can be understood as two observation channels: when out of focus, the same edge appears at different positions in the two channels; under agreed-upon conditions, the sign of this displacement provides a cue for the direction of adjustment. The two channels are not two color channels in ordinary RGB, nor are they simply two consecutive preview images arbitrarily differenced.

```mermaid
flowchart LR
    T["Same subject texture"] --> L["One side of the aperture<br/>Teaching left channel L"]
    T --> R["The other side of the aperture<br/>Teaching right channel R"]
    L --> M["Texture matching in a fixed ROI"]
    R --> M
    M --> D["Signed displacement d<br/>and matching confidence"]
    D --> K["Local slope and offset correction"]
    K --> P["Bounded position candidate"]
```

*Figure 4-3 PDAF teaching schematic. The left/right naming, matching direction, and positive sign must be specified; the diagram does not specify the PD layout of any particular sensor.*

A Dual-Pixel structure can serve as an intuitive example: the two photodiode signals within the same imaging pixel each participate in phase detection and can also be combined for imaging. Canon's technical materials explain this two-channel signal concept [2]. This chapter does not adopt claims about the coverage, speed, or performance of its specific products, nor does it generalize one manufacturer's structure to all phone implementations.

### 4.3.2 Signed Error and Position Adjustment

First, fix a local model. d is in image pixels, p is the teaching position step, a is in pixels per position step, b is the displacement offset, and ε is the measurement error; p₀ denotes the zero-error position after offset correction:

<!-- equation-source
$$
d=a(p-p_0)+b+\varepsilon\tag{4-4}
$$
-->
![Equation (4-4)](../figures/equations/ch04-4-4.svg)

If a is nonzero and the current observation is within the calibration interval, the following can be proposed:

<!-- equation-source
$$
\Delta p=-\frac{d-b}{a},\qquad p_{\mathrm{next}}=p+\Delta p\tag{4-5}
$$
-->
![Equation (4-5)](../figures/equations/ch04-4-5.svg)

**Worked example 4-7: Direction and units.** At current p=8, with a=0.5 pixels per position step, b=0, and d=3 pixels, we obtain Δp=−6 position steps, giving candidate 2. The negative sign means moving toward a smaller teaching index; it does not automatically mean moving nearer or farther away. The physical direction also requires a position mapping. If the displacement error is ±0.5 pixels, and a and b are accurate, the adjustment error is ±1 position step, and the candidate interval is [1, 3]. If there are also slope or offset errors, this error range cannot be reused.

Pixels divided by pixels per step leaves steps. The measured interval [2.5, 3.5] pixels maps to adjustments [−7, −5], giving candidate interval [1, 3]. Transfer: recompute the interval for a negative slope rather than reusing this direction.

**Worked example 4-8: Ignoring the offset leads to a wrong move.** Keep p=8 and a=0.5, and change to known b=1 pixel and d=3 pixels. After correction, Δp=−4 and the candidate is 4; ignoring b would still lead to 2. This shows that the relationship between “zero displacement” and “best image position” depends on calibration. During execution, the continuous candidate must also be constrained to the working interval and rounded to this chapter's position grid; an out-of-range recommendation should be recorded as constrained, not treated as though the original prediction had been verified.

### 4.3.3 Scale, Offset, and Valid Range

The local English source EN04 discusses the mapping between displacement and position using DCC (defocus conversion coefficient), and distinguishes the slope and offset topics [1]. In this chapter, a in Equation (4-4) is explicitly defined as “change in displacement/change in position”; finding the position change from the displacement error uses its reciprocal with a negative sign. A field named `slope` in software may store the mapping in the opposite direction, so the formula and units must be checked; parameters must not be copied based on the abbreviation alone.

Teaching calibration can collect several p, d pairs under a fixed target, stable position, and fixed processing, then fit a local straight line and inspect the residuals and valid interval. Use independent images to check the target position defined after offset correction, while specifying which ROI and image criterion it belongs to. Linearity is only an approximation over part of the working interval; a high density of PD pixels does not constitute mathematical proof of linearity over the entire working interval.

The actual mapping may also be affected by optics, position, temperature, assembly, and observation quality. This chapter has not obtained the target device's calibration table, nor extracted real PD signals from ordinary RAW files, and therefore does not provide a or b values that can be written directly to a device. PDAF image displacement is not a general formula for object distance, and focal length or AF status returned by an ordinary application is also insufficient to infer it.

### 4.3.4 Confidence and Hybrid Strategy

Matching should specify the search range, texture direction, validity of the two channels, and the score gap between candidates. When both channels are nearly constant in a low-texture region, multiple displacements may match equally well; repetitive stripes may also produce multiple similar match positions. Even if a phase algorithm outputs a signed number, it should allow for low confidence and not treat every finite value as a reliable direction.

A hybrid strategy can first use high-confidence phase information to propose a bounded candidate, then wait until it is reached and check it using image statistics; at low confidence, widen the CDAF interval or fall back. The two observations may also share the same incorrect ROI, so “agreement” does not automatically eliminate subject-selection errors. For cases with a reversed direction or consecutive candidates outside the range, check the sign, offset, frame correspondence, and scene changes; do not continue increasing the step size.

**Classroom exercise E03: Phase adjustment direction.** Given a=−0.5 pixels per position step, b=1 pixels, and current d=3 pixels, find Δp. Explain why looking only at the positive sign of d can lead to a wrong move; if the reliable interval for a does not include the current position, what should be done next?

### 4.3.3 Fit, validate and bound a hybrid decision

Calibration requires paired, settled observations of one fixed target, with matching convention and ROI unchanged. As an illustrative fit, observe displacements [−1, 0, 1] pixels at positions [2, 4, 6]. Centering gives a = Σ(p−mean(p))(d−mean(d))/Σ(p−mean(p))² = 4/8 = 0.5 pixels per step. Setting p₀ = 4 gives b = mean(d) = 0 pixels. Equivalently, d = ap + c has c = −2, so b = c + ap₀. The pairs identify c; p₀ and b cannot both be independently fitted without an anchor.

Hold out position 5: predicted 0.5 versus an illustrative observation 0.6 gives residual 0.1 pixels, or 0.2 steps. One target does not validate other distances, illumination or sensor regions. A near-zero slope makes inversion unstable; reversing matching convention requires reversing or refitting the slope.

Use the fit only within [2, 6], with valid matching and frame association. At p = 6, d = 1, propose 4. Settle and compare CDAF scores [16, 25, 18] at 3, 4, 5; then independently confirm 4. At p = 8 outside the interval, or with ambiguous matching, use a bounded CDAF scan. On failed confirmation or subject change, clear the affected cache and restart within remaining budgets. Clamping extrapolation bounds resources but does not establish focus.

## 4.4 Actuators, Feedback Delay, and State

### 4.4.1 Command and Actual Position

The commanded position is the setting the controller wants to reach; the actual position is the actuator's current position, and motion occurs between the two. The platform must specify the movement direction, travel limits, and stabilization time; some systems can provide position feedback, while others return only an abstract focus setting. A focus-distance field returned by an API must not be called a reading from an internal motor position sensor.

In addition, an image is an observation formed over an exposure. The fact that the lens has reached its position when a frame begins does not mean it remains stable throughout the exposure; if it is still moving during the exposure, the score may mix different states. The basic simulator marks frames during motion uniformly as unusable for valid statistics for that candidate; inspection on a real device also requires exposure time and result metadata.

### 4.4.2 Position Stabilization and Valid Observations

The chapter's “two-frame delay” convention is as follows: issue a command before frame t; frames t and t+1 are waiting frames, and the first frame that can be used as an observation for the new candidate is t+2. Each observation then consumes one additional frame. The waiting count does not include this measurement frame. Repeated measurements at the same stabilized position do not require another move, but still increase the measurement count.

| Frame number | Event before frame | Commanded position | Actual/simulated position | Use of this frame | Score attribution |
|---|---|---|---|---|---|
| 0 | Issue command to 2 | 2 | 0 | Wait 1 | Not attributed to 2 |
| 1 | Continue waiting | 2 | 0 | Wait 2 | Not attributed to 2 |
| 2 | Position stabilized | 2 | 2 | Valid measurement | p=2 |
| 3 | Issue command to 4 | 4 | 2 | Wait 1 | Not attributed to 4 |
| 4 | Continue waiting | 4 | 2 | Wait 2 | Not attributed to 4 |
| 5 | Position stabilized | 4 | 4 | Valid measurement | p=4 |

*Figure 4-4 Teaching two-frame-delay timeline. Real devices may not remain at the old position for two frames; this is only used here to fix the simulation rules.*

**Worked example 4-9: A high score belongs to the previous position.** For a unimodal curve, after issuing a command from 4 to 6, if a waiting frame still at 4 yields F=25 but is labeled as p=6, the controller will believe that 6 is better than its actual F=10. When the search order changes, this mismatching can also alter the shape of the erroneous curve. The check is not merely to increase the score threshold, but to pair commands, actual positions, exposure frames, and validity markers.

Command 6 is a request; the waiting exposure still belongs to actual position 4. Reject its value 25 for command 6; the settled capture contributes 10. Keeping the stale value with lower confidence still creates a false curve point. Transfer: how should a late result from an older ROI version be handled?

The basic implementation keeps only one unfinished move at a time. This is easy to check, but is not equivalent to a device pipeline. If extended to multiple in-flight requests, each command must have an identifier and expected application time, and stale results must be handled; “the most recently issued command” cannot replace frame association.

### 4.4.3 Search, Lock, Restart, and Failure

```mermaid
flowchart TD
    I["Idle"] --> S["Search: select an unmeasured position"]
    S --> W["Issue command and wait for stabilization"]
    W --> M["Valid observation and frame pairing"]
    M --> U["Update cache and candidate"]
    U -->|"Search still needed and budget sufficient"| S
    U -->|"Search complete"| C["Return candidate and independently confirm"]
    C -->|"Evidence meets protocol"| L["Teaching lock"]
    C -->|"Insufficient evidence"| F["Hold or report failure"]
    S -->|"Budget exhausted"| F
    L -->|"Subject changes or persistent invalidity"| R["Restart and clear expired cache"]
    R --> S
```

*Figure 4-5 Minimal teaching state machine. Teaching lock is an output of the declared protocol, not a Camera2 state enumeration.*

A lock should specify what has been locked: the subject ROI, candidate position, valid observation times, intervals covered, and criteria. Under the unimodal assumption, a lock produced by the coarse-to-fine method is a conditional conclusion; a lock from a full scan is also only a statistical conclusion over discrete intervals. L04 records `CONDITIONAL_LOCK` and `LOCKED_SCORE` separately; do not map them to a device success state.

Failure does not mean producing no output. You can report the current candidate, why the evidence is insufficient, an older position that remains valid, the next check, and rescan limits. When the subject enters a new depth, restart or update the task; if it is only briefly occluded, immediately rescanning the full range may cause frequent refocusing. The recovery strategy needs to weigh the costs of waiting against those of retaining an incorrect position.

### 4.4.4 Matching Frames and Settings in the Log

Record at least the scene version, ROI, request ID, commanded position, actual or synthesized position, command frame, measurement frame, wait count, score, validity marker, cache, and candidate updates. The request issuance time, sensor time, and callback arrival time are different events and may not use the same clock; specify the time source before taking differences.

**Worked example 4-10: Fewer measurements do not always mean less total time.** If each position change requires waiting 2 frames and the initial state has not yet stabilized, a full-scan search with 9 steps requires 18 wait frames and 9 measurement frames; the coarse-to-fine method with 7 steps requires 14 wait frames and 7 measurement frames. Both methods must finally return to the candidate and confirm it, for totals of 10 and 8 measurements, and 20 and 16 wait frames, respectively—that is, 30 and 24 simulated frames. These counts follow the L04 rule; they do not include real communication, image readout, or computation time, and cannot be treated as mobile-phone AF performance in milliseconds.

Count moves from the trace. The double-depth face coarse sequence is 0, 2, 4, 6, 8, 1, 3 and ends at candidate 3. Confirmation stays there: seven moves require 14 waits and eight captures require eight frames, totaling 22. Transfer: can a 20-frame budget complete single-peak search and confirmation?

**Classroom exercise E04: Valid frames after latency.** In Figure 4-4, what error results from attributing the scores of frames 0 and 3 to the new command? If the image-reading code stores only callback arrival order, with no frame numbers or timestamps, can the position curve still be reliably reconstructed? Add the missing fields.

## 4.5 ROI, Tracking, Failure, and Recovery

### 4.5.1 Selecting an ROI for the Subject

The ROI first expresses the task, then constrains the statistics. For a window-side portrait where the face is the target, mark the face region in advance and specify whether the background is included in the score. Whole-image statistics mix evidence from different textures and depths; average energy does not automatically assign greater semantic weight to the person.

**Worked example 4-11: A high-texture background wins in the full image.** Suppose the face and the view outside the window contribute the same number of adjacent pairs, and differences are calculated only within their respective regions. At p=3, the scores for the two regions are 0.04 and 0.01, with an average of 0.025; at p=6, they are 0.005 and 0.09, with an average of 0.0475. The full image favors 6, while the face-focused task favors 3. The two answers come from different objective functions; you cannot decide which ROI is “correct” by comparing their scores. If the actual stitched regions cross boundaries and produce differences, the boundary term must also be included.

The objective is a pair-weighted sum. Equal pair counts yield the two means; a larger background ROI increases its contribution further. Clear the cache when changing ROI to avoid comparing different objectives. Transfer: retain the subject label while demonstrating a wrong whole-image maximum.

A fixed region is suitable for basic experiments and does not require students to implement face detection first. For extensions with detection or tracking, save each frame's region coordinates, subject ID, and validity, and map the coordinates to the scoring image. The rectangle in the displayed preview, the sensor active region, and the cropped array should not directly share coordinates.

### 4.5.2 Multiple Depths and Subject Changes

Two depths may produce separate peaks, rather than merely broadening one peak. The maximum in the full-image curve may belong to the background; even a face ROI may include eyeglass frames, an object behind the face, or an occlusion. First inspect the local image and region identity, then judge the physical meaning of the peak.

Tracking maintains subject association; it does not directly prove optical focus. As the region moves with the person, its texture, area, and visible parts may all change; if earlier scores are retained in the cache, the comparison conditions are no longer the same. The cache can be managed by “subject ID + region version + processing version, ” with the old curve cleared when the task changes. For an advanced experiment, start with a known moving rectangle to separate tracking error from search error, rather than introducing all the uncertainties of a real detector at once.

### 4.5.3 Weak Texture, Motion, and Confidence

With weak texture, a flat image may look almost identical at every position. Even if the score rises after increasing exposure or gain, the increase may come mainly from noise; a genuine improvement requires new distinguishable texture evidence. Enlarging the ROI may introduce edges, but it may also introduce unrelated depths; record the tradeoff.

Back-and-forth searching may be caused by noise reversing the direction, a phase-sign or bias error, timing mismatch, a moving subject, or a candidate already on a plateau. You cannot conclude that the actuator is faulty merely because “the lens moves back and forth.” Comparing back-and-forth movement on a stable target, the validity of candidate frames, phase residuals, and processing settings is more informative than repeatedly changing the same empirical threshold.

Motion changes both sharpness and the object being observed. If a person moves from near to far during the search, the curve across positions contains tasks from multiple times and is no longer a static function. In this case, taking more repeated frames may also increase observation latency. Set separate scene-change criteria, stale-sample policies, and a frame budget, and report the task conditions after latency.

### 4.5.4 Hold, Rescan, and Failure Reports

| Symptom | Possible causes | Checks to distinguish them | Fallback and cost |
|---|---|---|---|
| Scores are similar at every position | Weak texture; plateau within depth of field; changes below noise level | Inspect the fixed-ROI profile, repeated variation, and range | Keep a trusted old position; cannot confirm a new subject |
| Background is sharp, face is blurred | Incorrect ROI task; competition between foreground and background | Plot separate curves for the face and view outside the window | Change the task ROI and rescan; cache becomes invalid |
| Candidate jumps back and forth | Observation noise; phase-sign error; frame mismatch | Retest a fixed scene and verify positions and frames | Limit rescan frequency or expand verification; increases waiting |
| Still recommends moving past the boundary | Insufficient working range; calibration or sign error | Check range, residuals, and constrained commands | Stop within bounds and report; may remain out of focus |
| Score drops briefly after locking | Occlusion; motion; exposure or processing change | Check subject association, exposure, and region-version logs | Hold briefly before judging again; response is slower |

*Table 4-2 Failure and fallback table. Each symptom retains multiple possible causes; checks should be able to change the assessment.*

**Classroom exercise E05: Choose a fallback for failure.** Choose one fallback each for the plateau and double-peak counterexamples. State the applicable conditions, additional observations, costs, and next check. On a plateau, “choose the smallest index” is only a tie-breaking rule. Why can it not force the outcome to be labeled a successful lock?

## 4.6 Timing Links with AE/AWB and Observing Camera2 Behavior

### 4.6.1 Focus Statistics and Exposure/Color Processing

First, use a derivable disturbance to illustrate the coupling. Under conditions with no clipping or noise, if brightness is scaled uniformly by g, the differences are also scaled by g, so:

<!-- equation-source
$$
F(gx)=g^2F(x)\tag{4-6}
$$
-->
![Equation (4-6)](../figures/equations/ch04-4-6.svg)

**Worked example 4-12: An exposure change masquerades as focus improvement.** With the lens stationary, if linear brightness changes from x to 2x, the score becomes 4 times its original value. In real captures, noise, saturation, and processing also alter this relationship. If search direction is judged only by “score increase, ” an exposure action may be mistaken for AF improvement.

AWB changes channel gains and may also change edge amplitude if scoring luminance is derived from a combination of RGB channels. Denoising, sharpening, and tone processing each affect differences and scale in different ways. The basic workflow fixes the input, exposure, gain, ROI, and processing; coordination between the controls in joint 3A is left to CH05 and CH06. Locking AE or AWB must not be interpreted as automatically turning off all image processing.

### 4.6.2 Isolating One Control Factor

For a device comparison, first select one type of change: change only the AF trigger, only the manual focus setting, or only the exposure. Keep the other controllable parameters fixed, and check from the results whether they actually remained fixed; if a field cannot be controlled, record it as a remaining confounding factor. JPEG or the Y plane can serve as an observation domain for the same device and workflow, but they are not known linear inputs to L04.

On a device, AF behavior may depend on the implementation when AE is disabled; before observing automatic AF, verify this combination, and do not treat “manual exposure” as a universal isolation method. A manual position scan requires AF to be disabled, and you must check that the camera actually supports variable focus and the required manual capabilities [3].

Camera2 separates requests from results. A request describes the desired settings, a result describes the state reported for a frame, and the output image has its own buffer and timestamp [3]. Application-side logs can show interface behavior, but cannot directly identify whether the internal system uses CDAF, PDAF, or hybrid AF.

### 4.6.3 Request, Result, and Image Logs

Check capabilities first by examining `CONTROL_AF_AVAILABLE_MODES`, `CONTROL_MAX_REGIONS_AF`, `LENS_INFO_MINIMUM_FOCUS_DISTANCE`, `LENS_INFO_FOCUS_DISTANCE_CALIBRATION`, and the request/result keys actually available [4]. If the number of regions is zero, do not assume that an AF region can be specified. `LENS_FOCAL_LENGTH` is lens focal length, while `LENS_FOCUS_DISTANCE` is a focus-distance setting; they are not the same physical quantity. The latter is also not an internal motor code.

The units of focus distance depend on calibration quality: `APPROXIMATE` and `CALIBRATED` are expressed in diopters, that is, 1/m; `UNCALIBRATED` cannot be directly converted into a reliable object distance. 0 corresponds to the farthest focus and, under diopter calibration, represents infinity; the upper bound of the range is given by the closest focusing capability. A fixed-focus lens cannot be assumed to support position scanning. A change in the request may take several frames to appear [3][4]. Do not confuse “request 2” with the teaching index p=2, and do not infer from a similarly named log column that the target device has been physically calibrated.

A single `AUTO` observation can set `CONTROL_AF_TRIGGER_START` for a request in an existing camera session; subsequent repeated requests return to `IDLE`. To cancel, issue `CANCEL` once. Repeatedly including `START` in every frame causes repeated triggering [5]. Triggering and lock semantics differ between continuous-capture and continuous-video modes. Freeze the mode before observing; do not apply the same trigger-time interpretation to both.

In the result, `CONTROL_AF_STATE` is the algorithm state. `ACTIVE_SCAN` and `PASSIVE_SCAN` indicate the corresponding scans; `FOCUSED_LOCKED` and `NOT_FOCUSED_LOCKED` distinguish successful from unsuccessful judgments at lock, and the latter must not be recorded as focused merely because it contains `LOCKED`. `PASSIVE_FOCUSED` is the current judgment in continuous mode and may leave the state again [5]. Record these states separately from the teaching states in Figure 4-5.

It is recommended to put the request ID, AF mode and trigger, result frame number, `SENSOR_TIMESTAMP`, AF/AE/AWB states, exposure time, sensitivity, focus distance, `LENS_STATE`, white balance gains, and image timestamp in the same observation table. A position-stable field supports only a check of execution state; it does not prove that the face image is sharp. Mark missing results as missing; do not replace them with zero.

### 4.6.4 Qualcomm Practice Entry Point

The repository’s [CamLab](../tools/camlab/README.md) already has `mode=log`, AF trigger timing parameters, and Y-plane saving. The current source records the result frame number, sensor timestamp, 3A state, focus distance, and related parameters; the basic log does not fully record each request identifier and trigger attribution. Therefore, it can serve as an observation entry point, but if strict causal pairing of requests is required, the logging contract must first be supplemented; the existing CSV cannot be treated as evidence of a complete control chain.

The following are optional command examples for an existing application on a connected device whose capabilities have been verified; this chapter did not perform device capture:

```bash
cd book/tools/camlab
./capture.sh ch04-af-observation mode=log seconds=10 save_every=5 af_trigger_ms=2000
```

Fix the static texture, weak texture, and foreground/background targets separately; observe the state and image before and after triggering, and save the device and application versions. Do not count Y-plane screenshots as real dual-channel PDAF data, and do not infer a motor strategy or speed ranking from a single successful state. Qualcomm internal statistics, PD layout, calibration tables, and algorithm extensions are covered in CH15—CH17; the basic L04 does not depend on access to these.

**Worked example 4-13: Device example—relate Camera2 state to a teaching CDAF search.** On the reference device R1 (a publicly sold retail phone on the Snapdragon 8 Gen 3 platform), the application can use Camera2 to read `CONTROL_AF_MODE`, `CONTROL_AF_STATE`, and `LENS_FOCUS_DISTANCE` [Public documentation]: capture results associate these values with a frame. When focus-distance calibration is available, `LENS_FOCUS_DISTANCE` is expressed in diopters (reciprocal meters), not meters; uncalibrated values must not be interpreted as metric distance. The search performed internally by the HAL is implementation-specific, so observing these fields does not reveal the autofocus algorithm. Using the CDAF curve in this chapter, do a hand calculation [Teaching example values]: fine search measures scores 16, 25, and 18 at position indices 3, 4, and 5. The vertex offset of the three-point parabola is (16−18)/(2×(16−2×25+18)) = −2/−32 = 0.0625; the vertex is at p = 4.06, and the rounded candidate remains 4. Measurement boundary: the scores and vertex are constructed for teaching; the actual motor travel, wait frames, and state timing on R1 need to be measured on T1/T2 devices according to L04 and CH15—CH17. Classroom question: if `CONTROL_AF_STATE` still reports a scanning state on frame 3, which position should the score read on frame 4 be attributed to (compare Worked example 4-9)?

## Comprehension Check and Homework

Comprehension check: What observations do CDAF and PDAF each provide? Which position and which subject does the current score correspond to? What assumptions does locking depend on? Which records can distinguish motion, defocus, noise, and timing errors?

Undergraduates must complete H01—H06; graduate students complete the basic comprehension check and additionally do H07—H08. Open-ended questions allow different approaches but require a contract, verifiable steps, and clear evidence boundaries.

**H01 Concept: two types of observation.** Compare the inputs, candidate decisions, and confidence of CDAF and PDAF; give one condition for each that requires further checking. “Slow” and “fast” alone are not acceptable answers.

**H02 Calculation: two search trajectories.** Use the unimodal curve in Figure 4-2. Full scan proceeds in order 0—8; the coarse-to-fine method first reads even-numbered positions, then reads the unmeasured positions adjacent to the best coarse candidate. List the order, number of observations, number of distinct positions, and candidate; state that the final return confirmation is not included, and explain which assumptions the conclusion depends on.

**H03 Calculation: phase and error.** In d=a(p−p₀), a=0.5 pixels per position step and d=3 pixels; find Δp. If displacement measurement error is ±0.5 pixels, find the error in the estimated adjustment. State the local mapping, sign, and units, and explain why this cannot be treated as general object-distance error.

**H04 Concept: state, score, and subject.** Explain why a locked state, a higher gradient score, and the subject being truly in focus cannot be treated as equivalent. Distinguish defocus, motion blur, and processing overshoot, and give the checks required for each.

**H05 Diagnosis: three symptoms.** For weak texture, foreground/background competition, and back-and-forth search, list two candidate causes and one image/timing check that can distinguish the causes. For each, state what result would change your judgment.

**H06 Design: window-side subject protocol.** Specify the ROI, position units, interval, budget, stabilization wait, cache invalidation, stopping, and fallback; state the fixed conditions and success criteria. Record “best score” and “valid subject” separately, and give at least one failure input.

**H07 Research: change delay only.** Compare delays 0 and 2 using the same synthetic stack, while fixing noise, measurement budget, and frame budget. Separately count observations, wait frames, total frames, and valid candidates; then construct an incorrect implementation that attributes wait frames to a new command, distinguishing failures after correct pairing from false locks caused by skipped checks.

**H08 Research: curve shape and uncertainty.** Compare full scan, coarse-to-fine, and one fallback on unimodal, plateau, and bimodal curves. Declare in advance the valid position set, low-evidence state, repetition rules, and evaluation units. Deterministic inputs cannot yield probabilistic conclusions; if random perturbations are added, fix the seed set, number of repetitions, and shared perturbations, and report success and failure by scenario rather than only aggregating mean position error.

## Lab L04: Search and failure diagnosis on an offline focus-position stack

**Companion code:** Companion module in [`english/companion/`](../companion/README.md) for Chapter 04: [`control.py`](../companion/chapter_04/control.py) (closed-loop update rules and delayed feedback simulation). Run: `PYTHONPATH=english python3 -m companion.chapter_04.control --output /tmp/ch04-control`.

### L04.1 Inputs and contract

Data ID is `CH04-L04-V1`. Part A consists of the three discrete curves in Figure 4-2; Part B consists of 24×48 linear grayscale images generated by the reference program, one per position, with p=0—8. The experiment retains the agenda’s name “focal-length stack, ” but the actual change is the focus setting; the lens focal length is not changed.

Part B has one 24×24 teaching texture patch on each side, not representing real faces or buildings. Each patch is generated by first creating a checkerboard texture and then blurring it with an independent separable Gaussian kernel; boundaries are extended using the nearest sample. The blur standard deviation is 0.45|p−p₀| image pixels; when p=p₀, the original image is retained directly. Blur is a generation rule and does not simulate all real-lens aberrations or motion.

| Scene | Left patch p₀ / amplitude | Right patch p₀ / amplitude | Default task | Valid position set |
|---|---|---|---|---|
| single | 4 / 0.10 | 4 / 0.10 | Left patch subject | {4} |
| weak | 4 / 0 | 4 / 0 | No discernible texture | {0, 1, …, 8}, also mark insufficient evidence |
| double | 3 / 0.08 | 6 / 0.20 | Left patch subject | {3} |

*Table 4-3. Generated labels and task sets. The weak-texture images are identical at all positions; a set distance of zero still cannot count as an identified focus.*

The fixed ROI is `face=(y:[4,20), x:[4,20))`, `window=(y:[4,20), x:[28,44))`, `whole=(y:[4,20), x:[4,44))`. `whole` includes both patches and their seam; calculate it according to Equation (4-2), and do not substitute a simple average of the two patch scores. Even if `whole` is used instead, the label for the dual-depth task remains the left subject {3}; this isolated change is used to diagnose target errors.

The baseline has no noise or displacement and uses a fixed scene. The reference implementation uses a teaching separability threshold of 0.05, a near-zero score threshold of 10⁻⁶, a confirmation relative-change threshold of 0.05, a measurement budget of 12, and a frame budget of 40; the thresholds apply only to the scale of this dataset. `--delay 2` introduces a two-frame wait by itself; `--fallback` makes the coarse-to-fine method continue scanning unmeasured positions. Other noise, motion, and phase extensions require separate contracts; the baseline results do not claim to measure them.

### L04.2 Procedure and reference implementation

1. **Prediction and contract (15 minutes).** First complete the search trajectory for H02, and declare the region, generated labels, confidence, and fallback. Predict failures on a plateau and with a missed peak.
2. **Baseline and trajectories (35 minutes).** Run full scan and coarse-to-fine on the same curves and image stack, and save the cache and candidates. Do not inspect the results before changing the valid set.
3. **Measurement and waiting (25 minutes).** Compare delays 0 and 2, separating search, confirmation, distinct positions, waits, and total frames. Check the synthetic actual position for every valid observation.
4. **Failure and fallback (25 minutes).** Continue scanning unmeasured positions for the bimodal curve; change only the ROI for the dual-depth images; check why the weak-texture case cannot be forced to lock.
5. **Report (20 minutes).** Prepare 1–2 pages of Markdown, per-scene tables, trajectories, and failure evidence. Mark unrun configurations as pending measurement.

Implement the functions in [the AF student interface](../student/autofocus.py): an ROI statistic, deterministic search order, fitted phase calibration, bounded phase proposal and observation validation. Keep the [input generator](../tools/labs/af_inputs.py) separate from the controller. The complete [instructor reference](../instructor/legacy/ch04_l04.py) remains in the instructor distribution.

Core students implement the statistic, full/coarse search and valid-frame rule; advanced students also fit calibration and implement recovery. Produce a trace with command, actual position, frame, validity and cache version. Count confirmation separately. Compare against the nine-position scan. For transfer, change the ROI version or exhaust the frame budget: stale observations must not update the cache, and incomplete search must not become a lock. A short demonstration scores a constant 3×3 image (zero) and [0, 0, 1] repeated across three rows (0.25: three unit horizontal differences divided by twelve total pairs).

```bash
python book/instructor/legacy/ch04_l04.py --out /tmp/l04-baseline
python book/instructor/legacy/ch04_l04.py --delay 2 --out /tmp/l04-delay2
python book/instructor/legacy/ch04_l04.py --fallback --out /tmp/l04-fallback
python book/instructor/legacy/ch04_l04.py --roi whole --out /tmp/l04-whole
```



### L04.3 Evaluation and interpretation of results

The best-score reference is the maximum from a full-interval scan of the same input and the same ROI; subject validity is evaluated separately using the labels in Table 4-3 or the predeclared set in Figure 4-2. For candidate p and valid set S, the position distance used in this chapter is:

<!-- equation-source
$$
e(p,S)=\min_{q\in S}\lvert p-q\rvert\tag{4-7}
$$
-->
![Equation (4-7)](../figures/equations/ch04-4-7.svg)

If there is no candidate, record a null value, not zero error. The report must also include the state and sufficiency of evidence; a position distance of zero on a plateau does not mean AF succeeded. In the dual-depth case, the maximum-score position and the valid subject position may differ; do not redefine the labels to conceal an incorrect ROI.

`summary.csv` Record search measurements, confirmation measurements, total measurements, distinct positions, wait frames, total frames, candidate, score reference, subject-set distance, and state separately. `traces.csv` saves commands, waits, measurements, and cache reads. Save the image stack as CSV with floating-point data; PGM is a viewing copy with a fixed mapping. Always calculate scores from floating-point input to avoid changing comparisons through quantization.

For the unimodal curve in Figure 4-2, the search should read 9 and 7 positions, respectively; add one final confirmation to each. In the bimodal counterexample, the coarse-to-fine candidate is 4, while full scan and continued-scan fallback yield 1; the plateau should return insufficient evidence. Verify the complete numerical values for Part B by running the actual program; the instructor materials list the results separately. These are synthetic algorithm outputs and cannot be interpreted as phone position accuracy or AF speed.

By default, the program assumes the initial actual position is unknown, and the first capture also waits the specified number of frames; every position change is followed by a wait. If the initial position is changed to a stable state, or if movement distance is incorporated into the wait model, revise the contract before comparing. The image-input hash is recorded in `config.json`; when only delay, ROI, or search strategy changes on the same image stack, the hash should remain the same.

### L04.4 Submission, levels, and grading

Submit the report, code version, reproduction command, data ID and input hash, fixed configuration, per-scene evaluation, and at least one failure case. The report’s stop/fallback table must explain what happens after failure, how many observations are added, and whether the old cache can still be used.

```markdown
# L04 AF Search and Failure Diagnosis Report

## Problem and predictions
Subject, observation domain, curve assumptions, valid set, and predicted failures.

## Inputs and control contract
Data ID, hash, ROI, position units, budget, delay, and fixed processing.

## Trajectories and counts
Full scan, coarse-to-fine, confirmation, cache, waiting, and valid frame pairing.

## Per-scene evidence
Best-score reference, subject-set distance, state, image, or profile.

## Fallback and limitations
One isolated fallback, its cost, what cannot be determined, and the next check.
```

Suggested grading: problem and predictions 15%, baseline and decisions 25%, records and reproducibility 20%, evaluation evidence 25%, failures and limitations 15%. The undergraduate advanced group compares `face` and `whole` while retaining the same subject label; graduate students replace some basic operations with delay, repetition, or synthetic phase confidence, while still submitting the shared contract. Device logs are not required to meet the basic objectives.

## Project Starting Point: AF Decision and Timing Card

A one-page card specifies the observation domain, ROI, position units, candidate rules, settling wait, frame association, cache validity period, stopping, confidence, fallback, and failure evidence. P01 Integrate at least one offline capture decision, P03 use a request/result logging contract, P04 and investigate latency and insufficient evidence under a fixed frame budget. CH05, CH06 continue the exposure and white balance loops, CH07 continues unified evaluation, and CH15—CH17 continue access to real systems.

## Key Terms

| Chinese / Abbreviation | English | Meaning in This Chapter |
|---|---|---|
| Autofocus / AF | Autofocus | A position-control loop under specified subject and observation conditions |
| Contrast detection / CDAF | Contrast-detection autofocus | Comparing image statistics at different positions and searching |
| Phase detection / PDAF | Phase-detection autofocus | Local displacement from two light paths, directional cues, and calibration |
| Region of interest / ROI | Region of interest | Expressing the task and freezing the statistical range |
| Sharpness proxy | Focus measure | The internal adjacent-gradient energy used in this chapter |
| Coarse-to-fine search | Coarse-to-fine search | Refinement near coarse candidates, dependent on curve conditions |
| Confidence | Confidence | The sufficiency of specified evidence; not automatically a probability |
| Settling wait | Settling wait | The wait between a new command and a valid observation |
| Frame pairing | Frame association | Associating images, results, and corresponding settings |
| Conditional lock | Conditional lock | Accepting a candidate under stated assumptions |
| Fallback | Fallback | A backup rule for insufficient evidence or failed assumptions |
| Defocus conversion coefficient / DCC | Defocus conversion coefficient | A calibration topic relating displacement and position; the mapping direction must be specified |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*. Local English manuscript, Chapter 4, *Autofocus*, and Chapter 5, *Autofocus System Implementation*. Used for comparison of methods, ROI, calibration, and system structure; this chapter did not run implementations external to the manuscript.

[2] Canon U.S.A. *Intro to Dual Pixel Autofocus (DPAF)*. Intuition for two-path photoelectric signals and phase detection; this chapter does not use its product performance figures. Address: `https://www.usa.canon.com/learning/training-articles/training-articles-list/intro-to-dual-pixel-autofocus-dpaf`.

[3] Android Developers. *android.hardware.camera2*; *CaptureRequest*, with emphasis on request/result distinctions, `LENS_FOCAL_LENGTH`, `LENS_FOCUS_DISTANCE`, and `CONTROL_AF_REGIONS`. Address: `https://developer.android.com/reference/android/hardware/camera2/package-summary`; `https://developer.android.com/reference/android/hardware/camera2/CaptureRequest`.

[4] Android Developers. *CameraCharacteristics*, with emphasis on AF modes, the number of regions, focus-distance range, and calibration quality. Address: `https://developer.android.com/reference/android/hardware/camera2/CameraCharacteristics`.

[5] Android Open Source Project. *3A modes and state transition*. Trigger, continuous modes, and the AF state machine; states should be interpreted according to mode. Address: `https://source.android.com/docs/core/camera/camera3_3Amodes`.

The formulas, thresholds, discrete curves, and synthetic inputs in this book are teaching designs under explicitly stated conditions. The scope of external materials consulted, differences in the English base text, and verification in this round are described in [Source and Editorial Notes](../editorial/ch04-source-card.md); answers and execution checks are provided in [Instructor Preparation Notes](../teacher/ch04-notes.md).
