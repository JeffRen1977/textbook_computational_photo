# Chapter 18: Emerging Topics, Research Methods, and Integrated Design

“Make phone photography clearer, faster, and smarter” expresses an aspiration, but does not identify a scene, an input, a baseline, or a result that would refute the hypothesis. Research and integrated design turn aspirations into reproducible tasks. This chapter uses assistance from large models, automotive vision, and AR to explain different imaging constraints, then organizes primary-source reading, baselines, single-factor changes, failures, and project defenses. Emerging topics are not a product catalog: the central questions remain what the input provides, what the output claims, and what the evidence supports.

**Learning objectives**

1. Distinguish language suggestions, tool execution, generated content, imaging quality, and downstream task performance.
2. Specify data, a baseline, a variable, success/failure criteria, and reproduction differences.
3. Rerun baselines and failure cases, audit evidence, contributions, and limitations, and propose the next hypothesis.

The six theory sections take 15/10/15/20/15/15 minutes, totaling 90 minutes; L18 takes about 2 hours. This corresponds to the project review and defense in week 16, with projects progressing over several preceding weeks. An online model service, a real vehicle, and AR equipment are not required. T0 meets the methodological and evidence objectives; conclusions about real tasks require separate validation.

Prerequisites: CH01/CH07 experiment design, CH13–CH14 learning and CH15–CH17 resources. Allow 60–90 minutes reading and two hours core L18 audit plus two hours project-package reproduction. Projects retain their separate 12–36 hour estimates, unobserved until student trials. Core scope is bounded evidence/defense; language editing, automotive and AR are research extensions with no deployment claim.

## 18.1 Tasks and Verifiability in Photography Assisted by Large Models

### 18.1.1 The task matters more than the model name

A language model can help describe scenes, suggest exposure or editing changes, and organize tool calls. It can also work with a generative model in an image-editing workflow. Fluent language does not establish that an observation is correct, and a plausible suggestion does not establish that photography improves. Distinguish the input, permitted actions, target, and available evidence before selecting tools.

**Worked example 18-1: Verifying a suggestion.** “Increase exposure by one stop” must become an action with a checkable range. Record the actual result and a comparison in the same scene. If automatic control did not accept the request, the final brightness change cannot be attributed to the suggestion. CH05/CH16 provide the chain from requests and actual values to saturation and motion evaluation.

**Reasoning and transfer.** One stop means doubling the exposure factor, subject to motion/clipping and supported controls. If the actual returned setting stays unchanged, the intended intervention did not occur. Transfer: distinguish tool acceptance, actual setting and observed image change in three artifacts.

### 18.1.2 Suggestions, tools, and results

Separate executable tool parameters from free text, and verify execution results after they return. A fixed policy is a reasonable baseline; the candidate suggestion changes only one control factor within the allowed range. Retain call failures, clipped parameters, settings that did not take effect, and incorrect judgments of the output. Successful examples do not represent the entire task.

**Worked example 18-2: Correct text does not mean a correct image.** A model reports “the details outside the window are preserved, ” but the corresponding region is saturated. Pixels or annotations and a reference are needed to judge this; the same model's self-evaluation cannot be the only evidence. Text, actions, actual settings, and image evaluation each have their own artifacts, preventing a self-referential loop.

### 18.1.3 Generated images and support from the input

Generative editing can change style, add content, or modify objects; its goal may differ from faithful reconstruction. Save the original input, instruction, model version, randomness, and editing scope, and distinguish added content from original observations. Sharper text does not automatically become a fact about the original text. Apply CH13's requirements for evidence supporting detail.

**Worked example 18-3: A generated character.** The original low-resolution input supports only a blurred box; the output adds a horizontal line that makes it resemble a box-shaped glyph with an internal horizontal stroke. For creative editing, this can be displayed as generated content. For recognition of the original text, it cannot directly serve as evidence. A task evaluating character correctness requires independent annotations and fixed scoring, rather than inferring ground truth from the generated image.

### 18.1.4 Optional services and offline teaching

This chapter uses fixed offline examples and does not require purchasing an account or calling an API. Research using an online service should record the model/version, request, response, and limits on reproducibility. Service updates or randomness may cause differences; saving actual artifacts matters more than listing a model name. Check the terms governing models and data before choosing an experimental route.

InstructPix2Pix is primary reading on instruction-based editing, illustrating how “input image plus text instruction” differs from faithful imaging. This chapter checks only the original task summary; it does not run the model or inherit its reported results. LLM-assisted photography can be a research starting point, but system conclusions still depend on the task and evidence.

![Figure 18-1: Large-model tasks and verification](../figures-en/ch18/model-tasks.svg)

*Figure 18-1: Large-model tasks and verification.*

## 18.2 Low-Light, HDR, and Temporal Requirements in Automotive Vision

### 18.2.1 From imaging to downstream tasks

Automotive images may contain tunnel exits, moving objects in darkness, reflections, and rapid motion. Exposure, HDR, multiple frames, noise, and synchronization affect input quality; downstream detection, tracking, and geometry have their own annotations and evaluations. More natural-looking imaging cannot replace task accuracy, and improved task performance does not directly establish overall safety.

**Worked example 18-4: Different evaluation levels.** A candidate improves PSNR by 1 dB, but recall for a particular target drops from 0.9 to 0.8. If the task emphasizes that target, an image-quality score cannot offset the task failure. Fix the inputs and annotations, then report image quality and downstream results separately. Without annotations, do not invent detection ground truth.

**Reasoning and transfer.** Recall falls by 0.1 absolute, or about 11.1% relative to 0.9, despite higher PSNR. Neither number alone establishes a road-system outcome. Transfer: freeze task thresholds/annotations and keep failure at its evaluation level.

### 18.2.2 Motion and dynamic range

The exposure span and ghosting in CH08 may matter more in motion-related tasks. CH09's multiframe averaging assumes a shared scene, which fast-moving subjects and occlusion can violate. Specify the time window, target instant, saturation, and failure regions. Selecting good static frames cannot substitute for a complete sequence.

**Worked example 18-5: The target over an exposure span.** At 30 fps, two observations are separated by approximately 33.33 ms, during which a moving object's position may change. If fusion aligns only the background, ghosting of the subject may affect localization. Report background-error improvement and subject mismatch separately. Do not use average MSE over flat regions to judge the entire task.

### 18.2.3 Data and representativeness

Weather, lighting, roads, and motion are scene factors. Split training/development/test data by independent capture groups before further processing. Primary work such as BDD100K helps explain multitask data and scene coverage, but this book has not downloaded that dataset or trained its models. Obtain the license, annotation protocol, and actual split before reporting measured conclusions.

Simulated images support changes under simulated conditions; they cannot replace evaluation of a road system. Retain unknowns when measurements or annotations are missing, rather than presenting generated images as real vehicle data. The introductory class analyzes only offline inputs and the task chain, without controlling real vehicles.

### 18.2.4 Put limitations into the project protocol

Write the scene, imaging target, downstream task, and timing budget into a problem card. Record failure denominators and uncertainty. If only an imaging reference exists, promise evidence only at that level. If downstream annotations are also available, provide the corresponding protocol. Do not combine the best results from two tasks into a single generalization claim.

![Figure 18-2: Imaging and downstream evidence](../figures-en/ch18/driving.svg)

*Figure 18-2: Imaging and downstream evidence.*

## 18.3 Multiple Cameras, Synchronization, Latency, and Energy in AR

### 18.3.1 Geometry and time

AR combines observations, pose, geometry, and display in an interactive task. Accurate static calibration does not ensure that left and right cameras are synchronized during motion, or that displayed content corresponds to the correct instant. Apply CH10's coordinate contract together with CH12's timing contract: define the reference coordinates and target time before comparing image quality.

**Worked example 18-6: Misalignment from desynchronization.** If the start times of the left and right camera exposures differ by 5 ms and a teaching target moves through the image at 200 pixel/s, the nominal displacement difference is 1 pixel. This example illustrates only a fixed image-velocity model; real 3D projection, exposure integration, and rolling shutter require additional accounting. Small static reprojection error does not establish motion synchronization.

**Reasoning and transfer.** Convert 5 ms to 0.005 s; 200 px/s × 0.005 s = 1 px. This displacement can matter even with accurate static calibration. Transfer: add a row-time offset and separate timing from optical geometry and exposure integration.

### 18.3.2 Timing budgets

Capture, processing, pose/geometry, and display all have events. Motion-to-photon measurement requires the correct endpoints and tools; model inference is not the complete interaction latency. Overlap, scanning, and queues change a serial budget. Start with a baseline that can be calculated by hand, then calibrate it using actual events.

**Worked example 18-7: 35 ms and the frame period.** Serial stages of 16 + 6 + 8 + 5 ms total 35 ms. The period at 30 fps is 33.333 ms, so the budget is exceeded by approximately 1.667 ms. This shows that the stated budget is unmet; it does not establish a measured 35 ms latency on an AR device. Frame rate, responsiveness, and future-frame dependence are also distinct quantities.

**Reasoning and transfer.** The serial sum is 35 ms; frame period 1000/30=33.333 ms, exceedance 1.667 ms. Transfer: allocate shared/independent resources and simulate overlap before interpreting that serial budget as throughput.

### 18.3.3 Sustained resource use

Multiple cameras, models, geometry, rendering, and display may share resources, and sustained performance also depends on thermal state and scheduling. The live-buffer, copying, and backend records in CH15/CH17 help explain bottlenecks. Energy measurement requires tools, boundaries, and repeated trials. Mark missing data as awaiting measurement; do not infer battery life from a single fps value.

AR quality includes imagery, geometric alignment, timing, and task experience. A clearer but later result may fail the interaction goal; lower latency with an incorrect scene is also not success. Freeze thresholds and data first, then check each requirement on independent tests.

### 18.3.4 Primary reading and teaching models

Azuma's original AR survey provides research context for registration and real-time operation. This chapter checks task definitions and sources only; it does not treat a 1997 paper as a current product specification. The time sources, calibration, and tools for actual cameras, IMUs, and displays require separate verification. This chapter contains no AR-device measurements.

![Figure 18-3: AR timing and budgets](../figures-en/ch18/ar-budget.svg)

*Figure 18-3: AR timing and budgets.*

## 18.4 Reading Papers, Reproduction, and Source Verification

### 18.4.1 Start with the original problem

Extract the task, key assumptions, input/target domains, model, and experimental protocol before reading headline results. Save the paper version, sources, code/weights, and licenses. Secondary descriptions do not replace the original method. List missing conditions as questions; do not infer unspecified training configurations from figures or tables.

**Worked example 18-8: Reproduction differences.** The original paper uses linear RAW, scene-based grouping, and a fixed high-resolution reference; the actual implementation uses JPEG, random frame-level splits, and a target from another camera. Even if both metrics are called PSNR, the task has changed. Build a difference card first, then decide what an approximate reproduction can support. A lower score is not always an implementation error.

**Reasoning and transfer.** RAW/JPEG differ in signal processing; frame split leaks original scenes; another-camera target adds registration/color changes. Three protocol differences cannot be explained solely by a new network. Transfer: construct a one-factor reproduction-difference experiment.

### 18.4.2 Baselines and single-factor changes

A runnable conventional baseline and a paper's baseline have different roles: the former checks the task and a simple reference, while the latter checks method reproduction. Change only one main factor in a new candidate, keeping other data, training volume, targets, and evaluation fixed. Necessary differences, such as insufficient resources, must be disclosed as conditions of approximate reproduction.

**Worked example 18-9: Attribution when several factors change.** If error falls after doubling the model, increasing training data, and adding postprocessing, the improvement cannot be attributed solely to a new loss. Independent ablations or controlled experiments are needed. If resources permit only one change, narrowing the question is more credible than claiming a single contribution from multiple changes.

### 18.4.3 Method inputs and evaluation labels

References, motion ground truth, validity masks, and targets may be available only for scoring; they must not secretly enter the method. L13 fits weights using training references, while test inference sees only the input and artifact; L18 audits that same protocol. Training/test boundaries and available information are central to evidence validity, beyond file organization.

Report simulated ground truth, manual annotations, and proxy metrics separately. Missing ground truth does not prevent observation, but it limits conclusions. More realistic generated imagery adds no real-device evidence. Primary sources, independent data, and execution artifacts together form a reviewable chain.

### 18.4.4 Reproduction packages and locating differences

A minimal package includes the problem, protocol, sources, input/weight checksums, versions, commands, baseline, variants, metrics, failures, and resources. Screenshots or the fastest single timing are insufficient. Separate deterministic quality from variable timing, explain the error tolerance, and identify unreproducible parts when artifacts are missing.

L18 runs a fixed repository script rather than arbitrary commands in a manifest. The manifest records work; it does not authorize automation. Rerun known baselines and difficult cases, compare configurations and values, then audit conclusions. Successful reproduction and success at the algorithm's task are different results.

![Figure 18-4: The paper, actual reproduction, and changes](../figures-en/ch18/research.svg)

*Figure 18-4: The paper, actual reproduction, and changes.*

## 18.5 Project Selection, Milestones, and Team Responsibilities

### 18.5.1 Refutable questions

Specify the scene and input, baseline, one variable, quality/latency/buffer thresholds, independent tests, and failure conditions. Thresholds can be frozen after development trials and must remain fixed during final testing. Threshold exercises on previously viewed data are retrospective audits, not preregistration or new independent validation.

**Worked example 18-10: Rewriting an aspiration.** Replace “better night scenes” with “under the given three-frame/buffer budget and motion range, a single change in weighting reduces static error relative to direct averaging, while degradation in the motion ROI stays below the threshold frozen during development.” Experimental design becomes possible when inputs, controls, and possible failure are explicit.

### 18.5.2 Minimum project artifacts

P01 uses RAW/ISP/3A and diagnosis for an explainable camera; P02 chooses HDR or night imaging as one multiframe theme; P03 implements camera data flow and a fixed model; P04 investigates one question from an original paper. Each route has a minimum runnable baseline, a single-factor change, failure analysis, and reproduction. The projects do not mechanically concatenate all 18 chapters.

The [integrated project briefs](../projects/README.md) provide student entry points and audit templates, following the planned durations and individual workloads: P01, four weeks and 12–16 hours; P02, five weeks and 16–24 hours; P03, five weeks and 18–26 hours; P04, six weeks and 24–36 hours. These are suggested per-person workloads. The two-hour L18 audits a project already in progress.

### 18.5.3 Milestones and resources

Complete the minimal baseline first, then changes and evaluation, and finally generalization, resources, and defense. Weekly milestones require actual artifacts and a responsible person. Adjust tasks promptly when devices or data are unavailable. Preserve T0 objectives and pending-measurement tables when resources are missing; inability to access the target NPU does not justify fabricated deployment results.

Projects may share engineering work, but research assessment requires independent questions and evidence. List contributions to P03's system implementation and P04's methodological research separately. A single code commit cannot count twice as two research contributions. Source code, parameters, runs, and analysis each have clear responsibility boundaries.

### 18.5.4 Individual defense

Each member explains a key assumption, a domain/formula, a failure, and a resource tradeoff. Record individual contributions through verifiable artifacts and understanding, rather than scoring by lines of code or equipment cost. Separate team results from individual defenses. Open-ended tasks allow different implementations, but require evidence for the same task.

A failed project can still pass: its method, differences, counterexamples, and reruns are complete, and its conclusions stay within the evidence. If a paper's results are not reproduced, locate the relevant conditions rather than hiding failures. Derive the next question from reproducible differences; “use a larger network later” does not replace a hypothesis.

## 18.6 Defense, Failure Analysis, and Further Research

### 18.6.1 Match each conclusion to evidence

Organize the defense around the problem, protocol, baseline, single-factor change, results, failures, resources, and limitations. Each conclusion has corresponding files, commands, metrics, and scope. Display images use common cropping and presentation; numerical results come from actual arrays. Steps that have not run remain marked as awaiting validation.

**Worked example 18-11: A mean hiding failure.** Baseline errors for three scenes are [0.04, 0.02, 0.01], and candidate errors are [0.02, 0.03, 0.01]. The differences are [−0.02, 0.01, 0], averaging −0.003333. The mean improves, but if the criterion requires non-increasing error in every scene, the second scene fails. Do not hide it by changing averaging weights, or claim population-wide significance from three scenes.

**Reasoning and transfer.** Paired differences are −0.02, +0.01, 0, with mean −1/300. Scene 2 violates a per-scene nonincrease criterion. Transfer: select the independent unit first and retain both mean and every-scene decisions.

<!-- equation-source
$$
\Delta_i=e_i^{\rm candidate}-e_i^{\rm baseline},\qquad\overline\Delta=\frac1N\sum_i\Delta_i.\tag{18-1}
$$
-->
<img src="../figures/equations/ch18-18-1.png" width="453" height="65" alt="Equation (18-1): \Delta_i=e_i^{\rm candidate}-e_i^{\rm baseline},\qquad\overline\Delta=\frac1N\sum_i\Delta_i.">

The independent unit is a scene or a capture group defined by the protocol. Correlated patches or consecutive frames are not additional independent samples. Report the mean, per-scene criteria, and uncertainty separately; repeated crops do not increase the independent sample size.

### 18.6.2 Successful reproduction and task failure

Matching configurations, weights, and quality tables across reruns shows that the specified implementation is reproducible; reconstruction may still miss the task threshold. L18 reruns a saved difficult-texture case from L13 and applies an explicit retrospective classroom threshold, without pretending it was specified before the original experiment. Retain separate columns for algorithm failure and audit success.

**Worked example 18-12: Two kinds of success.** Two model outputs match and both have error 0.026, meeting the reproduction tolerance of 1e−12, but missing the classroom limit of 0.01. Successful reproduction does not mean successful reconstruction. This threshold is an audit exercise on an already observed case; new research must freeze thresholds before independent testing.

### 18.6.3 Limitations and the next hypothesis

Begin failure analysis with distinguishable causes: data domain, registration, training, model, evaluation, or resources. Change one factor in the next experiment and state in advance what result would refute the explanation. If the claim is “the new kernel causes texture failure, ” keep the scene/model fixed and change only the kernel in testing. Do not add both data and model capacity and call the explanation confirmed.

Retain unchecked conditions in the reproduction-difference card, and do not describe future resources as already available. Real devices, more scenes, licensing, and teaching trials belong to later acceptance. Update emerging-topic sources by verification date, avoiding the treatment of marketing or market predictions in the original manuscript as facts.

### 18.6.4 Complete project delivery

The final package includes a problem card, source card, authoritative manifest, code/configuration/artifacts, baselines/variants/failures, resource and rerun instructions, and team and individual contributions. Acceptance checks both numerical results and the boundaries of input information and conclusions. The P01–P04 briefs are executable specifications; they do not mean this book has already completed every integrated project for students.

![Figure 18-5: Per-scene and audit results](../figures-en/ch18/evidence.svg)

*Figure 18-5: Per-scene and audit results.*

**Worked example 18-13: Device example—freezing a reproducible experiment card on R1.** On reference device R1 (a publicly sold Snapdragon 8 Gen 3 phone), public Camera2 semantics support decomposing end-to-end timing into verifiable events [Public documentation]: read the start of first-row exposure from `SENSOR_TIMESTAMP` and verify its timebase, obtain exposure time and sensor readout interval from `SENSOR_EXPOSURE_TIME` (nanoseconds) and `SENSOR_FRAME_DURATION`, and associate requests with CaptureResult results. This decomposition is supported, but actual durations must be measured on the device with the CH16/CH17 and L18 tools; this book cites no measured durations. The teaching experiment card freezes three design elements [Teaching example values]: baseline = default request, variable = change one control only, ablation = rerun under the same protocol and report separately. Calculate sample size using scenes rather than frames as independent units. For four scenes with baseline-minus-candidate differences [−8, −6, −10, 0] ms (negative values mean the candidate is slower), the mean is $`(-8-6-10+0)/4=-6`$ ms. For a separate uncertainty illustration, assume a per-scene standard deviation of 5 ms; this is a teaching assumption, not the sample standard deviation calculated from the four differences above. With that assumption, the standard error of the mean is approximately $`5/\sqrt{4}=2.5`$ ms. The illustrative band −6±5 ms is the mean plus or minus two assumed standard errors; it is not a justified 95% confidence interval estimated from four scenes. Such an interval requires an explicit sampling model and treatment of the estimated variance. These selected teaching scenes do not establish population-wide performance. Treating 40 consecutive frames as 40 independent scene samples would understate uncertainty through pseudoreplication (18.6.1). Classroom question: which timing terms can still change during an ablation rerun, and which must be frozen?

**Reasoning and transfer.** Baseline-minus-candidate mean is −6 ms, so this sign convention means the candidate is slower. Assumed standard deviation 5 ms gives SE = 2.5 ms; it is separate from the actual sample SD≈4.3205 ms of the four values. Transfer: change from this illustrative two-assumed-SE band to a declared estimated-variance sampling model before claiming confidence coverage.

## 18.7 Classroom Exercises and Homework

Classroom activities are interleaved with the 90-minute lecture. Predict first, then check using small arrays or a program.

| Activity | Section | Student activity | Observable artifact |
|---|---|---|---|
| E01 Rewrite a vague goal | 18.1, 18.5 | Add a task, actions, baseline, and criteria to “smarter photography” | Testable problem card |
| E02 From images to tasks | 18.2 | Identify missing evidence in “better image quality therefore improves detection” | Imaging/task evaluation table |
| E03 AR timing budget | 18.3 | Calculate 35 ms and the difference from the frame period; mark missing measurements | Timing and synchronization contract |
| E04 Paper/reproduction differences | 18.4 | Tabulate differences between an example paper and implementation conditions | Source and gap card |
| E05 A mean hiding failure | 18.6 | Calculate three-scene differences and check the preset success criteria | Per-scene results and limitations |

H01–H06 are core homework; H07–H08 are research extensions. Graduate students also provide ablations and evidence. Teacher answers are maintained separately and are not included in the student chapter.

| Question/type | Task | Assessment focus |
|---|---|---|
| H01/Concept | Distinguish large-model suggestions, tool execution, generated images, measured imaging quality, and downstream task performance; give the evidence needed for each. | Tasks and verification |
| H02/Calculation | Calculate the total of serial 16/6/8/5 ms stages and the difference from a 30 fps period; list overlap/queue/display events still requiring measurement. | Budget conditions and timing boundaries |
| H03/Calculation | Calculate the three-scene baseline/candidate differences and their mean. Judge success under “no increase in any scene, ” explaining the independent unit and limits on population inference. | Means, failures, and evidence scope |
| H04/Concept | Compare automotive and AR requirements for exposure, synchronization, geometry, latency, and sustained load; explain why image metrics cannot directly establish task performance or safety. | Constraints and evaluation levels |
| H05/Diagnosis | List possible data/domain, training, implementation, evaluation, and resource differences when a paper's results are not reproduced; propose a minimal check for each category. | Locating differences |
| H06/Design | Turn a vague imaging goal into a task, data, baseline, one variable, thresholds, test groups, budget, and reproducible milestones. | Refutable, implementable protocol |
| H07/Research | Choose an original paper and build a source card covering actual reproduction differences, two independent ablations, generalization groups, failures, and handling of missing resources. | Primary evidence and experimental organization |
| H08/Research | Derive the next hypothesis from a reproducible project failure. Prespecify the variable, counterexample, success criteria, and resources, and explain what result would refute the hypothesis. | A new, refutable question |

### Assigned evidence audit and completed project connections

Implement [the claim/artifact student audit](../student/research_audit.py). Validate nonempty unique claim IDs, scope, status and hashed nonempty artifacts; a completed claim without files fails. Independently reviewed status also needs a named reviewer and a separate hashed review artifact. A manifest records provenance; it does not authorize running arbitrary commands. Compare numerical data using the specific frozen tolerance, with timing excluded from deterministic identity.

Core L18 reruns the declared original L13 package and keeps its failed retrospective texture threshold. T18-A extends this to [completed P02](../projects/p02/REPORT.md) or [completed P03](../projects/p03/REPORT.md), using the specific repository module; T18-B investigates a retained failure; T18-C builds the implemented/local/independent/pending claim register and individual defense. Complete programs are distributed via instructor notes. Remove a checksum/artifact from a copy and prove that the audit rejects it rather than approving the same incomplete records on both sides.

P02 uses development 1005 to freeze τ = 0.06 and held-out 1105/1205 generated scene groups. It retains single, direct, aligned, reject-all, and intervention trials; local motion trades accepted support against current-object fidelity. Input hashes/numerical rows are comparable across reruns; three unwarmed process-call timings vary and are not end-to-end device evidence.

P03 uses padded generated scalar byte planes, bounded timestamp association and frozen T15/T17 quantized CPU inference. It retains injected inference failure 302, missing-result timeout 303, reset/recovery, and every buffer close_count1. It compares float and quantized inference on the same copied bytes, not physical YUV. Camera2 APK build and native CPU verification are separate completed artifacts; live capture/accelerators remain pending.

P01/P04 [project briefs](../projects/README.md) are specifications with answers/rubrics, not completed exemplars. CH14 now supplies an actual packed-RAW training package whose matched-baseline negative result can be audited separately. None of these editor-run packages constitutes another person's peer reproduction or individual student defense.

A staged submission assigns a responsible person and concrete artifact:proposal/protocol, baseline, controlled change, held-out table/failure, resource record, individual defense. Each person explains one domain/formula, one failure and one budget decision. Future hypothesis must predict a discriminating test; known failure thresholds selected retrospectively cannot become preregistration.

## 18.8 Lab L18: Rerunning and Auditing Evidence

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 18: [`project_core.py`](../companion/projects/project_core.py) (P02 burst/motion runner), [`project_systems.py`](../companion/projects/project_systems.py) (P03 replay + quantized SR runner), [`evaluation.py`](../companion/chapter_07/evaluation.py) (paired statistical audit), and [`data_pack.py`](../companion/chapter_18/data_pack.py) (versioned dataset manifests).

Approximately 2 hours: 20/35/30/20/15 minutes for sources and protocol, baseline, failure, evidence, and defense. The project should already have a minimal baseline. Without a personal project, use this book's L13 reference package; a two-hour audit is not a complete P04 project.

```sh
python book/tools/labs/l18_audit.py --output /tmp/ch18-l18-v1
python -m unittest discover -s book/tools/tests -v
```

The program calls the repository's fixed l13_sr.py to rerun training, bicubic interpolation, the model, and difficult textures. It compares the submitted 60-row quality snapshot, groups, kernels, regularization, and input/weight hashes. It reads existing project evidence and does not execute arbitrary manifest commands. Timing files are excluded from equality comparisons because PC timings vary between reruns.

*Table 18-1: The audit contract.*

| Item | Actual agreement |
|---|---|
| Project | L13 teaching SR; no claim of a complete P01–P04 project or paper reproduction |
| Baseline/change | Fixed bicubic interpolation/trained four-phase head, common inputs and crop |
| Sources | Independently generated data and existing source card; record SHA256 for scripts/artifacts/CSV |
| Reproduction | Row key group/seed/domain/method/roi; absolute quality tolerance 1e−12; exact count comparison; empty tables/missing columns/missing rows/duplicates/invalid values fail |
| Difficult scene | Saved test 307 blur_mismatch texture, selected from previous evidence rather than a new independent test |
| Classroom criterion | MSE≤0.01 is only a retrospective audit exercise, not an originally preregistered threshold |
| Additional examples | Three-scene mean/per-scene checks and a 35 ms AR budget, explicitly teaching data |

Outputs include config, audit, metrics, report, and complete rerun-l13 artifacts. Retain zero/nonzero reproduction differences, difficult cases, failure criteria, and limitations. The default reproduction difference should be zero. Changed values, missing rows, or duplicates fail, while unmet task thresholds remain reported failures. The audit script exits nonzero for reproduction inconsistencies; quality-criterion failures are report outcomes, not grounds for deleting rows.

Matching invalid strings on both sides are not reproduction evidence. Before comparison, the audit requires finite, nonnegative MSE and low-resolution MSE, positive integer pixels, and nonnegative integer out_of_range. PSNR must be finite; only the zero-MSE convention used by L13 permits blank PSNR. NaN, infinity, or blank error fields fail even when identical on both sides. Error records identify the field and whether the reference or rerun side is corrupt.

Submit 2–3 Markdown pages, a conclusion/evidence table, source/difference cards, baseline and failure reruns, verification records, per-scene results, individual contributions, and the next hypothesis. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%. Complete integrated projects are graded separately according to their briefs.

## 18.9 Integrated Design and Further Reading

Combine the chapters' RAW/ISP, control, evaluation, geometry/video, model, and resource cards into one task-evidence chain. Being able to explain an assumption, rerun a counterexample, and distinguish models from devices provides the foundation for further research. The [project template](../projects/evidence-template.md) supports final review; primary topic sources and actual runs are documented in the [source card](../editorial/ch18-source-card.md).
