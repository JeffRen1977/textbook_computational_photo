# Chapter 14: Learning-Based ISP and Neural Imaging

The same RAW image can be processed into RGB using fixed modules or fed into a learning model. A model may produce natural colors in familiar scenes but show color casts under a different light source. Possible causes include input normalization, Bayer phase, the supervision target, the training distribution, or the network itself. Checking the data contract before comparing architectures can turn “AI processing does a poor job” into a diagnosable problem. This chapter uses traditional modules as a reference and a small trainable mapping to illustrate learning, supervision, and generalization; model provenance and conclusions about real devices are verified separately.

**Learning objectives**

1. Record the RAW layout, black and white levels, target color space, registration, and processing provenance.
2. Split the data by scene into training/validation/test sets, train the teaching model, and compare it with a traditional baseline using the same input.
3. Complete two independent ablations and a test under new illumination, and explain the boundaries of color, detail, and on-device resources.

Theory: 15/20/15/15/15/10 minutes, 90 minutes total; L14 takes about 6 hours and can be split across two sessions. In undergraduate week 12, allocate 45 minutes each to introductory material from this chapter and CH13; graduate students complete the training. The original L14 standard-library program trains an output head on fixed nonlinear features, and three variants have been run. It does not claim to train the entire network or reproduce a paper.

Prerequisites: CH02 RAW, CH03 ISP, CH06 color, CH07 grouped evaluation and CH13 gradients. Allow 60–90 minutes reading and six hours core L14; full packed-RAW training adds three hours in two sessions. These estimates await student trials. Original L14 fits a fixed-feature head; the new L14-RAW route trains both layers from packed RAW and is a separate assignment, not T15 scalar SR.

## 14.1 Traditional ISP and Learned Mappings

### 14.1.1 Modules and Signal Domains

CH03 explains black-level subtraction, demosaicing, white balance, color transformation, and output encoding one by one. Each step has an input layout, numerical range, and parameters. Learning-based methods also require this information; calling an input RAW does not exempt it from specifying black and white levels or justify accepting any arbitrary layout. Some models actually take a preprocessed four-channel floating-point array as input, not raw sensor bytes.

**Worked example 14-1: Where does the learning target lie?** One model outputs linear RGB [0.1, 0.2, 0.3]; another outputs encoded RGB with the same three numbers, but the color meanings differ. A zero difference between them does not prove they match. First establish the white point, color space, encoding, and display; if conversion is needed, record the conversion algorithm rather than relying on display software to handle it automatically.

### 14.1.2 End-to-End Processing and Partial Replacement

An end-to-end approach can learn multiple processing stages from a specified RAW representation; partial replacement can retain interpretable black-level subtraction and color processing while assigning denoising or demosaicing residuals to a model. Both are research options, and their capabilities must be supported by training and testing. In a hybrid of modules, label the domains on the arrows to avoid repeated black-level subtraction, repeated white balance, or adding residuals in the wrong domain.

L14 first applies fixed demosaicing and normalization using known teaching exposure/illumination to obtain linear RGB, then predicts residuals from local nonlinear features. The original input is still simulated Bayer RAW, but the neural module does not learn the entire ISP directly. This clearly defined boundary makes the data and ablations easy to audit, and also shows why it cannot substitute for performance evidence from a general end-to-end model.

![Figure 14-1 Locations of traditional and learning modules](../figures-en/ch14/pipelines.svg)

*Figure 14-1 Locations of traditional and learning modules.*

### 14.1.3 Sources of Supervision Targets

A supervision target may come from an independent high-quality capture, a long exposure, another camera, or the output of a fixed teacher ISP. Different targets contain different processing and errors. A long exposure may include motion; another camera may introduce disparity and color differences; a teacher output may include sharpening/local tone mapping. The model fits the specified target, which does not automatically make that target the sole physical ground truth.

**Worked example 14-2: Consequences of teacher clipping.** The teacher clips a linear value of 1.2 to 1. A prediction of 1 has zero error relative to the teacher, but this does not prove that the response beyond saturation was recovered. If the research goal is only to imitate the teacher, this result can support a claim of mapping fit; if the goal is true radiometric recovery, unsaturated observations and a reference are needed. The conclusions must not be conflated.

**Reasoning and transfer.** The clipped teacher value eliminates the difference between underlying 1 and 1.2, so zero teacher loss cannot verify recovery above saturation. Transfer: preserve saturated validity and add a lower-exposure observation before claiming radiometric recovery.

### 14.1.4 Interpretable References and Research Questions

A traditional baseline provides modules, ranges, and intermediate images, helping identify where an improvement comes from. Do not deliberately weaken the baseline with incorrect white balance or phase and then claim that learning wins. Set baseline parameters during development and freeze them before testing; likewise, disclose the learning method's training data, budget, and actual outputs.

The question in this chapter is: “Under the specified synthetic sensor, noise, exposure, and teacher target, how does a local residual model affect error and color?” This is not the same as asking whether “a learning-based ISP can adapt to every phone.” Real sensors, cross-camera targets, and on-device performance are separate experiments for later. First make the small question into evidence that can be rerun.

## 14.2 RAW Representation and Paired Data

### 14.2.1 Active Area, Container, and Color Phase

Tightly packed RAW12, 16-bit containers, and floating-point normalization are different representations. Reading them requires specifying bit order, row stride, active area, and Bayer layout. Cropping or rotating changes the phase; four-channel packing must include the specific sampling offsets and must not be treated as ordinary RGBA.

**Worked example 14-3: Phase changes with cropping.** The top row of RGGB is R, G, and the next row is G, B. Shift the crop origin one pixel to the right, and the top row becomes G, R while the bottom row becomes B, G—that is, GRBG. Reading it as RGGB still gives the network incorrect color locations. Before investigating checkerboard artifacts in the network, check the crop, packing, and output phase.

**Reasoning and transfer.** For even-origin RGGB, packed channel k=2r+c reads raw[2j+r, 2i+c]:00R, 01G, 10G, 11B. A 4×4 raw grid packs to 2×2×4, while outputs have four RGB triplets per cell. Transfer: shift origin right and reject GRBG unless a declared conversion/model exists.

![Figure 14-2 RAW range and phase](../figures-en/ch14/raw-contract.svg)

*Figure 14-2 RAW range and phase.*

### 14.2.2 Black and White Levels

Teaching normalization first subtracts the black level, then divides by the effective span:

<!-- equation-source
$$
u=\frac{p-b}{w-b},\qquad w>b.\tag{14-1}
$$
-->
<img src="../figures/equations/ch14-14-1.png" width="280" height="59" alt="Equation (14-1): u=\frac{p-b}{w-b},\qquad w&gt; b.">

p, b, and w use the same RAW code-value units; u is dimensionless. Per-channel black levels, dynamic black levels, and clipping policy must be saved with the data. Negative values may come from noise, and values above the white level may result from the container or an incorrect interpretation; whether to clip is an algorithmic decision and should not be hidden.

**Worked example 14-4: Range calculation.** p=544, b=64, w=1024, span 960, u=480/960=0.5. Writing the denominator as 1024 gives 0.46875, introducing a systematic scale error into the network. If the same model is used with different black and white levels, the input should be mapped as specified rather than having its range guessed from sensor bit depth.

**Reasoning and transfer.** The effective span is 1024−64=960 code units. Subtracting black gives 480, hence .5. Dividing by white alone gives .46875. Transfer: use the actual RAW-v1 white 1023 and keep its 959 span distinct from this illustrative 960.

### 14.2.3 Geometry and Timing of Paired Data

Paired data must correspond to the same scene, region, exposure time, and target coordinates. Even with a static camera, different lenses, distortion, and cropping may cause misalignment; during motion, a long exposure is even more likely to alter edges. Save registration quality and invalid masks; do not mistake double edges in the target for details recovered by the model.

**Worked example 14-5: Misalignment-induced false error.** If a black-and-white step edge is misaligned by one pixel, it produces a large squared error in the boundary band even when the intensity is correct. Blurring the target to reduce the loss may conceal a registration problem. Diagnose by first checking coordinates against fixed markers or a noise-free grid, then inspect color and the network; do not directly increase model capacity.

### 14.2.4 Target Color and Validity Masks

Once the target is fixed as linear or encoded RGB, record its color space, white point, matrix, white balance, encoding, clipping, and post-processing history. Use a consistent mapping for display; independently stretching each model output changes the basis for comparison. If the target has no ground truth from a color chart/light source, do not fill in a color-ground-truth score that does not exist.

The target for L14 is the linear RGB of the generated scene. Simulated RAW is produced by sampling that scene after applying the teaching illumination and exposure using RGGB, then adding fixed Gaussian noise and quantizing. Both the traditional method and the model read the public teaching illumination/exposure metadata; the target is used only for training and evaluation. Without a real response curve or lens calibration, the generated reference cannot be called a real-phone calibration.

## 14.3 Network, Loss, and Color Constraints

### 14.3.1 Shape and Residuals

The neural module should disclose its input shape, features, output, and upsampling. L14 extracts the current pixel's three channels and three-channel local means over a 3×3 neighborhood from full-resolution traditional RGB, then forms 8 ReLU features using fixed random weights and adds a bias, for a total of 15 features. Only the 15×3 residual output coefficients are trained; adding the residual to the base RGB gives the final output.

<!-- equation-source
$$
\hat t(p)=B(u)(p)+W^{\mathsf T}\phi(B(u),p).\tag{14-2}
$$
-->
<img src="../figures/equations/ch14-14-2.png" width="358" height="41" alt="Equation (14-2): \hat t(p)=B(u)(p)+W^{\mathsf T}\phi(B(u), p).">

B is the fixed traditional processing, p is the output coordinate, and t is the target. φ contains local nonlinear features; the fixed features are not learned, and W has 45 trainable coefficients in total.

**Worked example 14-6: Residual domain.** Add the linear residual [0.01, −0.02, 0] to the baseline RGB [0.2, 0.4, 0.6] to obtain [0.21, 0.38, 0.6]. If the residual was trained in the encoded domain, it cannot be added directly to the linear baseline.

### 14.3.2 Pixel Loss and Edge Term

The baseline uses the sum of squared target residuals plus ridge regularization. The edge term constrains differences between neighboring output residuals; it does not directly guarantee perceptual edges or color accuracy:

<!-- equation-source
$$
J(W)=\sum_p\|r_p-W^{\mathsf T}\phi_p\|^2+\eta\sum_{p,q}\|(r_q-r_p)-W^{\mathsf T}(\phi_q-\phi_p)\|^2+\lambda\|W\|^2.\tag{14-3}
$$
-->
<img src="../figures/equations/ch14-14-3.png" width="679" height="61" alt="Equation (14-3): J(W)=\sum_p\|r_p-W^{\mathsf T}\phi_p\|^2+\eta\sum_{p, q}\|(r_q-r_p)-W^{\mathsf T}(\phi_q-\phi_p)\|^2+\lambda\|W\|^2.">

r=t−B, and p/q are horizontally adjacent interior points; η=0.2, λ=0.01. Multiplying both features and target differences by the square root of η and treating them as additional samples allows training to continue with the normal equations. Defining the direction and boundaries makes this more reproducible than merely writing “edge loss”; vertical differences are not included in this experiment, a known limitation.

**Worked example 14-7: Single-pixel error.** Target [0.2, 0.4, 0.6], prediction [0.3, 0.4, 0.5], three-channel MAE is 1/15, and MSE is 1/150; the sum of squared channel errors 0.02 must not be called the mean error. Changing the domain or MAX also changes the evaluation, so these must be fixed first.

**Reasoning and transfer.** Absolute differences 0.1, 0, 0.1 sum to 0.2; mean 0.2/3 = 1/15. Squared differences sum to 0.02; mean 0.02/3 = 1/150. Transfer: for a scalar hidden tanh feature with x = 1, w = 0, v = 0.2, target = 0.1, compute gradient −0.04 and verify it numerically; matrix gradients must divide by all output elements.

### 14.3.3 Range, Clipping, and Color

The network output may be negative or exceed 1. For L14 numerical metrics, retain the full output and record the number of out-of-range channels; clip to 0–1 only when directly quantizing for PNG. If deployment requires clipping, evaluate the clipped pipeline as an explicit step; do not hide it in the display function.

**Worked example 14-8: Mean bias is not ground-truth color difference.** The mean RGB errors by channel are [0.01, 0, −0.02], indicating systematic bias in the specified linear domain; this is not a standard color difference or an illumination angle. Positive and negative errors can also cancel, producing a small mean despite large local errors, so interpret it together with MSE, regional maps, and validity.

### 14.3.4 Boundaries of Architecture and Budget

Multilayer convolutions, residual connections, attention, and hybrid modules are starting points for research and require the original methods and protocols. DeepISP and Learning to See in the Dark provide different backgrounds in end-to-end or RAW learning; this chapter checks only their abstracts and tasks, and does not copy their networks, data, or reported paper results. The fixed-feature head has the advantage of visible training steps, but its limitations are its expressive capacity and small data scale.

Few model parameters do not imply low memory use for the complete system. Fixed demosaicing, local features, inputs and outputs, and temporary objects all require space; actual Python list memory cannot be inferred from a float32 array. Before converting for an on-device backend, first freeze the entire B and φ processing pipeline, rather than deploying only W and claiming that the task is equivalent.

![Figure 14-3 Residual and loss](../figures-en/ch14/model-loss.svg)

*Figure 14-3 Residual and loss.*

The original L14 descriptions below refer to its fixed-feature hybrid and closed-form solver. The separate assigned L14-RAW route below trains both matrices from packed RAW, selects by validation and uses fixed teacher-ISP targets. Keep their data, model, target and optimizer records separate.

## 14.4 Training, Data Splits, and Reproducibility

### 14.4.1 Split by Scene Before Creating Patches

Consecutive frames, crops, and augmentations from the same scene are highly correlated. Randomly splitting by frame may cause test regions to have already appeared in training; instead, split by original scene/acquisition group before creating patches. Illumination or exposure variants of the same base image must also stay with the original group; different filenames do not make them independent scenes.

**Worked example 14-9: Leaky grouping.** Scene A contains A 1/A 2/A 3, and scene B contains B1/B2. Splitting A 1 for training, A 2 for validation, and A 3 for testing lets the same scene cross splits. If the goal is generalization to new scenes, all of A should be in one split, with different scenes used for validation/testing; two scenes are not enough to organize three complete splits, so collect more data rather than inventing independence.

**Reasoning and transfer.** All A variants share an original scene and must stay together. With only A/B groups, three disjoint nonempty splits are impossible. Transfer: count original groups after exposure augmentation rather than reporting doubled independent scenes.

### 14.4.2 Roles of Training, Validation, and Testing

Training is used to fit parameters, validation for development choices, and testing for evaluation after the model is frozen. L14 uses scene seeds 41/43/47 for training, 59/61 for validation, and 71/73/79 for testing. The program fixes the teaching parameters and does not select the best model based on validation or test results; when students tune parameters, they should seal the test set first and keep selection records separate from the final evaluation.

Same-domain and new-illumination conditions use the same scene and noise-generation rules, changing only the illumination; this is a paired ablation, not two independent scene samples. Aggregate within groups by scene first; do not treat every pixel or patch as an independent replicate and thereby manufacture artificially small uncertainty. Shared scene-generation geometry also limits representativeness across scenes.

### 14.4.3 Training Logs and Artifacts

Record the inputs/targets, splits, weights, code version, regularization, and sample construction. Closed-form fitting has no epochs or learning rate, so the log should state the actual solver and objective rather than fabricate a training curve. The sum of squared samples in the normal equations varies with the number of samples, and the no-augmentation ablation changes the data volume; report this as a change in training-data strategy, not as training with exactly the same computational cost.

**Worked example 14-10: Parameters and fixed weights.** The output W has 15×3 = 45 coefficients, and the fixed hidden weights have 8×7 = 56 coefficients, for a total of 101 values. Calling it a “45-parameter” model requires specifying what counts as trainable; deployment also requires fixed feature processing. Saving W as float32 takes 180 bytes, and all values take 404 bytes, excluding arrays and runtime overhead.

### 14.4.4 Reruns and Tolerances

A fixed seed can reconstruct the synthetic input, and a weight hash can identify the artifact. Different interpreters/solver platforms may produce small floating-point differences, so any permitted error must be defined; input and configuration hashes require exact matches, while numerical outputs may use prespecified tolerances. Providing a rerun command is more reliable than a screenshot.

When the light source, sensor, or color target changes, first check the data contract; do not, after seeing a failure, move the test illumination into calibration and then call the result independent generalization. If adaptation is needed, establish a new development/testing protocol and state that additional information was introduced, but do not mix it with the original frozen result.

![Figure 14-4 Scene splits and variants](../figures-en/ch14/splits.svg)

*Figure 14-4 Scene splits and variants.*

## 14.5 Traditional/Learned Comparisons and Failure Diagnosis

### 14.5.1 Same Input and Same Target

The L14 baseline uses fixed black-level subtraction, interpolation from neighboring pixels of matching color, and known teaching exposure/illumination normalization. Observed colors are retained directly, and missing colors are estimated by averaging matching colors within a 3×3 neighborhood; this is a small teaching demosaicing method, not a commercial ISP. The model also reuses this B, so it cannot be claimed that learning replaces the entire traditional pipeline.

Freeze the target, valid region, border exclusion 2, display, and color space together. Evaluate the base model, the version without the edge term, and the version without exposure augmentation; the reference is provided separately by the generator. Do not temporarily change the target or remove the regions where a model fails. For color casts, first inspect the actual input rather than relying only on the overall visual impression.

### 14.5.2 Two Independent Ablations

For the no-edge-term ablation, set only η=0, leaving the rest of the data and features unchanged. For the no-augmentation ablation, retain only training samples at exposure 1, leaving the edge term and features unchanged; the base model uses exposures 1 and 0.4 and is evaluated at exposure 0.7. Each ablation starts separately from the base model; do not treat the combination of removing both as two independent experiments.

**Worked example 14-11: Ablation attribution.** Base error 0.01 and no-edge error 0.012 may support the conclusion that the edge term contributes in this configuration; if the model is also doubled, the data changed, and training increased to 0.008, the result cannot be attributed solely to the edge term. Retain another ablation even if it shows no improvement, indicating that the effect depends on the task rather than being guaranteed.

**Reasoning and transfer.** Changing one edge term changes one factor; changing data/model/budget simultaneously confounds the result. Advanced packed-RAW ablations freeze W1 or replace exposure (0.4) with a second exposure of 1, preserving group/patch count. Transfer: retain their actual early-stop steps and do not describe equal maximum budgets as equal observed work.

### 14.5.3 Diagnosing Color, Layout, and Registration

For color casts, first check black and white levels, Bayer pattern, WB, target color space, and display. For checkerboard patterns, check the four phases/packing and upsampling, then the model; for doubled edges, check registration, timing, and motion. For each candidate cause, provide a discriminating check: fixed noiseless color patches, coordinate markers, per-stage ranges, and local comparisons against the same target, rather than simply changing the network.

The evaluation region includes the whole image and a fixed band around object boundaries; record MSE and RGB deviation. The boundary band also includes background/object pixels on both sides and is not an accurately annotated contour, so it must not be called boundary-detection accuracy. The out-of-range count is computed over all output channels and cannot be treated as valid ROI coverage.

### 14.5.4 Across Illumination and Sensors

The new illumination factor in this experiment is [1.6, 0.8, 0.6]; both sides read the teaching metadata for normalization. The change affects color-channel noise and quantization. If model performance declines, this indicates a transfer limitation under this simulated condition; it does not prove failure to estimate unknown illumination, because the light-source factor is supplied information.

**Worked example 14-12: Error sources when metadata is missing.** If the red response 0.6 in RAW comes from scene red 0.3 multiplied by illumination 2, outputting 0.6 without dividing out the illumination will cause an input-scale mismatch to be mistaken for a model color cast. Real devices need to obtain or estimate the corresponding parameters; a known teaching light source is not equivalent to measured ground truth for a real light source.

**Reasoning and transfer.** Response 0.6 equals scene 0.3 times illumination 2; known normalization divides by 2. Missing illumination is extra uncertainty, not a trainable-model diagnosis by itself. Transfer: test a changed light with both methods receiving identical metadata, then separately test deliberately incorrect metadata.

## 14.6 Hybrid Modules, Cross-Domain Transfer, and On-Device Constraints

### 14.6.1 Preserve the Contract in Interpretable Modules

Retaining black-level subtraction, color, and layout while using local learning for the residual is an auditable hybrid approach. Each time a module is replaced, the training domain still needs to be checked: a model trained on WB-processed RGB must not be given un-WB-processed RGB at deployment. Adding a traditional module may improve controllability, but does not automatically guarantee generalization.

![Figure 14-5 Transfer and deployment boundaries](../figures-en/ch14/transfer.svg)

*Figure 14-5 Transfer and deployment boundaries.*

### 14.6.2 Adaptation Requires Additional Evidence

Domain adaptation, self-supervision, or limited calibration are research questions; state which target-domain observations were used. Keep adaptation data separate from the final test, and give the baseline reasonable available information as well; do not let the candidate use ground truth from the target camera while the baseline uses only unknown illumination and then call the comparison fair.

Cross-sensor work requires information about layout, response, noise, saturation, and target colors. This experiment has only one simulated RGGB sensor, so it supports no real cross-sensor conclusions. Merely changing the sensor name in the configuration does not constitute a new-domain experiment; both the source of model-generation parameters and actual data acquisition should be documented.

### 14.6.3 Preserve the Complete Task On Device

The RAW input, traditional B, features φ, output head, and display together form the application task. When CH17 performs conversion/quantization, first compare outputs of the entire path on fixed inputs, then quantize an individual module; counting only matrix multiplication while omitting RAW reading, demosaicing, and feature generation overstates the benefit.

List layer outputs, temporary buffers, weights, and copies separately; PC execution supports only numerical checks and teaching reruns. The actual device backend, operator support, SDK version, and sustained runtime must be measured separately. Small training weights do not mean that a camera’s full-resolution pipeline can run in real time.
**Worked example 14-13: Device example—division of labor between Spectra ISP and learning modules on R1.** The platform components of reference device R1 (a publicly sold retail phone with Snapdragon 8 Gen 3) include both Spectra ISP and Hexagon NPU: the teaching design here combines fixed processing with a learned residual stage. This is a possible hybrid design, not a verified account of R1's internal pipeline. The division of labor in Lab L14—a fixed traditional B plus a residual output head with 45 coefficients—is a teaching-scale illustration of this boundary. Hand calculation [Teaching example values]: suppose full-resolution RAW is 12 MP, and the residual output is three-channel float32 per pixel. Then the output tensor alone occupies 12×10⁶×3×4 B = 144 MB; the weights W themselves are only 45×4 B = 180 B (see Section 14.3.1). “A small model” does not mean that the full-resolution camera pipeline has a small memory footprint, consistent with the complete-task accounting in 14.6.3. Measurement boundary: the platform component names are drawn from [Public documentation], while the fixed-plus-residual design is the teaching implementation; 144 MB is a teaching example value, not a measured value for R1; actual runtime must be measured on T1/T2 devices (see Chapters 15–17 and their labs). Classroom prompt: if the residual head is replaced by a 3×3 convolution producing 64 output channels, how much do the output tensor and weights change?

### 14.6.4 Conclusions and Further Questions

This chapter connects data representation, supervision, training, and ablation into a closed loop: first clarify what is being fit, then organize evidence by independent scenes, and finally locate failures. Larger networks can be studied further, but research should begin with a testable change rather than scaling up first and looking for an explanation afterward.

P04 can explore the optional edge target or exposure-augmentation question, and P03 reuses the complete model provenance and input contract; real phone data comes from CH16 capabilities and metadata, and deployment from CH17. Record synthetic results, real paired data, and device performance separately; do not use one to fill in for another if any is missing.

## 14.7 Classroom Exercises and Homework

Classroom activities are interspersed throughout the 90-minute lecture; predict first, then check using a small array or a program.

| Activity | Section | Student activity | Observable output |
|---|---|---|---|
| E01 Data-domain review | 14.1, 14.2 | Add layout, range, and processing provenance for RAW and teacher RGB | Input/supervision contract |
| E02 Normalization and phase | 14.2 | Calculate black-level subtraction and normalization; draw the color arrangement after an odd crop | Numerical values and coordinate table |
| E03 Find data leakage | 14.4 | Group by scene, consecutive frames, and patches | train/validation/test lists |
| E04 Loss and display | 14.3, 14.5 | Calculate RGB error and correct a comparison using independently stretched images | Error calculation and same-display image |
| E05 Ablation and transfer | 14.5, 14.6 | Split a plan that changes three factors at once into independent experiments | Variable, prediction, and limitation cards |

Homework H01—H06 covers the core tasks, and H07—H08 is the research extension; graduate students must also provide ablations and evidence. The teacher’s answers are maintained separately and are not included in the student text.

| Question number / type | Prompt | Assessment focus |
|---|---|---|
| H01 / Concept | Diagram the input and output domains of a traditional, partially learned, and end-to-end ISP, and explain why a teacher ISP target cannot be equated with the single true scene. | Modules and basis for supervision |
| H02 / Calculation | Given the raw code 544, black level 64, and white level 1024, calculate the normalization; diagram the 4×4 four-channel arrangement for RGGB, and explain the phase change when the crop origin shifts right by one pixel. | Values, shape, and sampling locations |
| H03 / Calculation | For target [0.2, 0.4, 0.6] and prediction [0.3, 0.4, 0.5], calculate three-channel MAE/MSE; explain why linear-domain and encoded-domain results cannot be used interchangeably. | Denominator, domain, and error |
| H04 / Concept | Distinguish the roles of training, validation, test, and cross-domain test sets, and explain why placing adjacent frames from the same scene or overlapping patches in different groups causes leakage. | Independent units and tuning |
| H05 / Diagnosis | For color cast, checkerboard pattern, and edge ghosting, respectively, propose candidate causes in the input/layout, network, and registration, and an order of checks. | Causes are distinguishable; evidence is obtainable |
| H06 / Design | Freeze the data source, registration, target color, minimum ISP parameters, splits, loss, stopping point, and same-display evaluation. | Complete experimental contract |
| H07 / Research | Conduct two independent ablations of edge loss and training augmentation, keeping other conditions and the budget constant; use a new lighting group to test the prediction. | Ablation and generalization |
| H08 / Research | Select a hybrid module design, list the additional response/layout/noise information needed across sensors, and design an error check before deployment using the same input. | Interpretable boundaries and resources |

### Assigned full packed-RAW learning route

Implement [the RAW-learning student interfaces](../student/raw_learning.py). [Input bundle generator](../tools/labs/raw_learning_inputs.py) writes observations/metadata and separately sealed targets. Run the reference with python -m book.instructor.raw_learning --output /tmp/l14-raw-v1. Complete programs and checkpoint demonstrations belong to instructor material.

L14-RAW-V1 uses 24×24 uint16 codes, black 64/white 1023 and even-origin RGGB. Subtract black/divide 959, then divide each CFA sample by known public exposure and corresponding light factor; both methods receive the same metadata. Pack 12×12×4 in 00R/01G/10G/11B order. No demosaiced RGB enters the learned feature extractor. Each replicated 3×3 packed neighborhood gives 36 values plus bias 1. The target is the fixed CH03 teaching ISP applied to noiseless quantized synthetic RAW, divided by the same light/exposure. It is teacher-processing supervision, with interpolation/quantization/clipping limitations, rather than physical RGB truth.

W1 is 37×24, h=tanh(XW1), W2 is 25×12 after hidden bias. The base repeats center R, mean of two greens and B for each phase; residual outputs 00RGB/01RGB/10RGB/11RGB assemble back to 24×24×3. All 1188 weight values train. MSE averages N×12 outputs; G=2(prediction−target)/(12N), dW2=FᵀG and dW1=Xᵀ[(G W2_without_biasᵀ)⊙(1−h²)]. The center base is fixed metadata-normalized observation, not a full teacher ISP or target.

Adam uses 0.003 learning rate, 0.9/0.999 moments, bias correction, epsilon 1e−8, batch 288, max 160 epochs, patience 25 and improvement 1e−7. Original scene groups 1400–1411 train, 1500–1502 validate, 1600–1604 test; exposure variants stay together. Main training uses exposures 1 / 0.4; validation/test use 0.7. Select only by validation, preserve selected checkpoint/hash and curves. Two independent ablations freeze W1 or replace exposures (1, 0.4) with (1, 1), retaining group/patch counts and maximum budget. Actual stopping steps may differ.

Matched/new-light tests compare the same noisy RAW against interpretable CH03 demosaicing, fitted 37-feature linear head and trainable model. Changed light[1.6, .8, .6] remains known metadata, so it does not demonstrate unknown-light adaptation. Deliberate GRBG-as-RGGB and black 0-as-black 64 tests retain wrong-contract failures; correctly labeled unsupported CFA is rejected by the model. A new phase needs an explicit conversion/model, not relabeling. Numerical evaluation uses unclipped linear RGB on fixed 2-pixel interior, records RGB bias/range, and uses a common sRGB encoding only for viewing.

The [model card](../models/l14-raw/MODEL-CARD.md) and [data card](../models/l14-raw/DATA-CARD.md) provide measured selection/ablations, input/code hashes and resources. Submit both-layer finite differences, curves, checkpoint reload predictions within 1e−8, complete test rows, two ablations and one contract-failure diagnosis. Real RAW-v1 dark/flat crops have no paired RGB target; they cannot be used to invent this model's cross-device accuracy.



Measured selected epoch 122 gives validation MSE .00007689636 and feature change norm 2.78872. Mean matched test MSE is learned .00008260086, interpretable .00007599424 and fitted .00007853029; the full trainable model underperforms both baselines here. Under changed known light, learned .00012001899 is below interpretable .00012649557 but above fitted .00011429313. Wrong phase raises learned MSE to .02420513; wrong black level raises it to .00529056. These retained outcomes support diagnosis within five generated groups, not general superiority.

![Actual packed-RAW training/validation loss over epochs; dashed line marks selected epoch 122](../models/l14-raw/learning-curve.png)

*Figure L14-RAW. Locally measured training and validation curves; selection precedes test evaluation. Lower training loss does not imply better test performance than the interpretable ISP.*

## 14.8 Lab L14: Residual Models, Ablations, and New Lighting

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 14: [`learning.py`](../companion/chapter_14/learning.py) (learned residual feature training), [`isp.py`](../companion/chapter_03/isp.py) (interpretable baseline ISP), and [`raw_data.py`](../companion/chapter_02/raw_data.py) (16-bit CFA RAW parsing). Run: `PYTHONPATH=english python3 -m companion.chapter_14.learning --output /tmp/ch14-learning`.

Approximately 6 hours; complete the contract, baseline, training, two ablations, transfer, and report in 40/50/100/90/50/30 minutes. The standard library can run the entire basic workflow; large networks or real paired data are separate research extensions.

```sh
python book/tools/labs/l14_isp.py --output /tmp/ch14-l14-v1
python -m unittest discover -s book/tools/tests -v
```

The program generates 16×16 linear RGB targets, integer RGGB RAW, and public teaching metadata. Three groups for training, two for validation, and three for testing; the basic setup uses training exposures 1/0.4 and evaluation exposure 0.7. Noise is Gaussian with σ=0.01 before normalized sampling, then clipped to 0–1 and quantized; this is not a full Poisson sensor model. Targets are saved independently; the method reads only RAW, metadata, and frozen artifacts.

*Table 14-1. Reproduction contract.*

| Item | Actual implementation and limitations |
|---|---|
| RAW | black 64, white 1024, RGGB; no packed-data/row-alignment simulation |
| Target | Linear RGB before generation, with no encoding/local tone mapping; not claimed to be a real-phone reference |
| Traditional B | 3×3 same-color averaging, preserving observed colors; teaching exposure/lighting are known |
| Neural module | Fixed 8 local ReLU features, 15-feature output head, 45 trainable coefficients; predicts residuals |
| Training | Sum of squares + λ0.01, η0.2 horizontal differences; basic, no-edge-loss, and no-augmentation variants are independent |
| Data | Scenes 41/43/47 for training, 59/61 for validation, and 71/73/79 for testing |
| Transfer | Change only the teaching lighting to [1.6, 0.8, 0.6]; metadata is identical for both |
| Evaluation | Linear RGB, trim 2, fixed boundary band; MSE/RGB bias/full out-of-range count |

First check the layout, normalization, and baseline on noise-free color patches; then run training and verify that the two variants change only the specified factor. For display, clip all images to the same range, 0–1, and map directly to 8-bit; calculate metrics from the never-quantized arrays. In the report, state predictions first, then interpret each group's MSE and color bias; do not remove bad regions or change the lighting or η based on the test results.

Output inputs, reference, weights, config, stages, metrics, and resources; 5 scenes × 2 domains × 4 methods × 2 ROIs = 80 rows of regional results. The weights file contains three output heads; fixed features are defined by code seed 1401. For PC inference, perform one warm-up and three repetitions; exclude training and generation. Teacher artifacts may be used for demonstration before the course begins, but graduate students must still rerun training.

Submit a 3–4-page report, split and input-target contract, training configuration/artifacts, same-input traditional comparison, two ablations, new-lighting failure, resources, and commands. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%. The new packed-RAW full-training route has its own evidence above; real paired-data and device results remain unmeasured.

## 14.9 Project Transfer and Reading

Deliver a “Learning ISP Supervision and Generalization Card”: target source, RAW phase/range, registration, splits, training objective, two ablations, transfer, and complete preprocessing. P04 selects a module or loss problem; P03 saves fixed processing artifacts; CH17 checks consistency across the complete task. See [Source Card](../editorial/ch14-source-card.md) for original materials, read ranges, and actual runs.
