# Chapter 14: Learning-Based ISP and Neural Imaging

The same RAW image can be processed into RGB using fixed modules or fed into a learning model. A model may produce natural colors in familiar scenes but show color casts under a different light source. Possible causes include input normalization, Bayer phase, the supervision target, the training distribution, or the network itself. Checking the data contract before comparing architectures can turn “AI processing does a poor job” into a diagnosable problem. This chapter uses traditional modules as a reference and a small trainable mapping to illustrate learning, supervision, and generalization; model provenance and conclusions about real devices are verified separately.

**Learning objectives**

1. Record the RAW layout, black and white levels, target color space, registration, and processing provenance.
2. Split the data by scene into training/validation/test sets, train the teaching model, and compare it with a traditional baseline using the same input.
3. Complete two independent ablations and a test under new illumination, and explain the boundaries of color, detail, and on-device resources.

Theory: 15/20/15/15/15/10 minutes, 90 minutes total; L14 takes about 6 hours and can be split across two sessions. In undergraduate week 12, allocate 45 minutes each to introductory material from this chapter and Chapter 13; graduate students complete the training. The core L14 program (Python standard library only) trains an output head on fixed nonlinear features and compares three variants. It does not claim to train the entire network or reproduce a paper.

Prerequisites: Chapter 2 RAW, Chapter 3 ISP, Chapter 6 color, Chapter 7 grouped evaluation and Chapter 13 gradients. Allow 60–90 minutes reading and six hours core L14; full packed-RAW training adds three hours in two sessions. The core L14 route fits a fixed-feature head; the L14-RAW route trains both layers from packed RAW and is a separate assignment, not the T15 scalar SR model from Chapter 13.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_14/`](../companion/chapter_14/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_14)) — core modules [`learning.py`](../companion/chapter_14/learning.py); lab runner [`run_lab_l14.py`](../companion/chapter_14/run_lab_l14.py); device capture and analysis [`analyze_ch14.py`](../companion/chapter_14/analyze_ch14.py) and [`capture_ch14.py`](../companion/chapter_14/capture_ch14.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch14_kodiak/`](../data/captures/ch14_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 14 real-device report](../data/captures/ch14_kodiak/CH14_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 14 dataset folder (`ch14_kodiak`)](https://drive.google.com/drive/folders/1MwoQO4gOMZB5XXuT7jkYF4hpxrF__0JG) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 14.1 Traditional ISP and Learned Mappings

### 14.1.1 Modules and Signal Domains

Chapter 3 explains black-level subtraction, demosaicing, white balance, color transformation, and output encoding one by one. Each step has an input layout, numerical range, and parameters. Learning-based methods also require this information; calling an input RAW does not exempt it from specifying black and white levels or justify accepting any arbitrary layout. Some models actually take a preprocessed four-channel floating-point array as input, not raw sensor bytes.

**Worked example 14-1: Where does the learning target lie?** One model outputs linear RGB [0.1, 0.2, 0.3]; another outputs encoded RGB with the same three numbers, but the color meanings differ. A zero difference between them does not prove they match. First establish the white point, color space, encoding, and display; if conversion is needed, record the conversion algorithm rather than relying on display software to handle it automatically.

### 14.1.2 End-to-End Processing and Partial Replacement

An end-to-end approach can learn multiple processing stages from a specified RAW representation; partial replacement can retain interpretable black-level subtraction and color processing while assigning denoising or demosaicing residuals to a model. Both are research options, and their capabilities must be supported by training and testing. In a hybrid of modules, label the domains on the arrows to avoid repeated black-level subtraction, repeated white balance, or adding residuals in the wrong domain.

L14 first applies fixed demosaicing and normalization using known teaching exposure/illumination to obtain linear RGB, then predicts residuals from local nonlinear features. The original input is still simulated Bayer RAW, but the neural module does not learn the entire ISP directly. This clearly defined boundary makes the data and ablations easy to audit, and also shows why it cannot substitute for performance evidence from a general end-to-end model. Figure 14-1 shows where traditional and learned modules sit in the pipeline.

![Where learning enters the pipeline](../figures-en/ch14/pipelines.svg)

*Figure 14-1: Where learning enters the pipeline. Top: a traditional ISP with fixed stages. Middle: a hybrid that keeps a fixed base B and learns a residual from features φ. Bottom: an end-to-end neural ISP that learns color and tone directly from packed RAW.*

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

**Reasoning and transfer.** For even-origin RGGB, packed channel k=2r+c reads raw[2j+r, 2i+c]:00R, 01G, 10G, 11B. A 4×4 raw grid packs to 2×2×4, while outputs have four RGB triplets per cell. Transfer: shift origin right and reject GRBG unless a declared conversion/model exists. Figure 14-2 illustrates the RAW value-range and Bayer-phase checks.

![The RAW input contract](../figures-en/ch14/raw-contract.svg)

*Figure 14-2: The RAW input contract. The Bayer mosaic is black-subtracted, normalized as (v − b)/(w − b), and packed into a half-resolution four-channel tensor whose channel order [R, G1, G2, B] must stay fixed from training to deployment.*

### 14.2.2 Black and White Levels

Teaching normalization first subtracts the black level, then divides by the effective span (Equation (14-1)):

$$
u=\frac{p-b}{w-b},\qquad w>b.\tag{14-1}
$$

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

$$
\hat t(p)=B(u)(p)+W^{\mathsf T}\phi(B(u),p).\tag{14-2}
$$

B is the fixed traditional processing, p is the output coordinate, and t is the target. φ contains local nonlinear features; the fixed features are not learned, and W has 45 trainable coefficients in total.

**Worked example 14-6: Residual domain.** Add the linear residual [0.01, −0.02, 0] to the baseline RGB [0.2, 0.4, 0.6] to obtain [0.21, 0.38, 0.6]. If the residual was trained in the encoded domain, it cannot be added directly to the linear baseline.

### 14.3.2 Pixel Loss and Edge Term

The baseline uses the sum of squared target residuals plus ridge regularization. The edge term constrains differences between neighboring output residuals; it does not directly guarantee perceptual edges or color accuracy (Equation (14-3)):

$$
J(W)=\sum_p\|r_p-W^{\mathsf T}\phi_p\|^2+\eta\sum_{p,q}\|(r_q-r_p)-W^{\mathsf T}(\phi_q-\phi_p)\|^2+\lambda\|W\|^2.\tag{14-3}
$$

r=t−B, and p/q are horizontally adjacent interior points; η=0.2, λ=0.01. Multiplying both features and target differences by the square root of η and treating them as additional samples allows training to continue with the normal equations. Defining the direction and boundaries makes this more reproducible than merely writing “edge loss”; vertical differences are not included in this experiment, a known limitation.

**Worked example 14-7: Single-pixel error.** Target [0.2, 0.4, 0.6], prediction [0.3, 0.4, 0.5], three-channel MAE is 1/15, and MSE is 1/150; the sum of squared channel errors 0.02 must not be called the mean error. Changing the domain or MAX also changes the evaluation, so these must be fixed first.

**Reasoning and transfer.** Absolute differences 0.1, 0, 0.1 sum to 0.2; mean 0.2/3 = 1/15. Squared differences sum to 0.02; mean 0.02/3 = 1/150. Transfer: for a scalar hidden tanh feature with x = 1, w = 0, v = 0.2, target = 0.1, compute gradient −0.04 and verify it numerically; matrix gradients must divide by all output elements.

### 14.3.3 Range, Clipping, and Color

The network output may be negative or exceed 1. For L14 numerical metrics, retain the full output and record the number of out-of-range channels; clip to 0–1 only when directly quantizing for PNG. If deployment requires clipping, evaluate the clipped pipeline as an explicit step; do not hide it in the display function.

**Worked example 14-8: Mean bias is not ground-truth color difference.** The mean RGB errors by channel are [0.01, 0, −0.02], indicating systematic bias in the specified linear domain; this is not a standard color difference or an illumination angle. Positive and negative errors can also cancel, producing a small mean despite large local errors, so interpret it together with MSE, regional maps, and validity.

### 14.3.4 Boundaries of Architecture and Budget

Multilayer convolutions, residual connections, attention, and hybrid modules are starting points for research and require the original methods and protocols. DeepISP [1] and Learning to See in the Dark [2] provide different backgrounds in end-to-end or RAW learning; this chapter checks only their abstracts and tasks, and does not copy their networks, data, or reported paper results. The fixed-feature head has the advantage of visible training steps, but its limitations are its expressive capacity and small data scale.

Few model parameters do not imply low memory use for the complete system. Fixed demosaicing, local features, inputs and outputs, and temporary objects all require space; actual Python list memory cannot be inferred from a float32 array. Before converting for an on-device backend, first freeze the entire B and φ processing pipeline, rather than deploying only W and claiming that the task is equivalent. Figure 14-3 shows the residual formulation and the loss.

![Residual model and training objective](../figures-en/ch14/model-loss.svg)

*Figure 14-3: Residual model and training objective. The prediction is the fixed baseline B plus a learned residual Wᵀφ; training minimizes pixel MSE plus a horizontal edge term (η = 0.2) and ridge regularization (λ = 0.01).*

The descriptions that follow refer to the core L14 route, with its fixed-feature hybrid and closed-form solver. The L14-RAW route, described afterward, trains both matrices from packed RAW, selects by validation and uses fixed teacher-ISP targets. Keep their data, model, target and optimizer records separate.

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

When the light source, sensor, or color target changes, first check the data contract; do not, after seeing a failure, move the test illumination into calibration and then call the result independent generalization. If adaptation is needed, establish a new development/testing protocol and state that additional information was introduced, but do not mix it with the original frozen result. Figure 14-4 shows the scene splits and model variants.

![Scene-level data splits](../figures-en/ch14/splits.svg)

*Figure 14-4: Scene-level data splits. Training, validation, and held-out test groups are separated by original scene before any patches or augmentations are cut, so no test content leaks into training; the test split is read only once, after the model is frozen.*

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

Retaining black-level subtraction, color, and layout while using local learning for the residual is an auditable hybrid approach. Each time a module is replaced, the training domain still needs to be checked: a model trained on WB-processed RGB must not be given un-WB-processed RGB at deployment. Adding a traditional module may improve controllability, but does not automatically guarantee generalization. Figure 14-5 marks the boundaries of transfer and deployment claims.

![Boundaries of transfer](../figures-en/ch14/transfer.svg)

*Figure 14-5: Boundaries of transfer. Each step away from the training conditions (new illumination, a new sensor or CFA, on-device deployment) needs its own evidence, and test illumination must never leak into calibration.*

### 14.6.2 Adaptation Requires Additional Evidence

Domain adaptation, self-supervision, or limited calibration are research questions; state which target-domain observations were used. Keep adaptation data separate from the final test, and give the baseline reasonable available information as well; do not let the candidate use ground truth from the target camera while the baseline uses only unknown illumination and then call the comparison fair.

Cross-sensor work requires information about layout, response, noise, saturation, and target colors. This experiment has only one simulated RGGB sensor, so it supports no real cross-sensor conclusions. Merely changing the sensor name in the configuration does not constitute a new-domain experiment; both the source of model-generation parameters and actual data acquisition should be documented.

### 14.6.3 Preserve the Complete Task On Device

The RAW input, traditional B, features φ, output head, and display together form the application task. When Chapter 17 performs conversion/quantization, first compare outputs of the entire path on fixed inputs, then quantize an individual module; counting only matrix multiplication while omitting RAW reading, demosaicing, and feature generation overstates the benefit.

List layer outputs, temporary buffers, weights, and copies separately; PC execution supports only numerical checks and teaching reruns. The actual device backend, operator support, SDK version, and sustained runtime must be measured separately. Small training weights do not mean that a camera’s full-resolution pipeline can run in real time.
**Worked example 14-13: Device example—hybrid ISP division of labor and full-resolution memory on Pixel 11 Pro XL (`kodiak`).** Mobile imaging platforms pair a fixed hardware ISP (e.g., Spectra ISP on Snapdragon 8 Gen 3 or Tensor ISP on Pixel) with an NPU accelerator for learned residual or packed-RAW modules. Consider the exact full-resolution sensor dimensions of **Google Pixel 11 Pro XL (`kodiak`, Camera 0: `4080×3064 = 12,501,120` pixels, `12.50 MP`)** alongside the textbook `12 MP` (`12×10⁶`) hand calculation:
- **Weights vs. full-resolution activation payload:** The `45` trainable weights of Lab L14's hybrid residual head occupy just **`180 B`** (`101` total fixed+trainable weights = `404 B`), and even the `1,188`-parameter full packed-RAW MLP (`W1 [37×24]`, `W2 [25×12]`) occupies only **`4.75 KB`**. By contrast, a single full-resolution 3-channel float32 output tensor occupies **`144.0 MB`** at `12 MP` (`12×10⁶×3×4 B`) and **`150.0 MB`** on `kodiak` (`12.50M×3×4 B`) — **`833,000×` larger** than the hybrid weights!
- **Classroom prompt:** If the residual head is replaced by a `3×3` convolution producing `64` output channels, the full-resolution float32 activation tensor jumps `21.3×` to **`3,200.3 MB` (`3.20 GB`)** on `kodiak` (`3,072 MB` at `12 MP`), proving why full-resolution mobile neural ISPs must rely on tiling, INT8/FP16 quantization, or half-resolution packed-RAW processing (see Chapters 15–17).

### 14.6.4 Real-Device Empirical Study: Google Pixel 11 Pro XL (`kodiak`)

**In plain terms.** A ladder of noisy exposures and a clean averaged reference test learned ISPs on held-out patches. On the noisiest input, the hybrid and packed-RAW models all improve on the traditional pipeline, and the full packed-RAW model gains about 9 dB. Breaking the RAW contract, by using the wrong Bayer phase, skipping black-level subtraction, or leaving out illumination metadata, costs far more than any difference between models. Freezing the first layer instead of training it makes the model much worse.

To validate Chapter 14's RAW contract, hybrid vs. full packed-RAW learning, two independent ablations, contract-failure diagnostics, and target-domain caveats on real sensor data using 100% public Android Camera2 APIs, we captured a pixel-aligned 12-frame stationary exposure ladder (`14A_primary`) on **Google Pixel 11 Pro XL (`kodiak`, Camera 0, `4080×3064` 12-bit `GBRG` RAW, `row_stride = 8192 B`, `bl = 255.82`, `wl = 4095`, effective span `3839.2`, locked focus `2.461 D`, locked `WB = [1.907, 1.0, 1.965]`, `0.0%` saturated pixels)**:
- **Clean linear target (`14A_clean_ref`):** `4×` averaged `ISO 50 / 32.75 ms` RAW frames demosaiced with `GBRG` bilinear + Camera2 WB gains (and its corresponding hardware ISP JPEG with `NR=2, Edge=2` as the Phone Teacher ISP reference).
- **Real noisy inputs (verified linear within `2.1%` of metadata EV ratios):** `ISO 400` at `1.0×` (`4.08 ms`), held-out `0.7×` (`2.86 ms`), and `0.4×` (`1.62 ms`), plus high-noise **`ISO 3200 / 0.51 ms`** (`64×` shorter integration).

Splitting strictly into **6 non-overlapping training ROIs**, **2 validation ROIs**, and **4 sealed held-out `256×256` test ROIs** (`color_patches`, `neutral_gray`, `checker_edges`, `woven_fabric`) yields (Table 14-1):

*Table 14-1: Held-out PSNR on four sealed `kodiak` 12-bit RAW test ROIs: traditional ISP `B(u)` versus Hybrid-45 variants and Packed-RAW models (Lin-37, MLP-1188, frozen-`W1`).*

| Eval Shot | Held-Out Test ROI | Trad. `B(u)` (dB) | Hybrid-45 Base (dB) | Hybrid `η=0` (dB) | Hybrid No-Aug (dB) | Packed Lin-37 (dB) | Packed MLP-1188 (dB) | Packed Frozen-`W1` (dB) |
|---|---|---|---|---|---|---|---|---|
| `0.7× ISO 400` (`2.86 ms`) | Color patches | `33.14` | `36.73` | `36.87` | `38.05` | **`38.57`** | `36.94` | `35.15` |
| `0.7× ISO 400` (`2.86 ms`) | Neutral gray | `33.63` | `38.54` | `38.54` | `38.98` | `39.83` | **`41.17`** | `35.81` |
| `0.7× ISO 400` (`2.86 ms`) | Checkerboard edges | `31.33` | `36.73` | `36.74` | `36.36` | `37.95` | **`39.79`** | `33.14` |
| `0.7× ISO 400` (`2.86 ms`) | Woven fabric | `36.06` | `40.97` | `41.07` | `40.78` | `42.71` | **`43.29`** | `38.17` |
| `ISO 3200` (`0.51 ms`) | Color patches | `25.65` | `31.81` | `31.82` | `30.32` | `33.71` | **`34.33`** | `27.91` |
| `ISO 3200` (`0.51 ms`) | Neutral gray | `26.19` | `32.56` | `32.53` | `30.98` | `34.30` | **`35.62`** | `28.63` |
| `ISO 3200` (`0.51 ms`) | Checkerboard edges | `24.23` | `30.73` | `30.69` | `28.68` | `32.37` | **`34.04`** | `26.52` |
| `ISO 3200` (`0.51 ms`) | Woven fabric | `27.94` | `33.94` | `33.94` | `32.66` | `35.79` | **`36.07`** | `30.36` |

![Real-device Learning-Based ISP evaluation on Google Pixel 11 Pro XL (kodiak, 12-bit GBRG RAW)](../figures-en/ch14/ch14_real_kodiak_isp_models_and_ablations.png)

*Figure 14-6: Real-device Learning-Based ISP evaluation on Google Pixel 11 Pro XL (`kodiak`, 12-bit `GBRG` RAW). (a) On real `ISO 3200 / 0.51 ms` noisy RAW, Hybrid-45 adds `+6.3 dB` over Traditional `B(u)`, Packed Lin-37 adds `+8.0 dB`, and Full Packed-RAW MLP-1188 adds **`+9.0 dB` mean (`+9.8 dB` on sharp checkerboard edges)** while Frozen-`W1` collapses by `−6.7 dB`. (b) `L14-RAW` validation curve selecting epoch `58` (`||ΔW1|| = 3.47`, `5.0×` lower validation MSE than Frozen-`W1`). (c) Two independent Hybrid-45 ablations (Sec. 14.5.2 & Worked Ex. 14-11): dropping exposure augmentation (`1.0×`-only training) loses `−1.3 to −2.0 dB` on `ISO 3200`, while dropping the horizontal edge term (`η = 0`) remains neutral (`±0.04 dB`, retained honestly). (d) Real `ISO 3200` checkerboard edge crops in common sRGB display showing dramatic chroma-noise removal and crisp edge recovery.*

![RAW contract diagnostics, cross-illumination transfer, teacher-target domain audit, and full-resolution memory on Pixel 11 Pro XL (kodiak)](../figures-en/ch14/ch14_contract_failures_illum_and_memory.png)

*Figure 14-7: RAW contract diagnostics, cross-illumination transfer, teacher-target domain audit, and full-resolution memory on Pixel 11 Pro XL (`kodiak`). (a–b) On held-out `color_patches`, violating the RAW contract breaks Packed MLP-1188 far more severely than any architectural difference: missing `[1.6, 0.8, 0.6]` illuminant metadata drops PSNR from `36.94 → 16.80 dB` (warm cast, Worked Ex. 14-12), a `+1 px` Bayer phase shift (`GBRG → BGGR`) drops PSNR to `15.19 dB` (magenta cast, Worked Ex. 14-3), and omitting black-level subtraction (`b = 0` vs. `255.82`) collapses PSNR to `7.52 dB` (bright haze, Worked Ex. 14-4). (c) Comparing clean linear RAW against standard sRGB and Pixel's Teacher ISP JPEG across the 6 neutral gray steps proves two real-device caveats (Sec. 14.1.1 & 14.1.3): raw sensor data lacks lens-shading correction (corner falloff on `white`), whereas Pixel's Teacher JPEG applies LSC plus a strong S-curve tone map. (d) Full-resolution `12.50 MP` activation tensors (`150 MB` 3-ch, `3,200 MB` 64-ch) dwarf model weight storage (`180 B` Hybrid-45, `4.75 KB` Packed MLP-1188) by `5–6` orders of magnitude (Worked Ex. 14-13).*

### 14.6.5 Conclusions and Further Questions

This chapter connects data representation, supervision, training, and ablation into a closed loop: first clarify what is being fit, then organize evidence by independent scenes, and finally locate failures. Larger networks can be studied further, but research should begin with a testable change rather than scaling up first and looking for an explanation afterward.

P04 can explore the optional edge target or exposure-augmentation question, and P03 reuses the complete model provenance and input contract; real phone data comes from Chapter 16 capabilities and metadata, and deployment from Chapter 17. Record synthetic results, real paired data, and device performance separately; do not use one to fill in for another if any is missing.

## Chapter Summary and Comprehension Check

A learned ISP replaces some or all traditional stages with a model trained on paired data, but it still depends on the RAW contract: active area, container, Bayer phase, black and white levels, and target color space. The supervision target (a teacher ISP, a long exposure, or another camera) defines what is learned, including that target's clipping and color decisions. Residual models built on an interpretable baseline keep the pipeline auditable. Splitting by scene before cutting patches, keeping validation and test roles separate, logging artifacts, and running single-factor ablations make an improvement attributable. Transfer to new illumination or a new sensor needs explicit evidence, and on device the complete task (input, baseline, model, and display) must fit the resource budget. The real-device experiments compare these choices on sealed held-out test ROIs.

After completing this chapter, answer the following without looking at the text:

1. What exactly is the model learning to reproduce, and what does the choice of target bring with it (clipping, color, sharpening)?
2. Why must data be split by scene before patches are cut, and what goes wrong if it is not?
3. Which two ablations would show where an improvement comes from, and what evidence is needed before claiming transfer to a new sensor?

## 14.7 Classroom Exercises and Homework

Classroom activities are interspersed throughout the 90-minute lecture; predict first, then check using a small array or a program. Table 14-2 lists the classroom activities.

*Table 14-2: Chapter 14 classroom activities interleaved with the 90-minute lecture (predict first, then check).*

| Activity | Section | Student activity | Observable output |
|---|---|---|---|
| E01 Data-domain review | 14.1, 14.2 | Add layout, range, and processing provenance for RAW and teacher RGB | Input/supervision contract |
| E02 Normalization and phase | 14.2 | Calculate black-level subtraction and normalization; draw the color arrangement after an odd crop | Numerical values and coordinate table |
| E03 Find data leakage | 14.4 | Group by scene, consecutive frames, and patches | train/validation/test lists |
| E04 Loss and display | 14.3, 14.5 | Calculate RGB error and correct a comparison using independently stretched images | Error calculation and same-display image |
| E05 Ablation and transfer | 14.5, 14.6 | Split a plan that changes three factors at once into independent experiments | Variable, prediction, and limitation cards |

Homework H01—H06 covers the core tasks, and H07—H08 is the research extension; graduate students must also provide ablations and evidence. Answer keys are provided to instructors separately. Table 14-3 lists the homework problems.

*Table 14-3: Chapter 14 homework problems (H01–H06 core; H07–H08 research extensions).*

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

Implement the RAW-learning interfaces in [`learning.py`](../companion/chapter_14/learning.py), and verify your results with the lab runner [`run_lab_l14.py`](../companion/chapter_14/run_lab_l14.py). Complete reference programs and checkpoint demonstrations are provided to instructors separately.

L14-RAW-V1 uses 24×24 uint16 codes, black 64/white 1023 and even-origin RGGB. Subtract black/divide 959, then divide each CFA sample by known public exposure and corresponding light factor; both methods receive the same metadata. Pack 12×12×4 in 00R/01G/10G/11B order. No demosaiced RGB enters the learned feature extractor. Each replicated 3×3 packed neighborhood gives 36 values plus bias 1. The target is the fixed Chapter 3 teaching ISP applied to noiseless quantized synthetic RAW, divided by the same light/exposure. It is teacher-processing supervision, with interpolation/quantization/clipping limitations, rather than physical RGB truth.

W1 is 37×24, h=tanh(XW1), W2 is 25×12 after hidden bias. The base repeats center R, mean of two greens and B for each phase; residual outputs 00RGB/01RGB/10RGB/11RGB assemble back to 24×24×3. All 1188 weight values train. MSE averages N×12 outputs; G=2(prediction−target)/(12N), dW2=FᵀG and dW1=Xᵀ[(G W2_without_biasᵀ)⊙(1−h²)]. The center base is fixed metadata-normalized observation, not a full teacher ISP or target.

Adam [3] uses 0.003 learning rate, 0.9/0.999 moments, bias correction, epsilon 1e−8, batch 288, max 160 epochs, patience 25 and improvement 1e−7. Original scene groups 1400–1411 train, 1500–1502 validate, 1600–1604 test; exposure variants stay together. Main training uses exposures 1 / 0.4; validation/test use 0.7. Select only by validation, preserve selected checkpoint/hash and curves. Two independent ablations freeze W1 or replace exposures (1, 0.4) with (1, 1), retaining group/patch counts and maximum budget. Actual stopping steps may differ.

Matched/new-light tests compare the same noisy RAW against interpretable Chapter 3 demosaicing, fitted 37-feature linear head and trainable model. Changed light[1.6, .8, .6] remains known metadata, so it does not demonstrate unknown-light adaptation. Deliberate GRBG-as-RGGB and black 0-as-black 64 tests retain wrong-contract failures; correctly labeled unsupported CFA is rejected by the model. A new phase needs an explicit conversion/model, not relabeling. Numerical evaluation uses unclipped linear RGB on fixed 2-pixel interior, records RGB bias/range, and uses a common sRGB encoding only for viewing.

The [Chapter 14 real-device report](../data/captures/ch14_kodiak/CH14_REPORT.md) records the measured model selection, ablations, input/code hashes, and resources. Submit both-layer finite differences, curves, checkpoint reload predictions within 1e−8, complete test rows, two ablations and one contract-failure diagnosis. Real RAW-v1 dark/flat crops have no paired RGB target; they cannot be used to invent this model's cross-device accuracy.

Measured selected epoch 122 gives validation MSE .00007689636 and feature change norm 2.78872. Mean matched test MSE is learned .00008260086, interpretable .00007599424 and fitted .00007853029; the full trainable model underperforms both baselines here. Under changed known light, learned .00012001899 is below interpretable .00012649557 but above fitted .00011429313. Wrong phase raises learned MSE to .02420513; wrong black level raises it to .00529056. These retained outcomes support diagnosis within five generated groups, not general superiority. Figure 14-8 plots the measured training and validation curves.

![L14-RAW locally measured training and validation curves; selection precedes test evaluation](../models/l14-raw/learning-curve.png)

*Figure 14-8: L14-RAW locally measured training and validation curves; selection precedes test evaluation. Lower training loss does not imply better test performance than the interpretable ISP.*

## 14.8 Lab L14: Residual Models, Packed-RAW Training, Ablations, and Contract Audits

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 14:
- [`learning.py`](../companion/chapter_14/learning.py) — explicit NumPy backpropagation and Adam optimization baseline, paired with [`isp.py`](../companion/chapter_03/isp.py) (interpretable baseline ISP) and [`raw_data.py`](../companion/chapter_02/raw_data.py) (16-bit CFA RAW parsing).
- [`capture_ch14.py`](../companion/chapter_14/capture_ch14.py) — live Android Camera2 paired `4080×3064` 12-bit `GBRG` RAW + Teacher JPEG exposure ladder harness (`14A_primary`: `4× ISO 50` clean ref + `ISO 400` `1.0×/0.7×/0.4×` + `ISO 3200`; optional `14B_new_illum`).
- [`analyze_ch14.py`](../companion/chapter_14/analyze_ch14.py) — full real-device Hybrid-45 (Eq. 14-2/14-3), Full Packed-RAW MLP-1188 (`L14-RAW`), independent ablations (`η=0`, `No-Exp-Aug`, `Frozen-W1`), contract-failure & cross-illumination audits, Teacher ISP tone audit, and Figure 14-6 / 14-7 generator.
- [`run_lab_l14.py`](../companion/chapter_14/run_lab_l14.py) — offline & real-device 8-check Lab L14 verification runner (executes directly on the lightweight repository CSVs/JSONs and compact `ch14_kodiak_compact.npz` crop pack without requiring the raw `.raw16` or `.jpg` binaries).

**Real-device dataset (`ch14_kodiak`, Google Pixel 11 Pro XL):** The complete 12-frame `4080×3064` 12-bit `GBRG` RAW + Teacher ISP JPEG archive (`ch14_kodiak_dataset.tar.gz`) plus summary CSVs, report, and figures is hosted on Google Drive: [Chapter 14 Dataset Folder (`ch14_kodiak`)](https://drive.google.com/drive/folders/1MwoQO4gOMZB5XXuT7jkYF4hpxrF__0JG). Lightweight CSVs, learning curves, JSON summaries, and `ch14_kodiak_compact.npz` are checked directly into `english/data/captures/ch14_kodiak/`.

Approximately 6 hours (can be split across two sessions): contract verification 40 min, baseline & hybrid fitting 50 min, packed-RAW MLP training 100 min, independent ablations 90 min, contract/illuminant transfer audit 50 min, report 30 min:

```sh
# 1. Optional live Android Camera2 paired RAW+JPEG capture (uses installed BookCamCapture APK)
PYTHONPATH=english python3 -m companion.chapter_14.capture_ch14 --take 14A

# 2. Deterministic T15 NumPy backprop baseline & Ch03 interpretable ISP contract
PYTHONPATH=english python3 -m companion.chapter_14.learning --output /tmp/ch14-learning
PYTHONPATH=english python3 -m companion.chapter_03.isp --output /tmp/ch14-isp

# 3. Full 8-check offline + real kodiak Lab L14 verification (runs without raw binaries)
PYTHONPATH=english python3 -m companion.chapter_14.run_lab_l14 --data-dir english/data/captures/ch14_kodiak
```

*(If you downloaded `ch14_kodiak_dataset.tar.gz` or ran live captures, regenerate all models, CSVs, reports, and Figures 14-6 / 14-7 via `PYTHONPATH=english python3 -m companion.chapter_14.analyze_ch14`.)* Table 14-4 summarizes the reproduction contract.

*Table 14-4: Reproduction contract for real-device `ch14_kodiak` and L14-RAW experiments.*

| Item | Frozen values and records |
|---|---|
| RAW contract | `Google Pixel 11 Pro XL` (`kodiak`), `4080×3064` (`12.50 MP`), `row_stride = 8192 B`, 12-bit `GBRG`, `bl = 255.82`, `wl = 4095` (`span = 3839.2`), `0.0%` saturated |
| Supervision target | `4×` averaged `ISO 50 / 32.75 ms` clean linear RGB (zero LSC/tone distortion); Phone Teacher ISP JPEG audited separately for LSC + S-curve domain shift |
| Traditional `B(u)` | Exact `GBRG` bilinear demosaicing + metadata exposure ratio + locked Camera2 `COLOR_CORRECTION_GAINS = [1.907, 1.0, 1.965]` |
| Hybrid-45 (`L14`) | `[RGB, 3×3 mean RGB, 8 fixed ReLU, 1]` (`56` fixed + `45` trainable = `101` weights); closed-form ridge (`λ = 0.01`) + horizontal edge term (`η = 0.2`) |
| Packed-RAW MLP (`L14-RAW`) | `2×2` packed `GBRG` (`3×3×4 + 1 = 37` inputs) → `W1 [37×24]` (`tanh`) → `W2 [25×12]` (`1,188` trainable weights), Adam (`lr = 0.003`), validation-only early stopping (`< 1e−8` finite-diff backprop check) |
| Splits & ablations | `6` disjoint train ROIs, `2` val ROIs, `4` sealed `256×256` test ROIs; independent ablations: `η = 0`, `No-Exp-Aug` (`1.0×`-only), and `Frozen-W1` (`||ΔW1|| = 0`) |
| Contract & transfer | Deliberate `+1 px` phase shift (`GBRG → BGGR`), `b = 0` black level, and `[1.6, 0.8, 0.6]` new illumination (with vs. without metadata) |
| Evaluation & memory | Unclipped linear RGB (`trim 2`), MSE/MAE/PSNR/RGB bias/OOR count; common sRGB encoding for display only; `12.50 MP` full-res payload (`150 MB` 3-ch vs. `3.20 GB` 64-ch) |

First verify the RAW layout, normalization, zero-saturation linear response, and finite-difference backpropagation (`< 1e−8`), then run both Hybrid-45 and Packed-RAW MLP-1188 along with their independent ablations. Clip only inside the common sRGB display function; compute all numerical metrics on unclipped linear arrays.

Submit a 3–4-page report documenting the RAW/target contract, disjoint scene splits, validation learning curves, same-input traditional vs. hybrid vs. packed-RAW comparison, all three ablations (`η = 0`, `No-Exp-Aug`, `Frozen-W1`), contract-failure and cross-illumination diagnosis cards, full-resolution memory accounting, and exact reproduction commands. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%.

## 14.9 Project Transfer and Reading

Deliver a “Learning ISP Supervision and Generalization Card”: target source, RAW phase/range, registration, splits, training objective, two ablations, transfer, and complete preprocessing. P04 selects a module or loss problem; P03 saves fixed processing artifacts; Chapter 17 checks consistency across the complete task.

## Key Terms

Table 14-5 lists the key terms and abbreviations introduced in this chapter.

*Table 14-5: Key terms and abbreviations in Chapter 14.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| ISP | Image signal processor / processing | Pipeline from RAW to a displayable image (Chapter 3) |
| Learned (neural) ISP | — | A model that replaces some or all ISP stages |
| Hybrid ISP | — | Interpretable stages kept, with a learned residual for selected tasks |
| Packed RAW | — | Bayer mosaic rearranged into four half-resolution color channels |
| Bayer phase | e.g., RGGB, GBRG | Which color the top-left pixel of the mosaic records; changes with cropping |
| Black / white level | — | Code values for zero signal and saturation; used for normalization (Equation (14-1)) |
| Teacher ISP | — | Fixed ISP whose output serves as the training target |
| Residual model | — | Learns a correction added to a baseline output |
| Scene-level split | — | Assigning whole scenes to training, validation, or test before cutting patches |
| Held-out test set | — | Data evaluated once, after the model is frozen |
| Ablation | — | Changing one factor (such as the edge term η) to measure its contribution |
| Domain shift | — | Difference between training and deployment conditions, such as illumination or sensor |

## References and Further Reading

1. E. Schwartz, R. Giryes, and A. M. Bronstein, "DeepISP: Toward Learning an End-to-End Image Processing Pipeline," *IEEE Transactions on Image Processing*, vol. 28, no. 2, 2019.
2. C. Chen, Q. Chen, J. Xu, and V. Koltun, "Learning to See in the Dark," *Proc. IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, 2018.
3. D. P. Kingma and J. Ba, "Adam: A Method for Stochastic Optimization," *International Conference on Learning Representations (ICLR)*, 2015.

See the [Companion Code Index](../companion/README.md), the [Chapter 14 Real-Device Learned-ISP Report](../data/captures/ch14_kodiak/CH14_REPORT.md), and the [Chapter 14 Google Drive Dataset Archive (`ch14_kodiak`)](https://drive.google.com/drive/folders/1MwoQO4gOMZB5XXuT7jkYF4hpxrF__0JG).
