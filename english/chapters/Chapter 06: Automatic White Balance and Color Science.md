# Chapter 06: Automatic White Balance and Color Science

How do red walls or mixed light affect the assumption that “the average color should be gray”? In a portrait by a window, indoor lighting and daylight from outside may illuminate the face at the same time; a red background may also occupy most of the image. If the controller interprets all the red in the image as reddish illumination, it may correct the red wall to gray; if it uses only a gray card by the window, the indoor area may still be color-cast. Chapter 3 has already applied the given white balance and color matrix. This chapter goes further to discuss where the parameters come from, which assumptions they rely on, and what conclusions can be supported when ground truth is insufficient.

**Learning objectives**

1. Distinguish illumination estimation, white balance gains, color matrices, white points, and encoding; explain the non-uniqueness of illumination and reflectance.
2. Apply the gray-world method or a given neutral-ROI method to linear input without estimated WB applied, and record the mask, means, gains, matrix, and range.
3. Evaluate illumination and color against explicit references, diagnose failures involving colorful scenes, mixed light, clipping, and temporal smoothing, and explain the limits when ground truth is unavailable.

Allow 60–90 minutes for reading, 90 minutes for discussion and about 2 hours for core Lab L06. Fitted calibration and temporal recovery add about 1 hour. Core scope is valid-mask estimation, stage ordering and a failure case; least-squares fitting, conditioning and temporal recovery are advanced. Prerequisites are white balance (WB), color correction matrices (CCMs), linear and encoded RGB, and basic means and matrix operations from Chapter 3, together with settings and timing from Chapter 5. The fundamentals use a synthetic diagonal model and fixed output; real spectral calibration, complete chromatic adaptation, trained networks, and proprietary AWB tuning are deferred.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_06/`](../companion/chapter_06/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_06)) — core modules [`awb.py`](../companion/chapter_06/awb.py), [`color.py`](../companion/chapter_06/color.py); lab runner [`run_lab_l06.py`](../companion/chapter_06/run_lab_l06.py); device capture and analysis [`analyze_ch06.py`](../companion/chapter_06/analyze_ch06.py) and [`capture_ch06.py`](../companion/chapter_06/capture_ch06.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch06_kodiak/`](../data/captures/ch06_kodiak/) — lightweight summaries, CSVs, and metadata from the Google Pixel 11 Pro XL (`kodiak`); read the [Chapter 6 real-device report](../data/captures/ch06_kodiak/CH06_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 6 dataset folder (`ch06_kodiak`)](https://drive.google.com/drive/folders/14UHNsM5exOYDPMOva4LhSkoBzTs5jygh) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 6.1 Illumination, Reflectance, and Sensor Response

### 6.1.1 Intuition for Spectra and Channel Integration

A channel reading does not directly measure “how much red light there is.” It is jointly affected by the light source’s energy at different wavelengths, the object’s reflectance, lens transmittance, and sensor response; exposure, offset, and saturation also alter the code value. An ideal linear-channel model is given by Equation (6-1):

$$
x_c=k\int E(\lambda)\rho(\lambda)S_c(\lambda)\,d\lambda\tag{6-1}
$$

k includes exposure and a common scale, E is the illumination spectrum, ρ is reflectance, and Sc is the channel response; the lens and other effects can be incorporated into the response convention. This integral establishes a conceptual relationship only; students are not expected to calculate it with a spectrometer. This chapter does not provide the actual response curves of a target phone.

Readings for the same object change under different illumination, and different objects also produce different readings under the same illumination. Three channels compress information from many wavelengths into three numbers, so a single set of three channel values cannot recover the complete spectrum. The transformations between RAW, sensor RGB, and standard RGB must also be made explicit; one cannot call all three “true color” without specifying the conditions.

The integral model can be explained using two beams of light at different wavelengths. If a channel is sensitive to both beams, it records the sum of their contributions; changing the light source distribution or changing the object reflectance can both change this sum. Even when the total energy remains unchanged, the channel ratios may change. Students should therefore distinguish the image observation “the illumination is reddish” from the physical explanation “which part of the spectrum has increased in energy.” Without response curves and a measurement basis, three-channel observations cannot determine the complete spectral change.

Metamerism further illustrates the limitations of coordinates. Two spectra may produce similar tristimulus values under a specified observer, yet yield different readings under another set of sensor responses. Here, this is used only to develop awareness of the issue; calculating matching spectra is not required. When comparing across cameras, first ask whether the images have been transformed to the same target representation and whether their responses and color processing are the same; having three channels in both does not by itself prove that their colors are aligned.

### 6.1.2 Diagonal Color Model and Its Conditions

The basic calculations use:

$$
x=e\odot\rho\tag{6-2}
$$

x is the three-channel linear sensor signal before white balance, e is the teaching illumination vector, ρ is the synthetic object signal, and ⊙ denotes element-wise multiplication. These are quantities specified by the generator; an arbitrary RGB triplet is not interpreted as the exact result of spectral integration.

**Worked example 6-1: Observation of a neutral sample.** Let ρ=(0.3, 0.3, 0.3), e=(1.6, 1, 0.7); this gives x=(0.48, 0.30, 0.21). If the sample is known to be neutral, the channel ratios provide the direction of e; the sample’s gray level and the common exposure scale remain entangled in the overall magnitude. Therefore, this chapter discusses direction and relative gains using green as the reference, without claiming to obtain the absolute light-source intensity.

Multiply channelwise: 1.6×0.3 = 0.48, 1×0.3 = 0.30, 0.7×0.3 = 0.21. Dividing by green gives direction (1.6, 1, 0.7). Transfer: if exposure doubles, which direction remains identifiable and which absolute scale changes?

The diagonal model ignores channel crosstalk, complex spectra, and interactions with reflectance. Even if a gray card can be corrected to neutral, that does not prove the model is accurate for all colored objects. The crosstalk extension in L06 deliberately violates the diagonal assumption and requires retaining color error; balancing a gray card must not be treated as completion of full calibration.

### 6.1.3 XYZ, Primaries, and White Points

CIE XYZ uses color-matching functions for a specified observer to establish tristimulus values, whereas sensor R, G, and B are defined by their own spectral responses. The publicly available 1931 2° dataset from CIE provides the corresponding color-matching functions and source [2]; this chapter reads the dataset description but does not perform full spectral integration or treat it directly as a phone response curve.

The primaries and white point of the target RGB define another set of coordinates. Chapter 3 uses a fixed teaching CCM to transform to a specified target linear representation, then encodes it as sRGB. The reference white point is part of this color representation and viewing condition; it is not the “brightest pixel in the image, ” nor is it automatically the complete spectrum of the brightest light on site.

**Worked example 6-2: Neutral does not mean the same numbers.** In linear target RGB, a neutral patch can be written as (0.2, 0.2, 0.2); in unbalanced sensor RGB, the same generated object is (0.32, 0.20, 0.14). The two describe different stages. Treating the latter directly as a colored object, or forcing any unequal channel values to be equal, ignores the effects of the light source and sensor.

### 6.1.4 Color Temperature and the Limits of Illumination Descriptions

Correlated color temperature (CCT) describes one aspect of illumination through its color relationship to a reference locus; it is not a complete spectrum or a unique set of WB gains. Two illuminants may have similar color temperatures yet differ in spectral shape and sensor response; mixed light cannot automatically be assigned a unique whole-image temperature either.

This chapter does not implement CCT inversion or a standard chromatic adaptation matrix. A corresponding model can be used in color experiments only after its specific definition, reference white point, and applicable conditions have actually been consulted. When a device returns a color temperature or mode label, first clarify whether it is an estimate, metadata, or an external measurement; a label cannot substitute for a true illumination reference.

## 6.2 Color Constancy and Identifiability

There may also be a gap between the white point, the illumination estimate, and the rendered image style. A creative intent may call for preserving the warmth of a sunset, and full neutralization may not suit the viewing task; a measurement task, however, may aim to minimize the influence of illumination as much as possible. Record separately the reference used for evaluation and the style used for display; do not let subjective preference rewrite illumination ground truth. Recovering the direction from a given neutral gray card can verify the mathematical model, whereas whether the rendered image is pleasing requires a separate, explicitly defined viewing task.

When discussing color temperature in class, students can first list the information it does not include: spectral details, sensor response, object reflectance, and spatial mixing. Then ask, “Does the same label require the same gains?” Without these conditions, the answer cannot be uniquely determined. An estimated color temperature in device metadata can help diagnose a state, but it comes from a different source than a reading from an external spectrometer; without corresponding calibration, one value should not be used to directly invalidate the other.

### 6.2.1 Different Interpretations of the Same Reading

**Worked example 6-3: Two explanations for the same input.** x=(0.2, 0.4, 0.2) may come from e=(1, 1, 1), ρ=(0.2, 0.4, 0.2), or from e=(0.5, 1, 0.5), ρ=(0.4, 0.4, 0.4). The first is a green object under neutral illumination; the second is a neutral object under greenish illumination. Both reflectance values are within the valid teaching range, and x alone cannot tell us which is correct.

More generally, any positive vector h can, within the permitted range, change e to e⊙h and ρ to ρ/h without changing the product. Estimation therefore requires additional information: a known neutral region, an assumption about average scene reflectance, a finite set of illuminants, or a training prior. An algorithm’s outputting a vector only indicates that some inference has been performed; it does not automatically mean that the decomposition is unique.

### 6.2.2 Neutrality, Scene Statistics, and Priors

The gray-world assumption posits that the average reflectance of a valid scene is approximately neutral across channels; a given neutral ROI, by contrast, uses a local label. The assumptions differ, so even the same input may produce different estimates. “A method performs better on average on this dataset” cannot be generalized into a conclusion that is independent of the scene.

A neutral label also has a source. A mask provided by the generator can serve as known information under synthetic conditions; in real scenes, the location of a gray card, consistency of the light source, reflections, and suitability of exposure all need to be checked. Automatic gray-card detection and a given gray-card ROI are different tasks; success on the latter cannot be used to prove that the former has been implemented.

Identifiability and estimation accuracy are different levels of the problem. With an additional gray-card label, the illumination direction in the model may be identifiable; however, sample noise, offset, and local illumination still introduce estimation error. More reliable samples from the same gray card can help reduce fluctuations, but cannot fix an incorrect label. Grading should first check whether the problem has sufficient conditions, then check the formulas, values, and valid samples; one should not accept an inference with an unspecified source of information merely because its final gains are close to the reference.

Algorithmic priors need not appear as explicit text. Training labels, a set of candidate illuminants, and normalization of the input color distribution can all constrain the permitted explanations. If graduate students use a learning-based method, they should list the training and validation cameras, illuminants, labels, and scene distributions, and explain where the model obtains the information that distinguishes the two explanations. Stable outputs on a validation set do not prove that the input decomposition is unique; stability is only evidence of behavior, and accuracy still requires an independent reference.

### 6.2.3 Object Color and Correction Targets

One goal of color constancy is to reduce the influence of illumination changes on the representation of object color while preserving color distinctions between objects. A red wall should remain red after proper correction; forcing the mean of every scene to gray may remove reflectance colors that should be preserved.

**Worked example 6-4: The trap of the red-wall mean.** Under reddish illumination, a red object has reflectance (0.6, 0.15, 0.15) and an observation of (0.96, 0.15, 0.105). If this object itself is treated as the gray-world average, the gain is (0.15625, 1, 1.42857), and all three channels after correction are approximately 0.15. The loss of the wall's red color is not evidence of correct illumination estimation; it is the result of an incorrect neutrality assumption.

Using μG/μR = 0.15/0.96 = 0.15625 erases the red object distinction. The correct illumination inverse gives red gain 0.625 instead. Transfer: duplicate the wall pixels and check why a more precise mean can remain biased.

Graduate students can construct counterexamples that keep the input unchanged while changing the valid ground-truth decomposition. Evaluation must first specify which decomposition serves as the task reference; without this information, reporting the assumptions and output changes is more accurate than claiming to “recover the true light source.”

**Classroom exercise E01: Two interpretations.** Review Worked example 6-3, then construct another pair of valid e and ρ. Identify which additional conditions can distinguish them and which merely change preferences without adding observations.

## 6.3 Gray World, White Points, and Region Selection

### 6.3.1 Linear Statistics Before White Balance

The input for estimation must be linear data to which the WB being estimated has not yet been applied. If gains are re-estimated from a result already corrected in the previous frame, the algorithm reads the product of the illumination and the old gains; repeatedly applying this without specifying the feedback relationship can cause overcorrection or oscillation.

Statistics also require a shared set of spatial samples. If R uses one set of pixels and B another, the ratio of their means also incorporates differences in object distribution. The basic L06 excludes any pixel that is too dark, near the upper limit, or originally saturated in any channel, using the same valid mask for all three channels; Gray World and neutral ROI differ only in whether a neutral label is additionally required.

Using a common mask for all three channels solves the sample correspondence problem; it does not automatically ensure that the average reflectance is neutral. Suppose a red patch is excluded because one channel happens to be saturated. Although the remaining pixels correspond exactly, the color composition has changed. The validity conditions for Gray World require checking both the mask and the content. The program should output the number of retained samples and their means, so readers can judge whether changes come from the original scene or the selection rule; providing only the final gains obscures this layer.

When comparing different methods, the valid mask can be fixed as input, and the neutral method can additionally intersect it with the neutral labels. The two methods therefore share the basic reliability conditions, but still use different sample counts and assumptions. The experiment report should list both sample counts and state that the neutral labels are additional information. One must not claim that the gray-card method uses less information simply because it uses fewer pixels; the labels themselves provide a constraint unavailable from the whole-image mean.

### 6.3.2 Gray-World Gains

Let the valid-sample means be μR, μG, and μB, and use green as the reference (Equation (6-3)):

$$
g=\left(\frac{\mu_G}{\mu_R},1,\frac{\mu_G}{\mu_B}\right),\qquad D=\mathrm{diag}(g_R,1,g_B)\tag{6-3}
$$

The denominator must be reliable and greater than the specified threshold. With no samples or a near-zero denominator, the output is invalid; do not use an enormous gain to pretend that estimation succeeded. Multiplying all gains by a common constant changes brightness but not the compensation direction; therefore, record the normalization, and use a consistent scale for color error as well.

**Worked example 6-5: Gray-World calculation by hand.** For means (0.2, 0.4, 0.25), g=(2, 1, 1.6). Applied to x=(0.1, 0.2, 0.05), this gives (0.2, 0.2, 0.08). Balancing the means does not mean that every pixel should become gray; the blue value of this pixel is still relatively small, which may be due to the object's color.

The ratios 0.4/0.2 and 0.4/0.25 yield 2 and 1.6. Applying them once gives (0.2, 0.2, 0.08). Transfer: what happens if these ratios are estimated from an image already carrying the previous gains?

The basic green normalization allows some gains to be less than 1. This is a relative scale for teaching and does not guarantee that every device accepts the request; if a device lower bound must be accommodated, scale all gains up together and record the brightness scale and exposure cost again. Do not simply clip gains below 1 and then claim equivalence to the original algorithm.

### 6.3.3 White-Point Estimation from a Given Neutral ROI

The given-neutral-ROI method computes the same mean ratios over valid neutral samples. If the region is truly neutral, under the same illumination, and unclipped, it can recover the illumination direction in this model. The brightest point, however, may be a colored reflection, specular highlight, or saturated pixel, and cannot be assumed to be a neutral white point.

**Worked example 6-6: Local evidence from the same input.** In Worked example 6-1, the gray-card mean (0.48, 0.30, 0.21) gives g=(0.625, 1, 1.42857), and correcting the observation yields (0.30, 0.30, 0.30). Applying the same gain to the red object approximately recovers (0.60, 0.15, 0.15). This success depends on the given gray-card label and shared illumination; it cannot be generalized to arbitrary highlights.

The known neutral label supplies information absent from the wall mean. Multiplying (0.96, 0.15, 0.105) by (0.625, 1, 10/7) gives (0.6, 0.15, 0.15). Transfer: move the gray card to another illuminant and state which shared-light assumption fails.

Before computing statistics, one can indicate whether enough neutral samples are present; if not, report failure or use another assumption. The local extension L06 has no gray card in the right half of the red-wall scene, so it retains `NO_VALID_REGION` rather than deleting this input. When a method lacks required information, it should be shown as incomplete, not quietly disappear from the results table.

The gray card's location also has spatial significance. If the card is near the subject but under a different light, it accurately describes its own illumination, but not necessarily the subject's. If the card's edges are affected by mixed lighting, reflections, or occlusion, a common mask may still retain incorrect colors. For real photographs, first inspect the spatial distribution within the card, then compare it with another neutral object near the subject; without such a reference, illumination consistency should be listed as an assumption. In the basic synthetic experiment, this condition is written into the generator rather than presented as an automatically detected result.

If a white-point method is changed to select the brightest pixel, the brightness ranking and tie-breaking rules must also be defined. Selecting the maximum in each channel separately yields a triplet that may not belong to any single pixel; selecting one brightest pixel may instead pick a colored highlight. Neither is the neutral-region method specified in this chapter. In comparisons, use distinct names and input contracts, retain candidate pixel locations, and test the method's assumptions using known colored highlights.

### 6.3.4 Dark Regions, Saturation, and Valid Samples

Black-level errors in dark regions change ratios, and near-zero denominators amplify small errors; saturation, in turn, corrupts the original channel ratios. Adding the same offset to all three channels does not preserve the ratios, even though the added values are identical. The offset handling in Chapter 2 and range recording in Chapter 3 therefore remain part of the AWB contract.

**Worked example 6-7: An offset changes the ratio.** The green-normalized gain for the true neutral observation (0.20, 0.10, 0.05) is (0.5, 1, 2); with residual offset 0.05, it is read as (0.25, 0.15, 0.10), yielding (0.6, 1, 1.5). A common offset is not a common multiplication, so the corrected result retains color error.

Excluding saturated points avoids directly using distorted ratios, but it can also change the assumption about the scene's average reflectance. If most red objects are excluded because R is saturated, the remaining average may no longer be neutral. The saturated input in L06 preserves this counterexample: the neutral ROI can estimate the correct illumination direction, but clipped colored pixels still cannot be fully recovered.

**Classroom exercise E02: Gains and pixels.** Complete Worked example 6-5 and specify the domain and scale.

**Classroom exercise E03: Red wall and gray card.** Compare the gains in Worked example 6-4 and 6-6, and explain why the red object should retain its color and which conditions make the local label unreliable.

## 6.4 Gains, CCM, Linear RGB, and Encoding

### 6.4.1 From Illumination Estimation to Gain Application

Estimation determines D; application applies it at a specified stage. The basic input is an already reconstructed linear three-channel image, and this chapter multiplies by the gains in that domain for ease of verification. The sampled channels and the two green positions for real Bayer gains, however, require device-interface documentation; the three-channel array in this chapter must not be treated directly as a driver layout.

With green as the reference, the teaching illumination direction inferred from the gains is (1/gR, 1, 1/gB). Do not calculate an angle between the gain vector and e directly: gains compensate for illumination, and their direction is generally different from the illumination direction. If a common brightness gain is included, first align the scales, then evaluate the direction.

The estimated gains and the gains actually applied should be saved separately. If device constraints, quantization, or subsequent brightness normalization changes the values, the final color cannot be attributed solely to the estimator. The basic program allows continuous relative gains and fixes the common scale, making the theoretical result directly verifiable. For transfer, one can add a separate experiment on application constraints: first keep the estimate unchanged, then compare the target linear values before and after applying the constraints. This measures the effect of application rather than a mixture of effects from re-estimation.

The two green sampling channels also involve spatial position and processing order. The mean green value in a three-channel reconstructed image does not contain all the original sampling-layout information. If a device request provides four-channel gains, students must first check what each field means rather than assume that writing the green value twice completes RAW pipeline verification. Public-source information about the object structure explains the interface's meaning; practical use also requires evidence from the result and image stage.

### 6.4.2 Fixed CCM and Target Colors

Keep the column-vector order of Chapter 3:

$$
z=MDx\tag{6-4}
$$

The three rows of M are (1.1, −0.1, 0), (−0.05, 1.1, −0.05), and (−0, −0.1, 1.1), respectively. In the main AWB comparison, only the method for estimating D changes; M, tone, and encoding are fixed. The separate calibration extension fits M and freezes that fitted matrix before evaluation. M for a real sensor requires calibration; the teaching matrix cannot be transferred directly.

**Worked example 6-8: The matrix after gain application.** The corrected value in Worked example 6-5 is (0.2, 0.2, 0.08); multiplying by M gives (0.2, 0.206, 0.068). This is the result in the target linear domain, unclipped. WB balances the specified statistics, while the matrix changes the channel combination; these two effects cannot be combined under a single label such as “color adjustment.”

Row products are 0.22−0.02 = 0.20, −0.01+0.22−0.004 = 0.206 and −0.02+0.088 = 0.068. A row-batch implementation uses x@M.T. Transfer: which asymmetric test catches a transposed matrix while a neutral patch might not?

The same gain with different matrices may produce different target colors, and M and D generally cannot be interchanged. If a method changes both WB and CCM, it is no longer an ablation comparing only statistical methods. Reports should save parameters and values at each stage to locate the first difference, rather than judging only the final result as warm or cool.

### Fitting a CCM without fitting the evaluation target

Let X contain n linear, WB-corrected camera patches as rows, shape n×3, and Y contain paired target linear RGB under the same reference white. For column-vector convention z = Mx, row batches satisfy Y ≈ XMᵀ. Minimize the squared residual sum ||XMᵀ−Y||². Setting its derivative to zero gives XᵀXMᵀ = XᵀY; solve for Mᵀ, then transpose. With ridge λ, solve (XᵀX+λI)Mᵀ = XᵀY. λ is a declared regularizer, not a device calibration parameter.

For an illustrative hand fit, use rows X = [(0.2, 0, 0), (0, 0.2, 0), (0, 0, 0.2)] and targets Y = [(0.22, −0.01, 0), (−0.02, 0.22, −0.02), (0, −0.01, 0.22)]. XᵀX = 0.04I, so solving gives the fixed M above exactly. Negative target components are retained in the linear calculation; this constructed basis is not a measured color chart. Held-out x = (0.2, 0.2, 0.08) gives (0.2, 0.206, 0.068). It is excluded from fitting.

Three repeated gray patches have rank one: they can constrain neutral behavior but cannot identify nine matrix entries. Report rank, singular values or condition number, training residual and held-out residual. Ridge can reduce instability but cannot supply missing color evidence. Even a full-rank exact synthetic fit verifies only its declared linear model. The [`color.py`](../companion/chapter_06/color.py) calibration module uses 24 fitting and 12 separately generated held-out patches, with changed illumination and encoded-domain fitting as transfer cases, paired in Section 6.6.5 with a real cross-sensor CCM comparison between `Pixel 11 Pro XL` (`kodiak`) and `Qualcomm p26` (`vienna`).

### 6.4.3 White Points, Chromatic Adaptation, and Model Scope

Diagonal gains are the minimal compensation model used in this chapter. Standard chromatic adaptation transforms involve a selected color space, source white, target white, and a specific method; the two processes cannot be treated as identical merely because both involve multiplying three channels. Real color accuracy is also affected by the response, spectrum, and target mapping.

In this chapter, the reference for fixed M is Mρ, with eG=1, so that the scale after ideal compensation matches the reference. If eG is changed to another value, a common amplitude remains after green normalization, requiring a separate definition of brightness matching; one cannot attribute the entire scale error to an AWB color-direction error.

The row sums of a matrix need not be one in all real systems; the teaching M in this chapter has row sums of one, so that an equal-channel neutral vector remains neutral at the same scale. This hand-computable property helps understanding, but it cannot be used to judge any arbitrary calibration matrix as correct. Real color mapping requires a target, response, and fitting data. The main AWB comparison keeps M fixed; the separate fit below supplies the data and target needed to assess a matrix. A few matrix properties do not establish complete color calibration.

Negative channels after the matrix should not immediately be treated as a programming error. Channel mixing can produce values outside the target representation's range, and display must constrain them according to the specified convention; clipping before evaluation changes the error. Save the linear output, out-of-range labels, and a display copy to locate whether differences occur in WB, CCM, or display. If only an eight-bit image is saved, rounding and range constraints discard some diagnostic information, making it impossible to recompute the original linear error precisely.

### 6.4.4 Tone, Clipping, and Consistent Display

Negative or out-of-range values after the matrix are recorded separately; display then applies fixed-range clipping, sRGB encoding, and rounding. Illumination angle is computed in parameter space, color MAE in the target linear domain before output clipping, and the PPM is merely a viewing copy of the same mapping. Figure 6-1 shows how estimation is kept separate from application.

```mermaid
flowchart LR
    X["Unbalanced linear RGB and common mask"] --> S["Gray-world / specified neutral ROI"]
    S --> D["Relative gains D and validity"]
    X --> W["Apply fixed-stage WB"]
    D --> W
    W --> M["Fixed CCM"]
    M --> E["Target linear-color evaluation"]
    M --> C["Uniform clipping, encoding, and display"]
    R["Independently generated reference Mρ"] -.-> E
```

*Figure 6-1: Estimation and application are separated; the reference is not recomputed based on the estimate.*

**Classroom exercise E04: Matrix and range.** Work through Worked example 6-8 by hand, specifying column vectors, gains, and matrix sources; if an output channel exceeds 1, explain linear evaluation and display processing separately.

## 6.5 Mixed lighting, saturation, and color bias

### 6.5.1 Assumption mismatch in colorful scenes

When a red wall occupies most of the image, the whole-image mean mixes object color with illumination. In L06, compare scenes containing many neutral regions with red-wall scenes under the same illumination; only the object distribution differs. This tests the gray-world assumption rather than changing exposure, sensor, and light source at the same time.

**Worked example 6-9: More samples do not necessarily correct bias.** If the red object in Worked example 6-4 is repeatedly duplicated, the mean remains (0.96, 0.15, 0.105), and the incorrect gain also remains unchanged. Increasing the sample count may reduce random variation, but cannot correct a mismatch in the scene prior. Reporting a high sample count does not prove that the ground truth is sufficient.

A specified gray card can provide additional information, but if it is under a different light source, local success still cannot guarantee success across the whole image. When checking color references, retaining their association with regional light sources is more informative than looking only at channel balance.

For the red-wall counterexample, keep the light source unchanged and replace the neutral-rich scene with one dominated by red objects. This connects gray-world failure to the reflectance distribution, rather than changing illumination at the same time. Then process the same input using the specified-gray-card method to show the value of the additional label. If both methods fail, first check the validity of the gray card and the model assumptions; do not infer which factor is at fault solely from the method's name.

A simple mean can also be affected by the selection of clipped samples. Increasing the proportion of red objects and excluding red objects because of saturation can shift the effective mean in different directions. Only recording the overall proportions of objects, the valid mask, and the retained proportion together makes it possible to explain why the gain changes. The experiment can first use an unclipped scene to observe content bias, then add an upper-limit check separately to examine selection bias, avoiding the mixing of two causes in a single final number.

### 6.5.2 Mixed illumination and local evaluation

When the left and right regions are illuminated by e₁=(1.6, 1, 0.7) and e₂=(0.7, 1, 1.6), respectively, no single global diagonal gain can fully compensate for both. The whole-image average may yield a compromise direction; this average should not automatically be called the unique physical ground truth.

**Worked example 6-10: Conflict between two gray cards.** The left gray card is x₁=(0.48, 0.30, 0.21), and the right gray card is x₂=(0.21, 0.30, 0.48). The global mean (0.345, 0.30, 0.345) gives gains of approximately (0.869565, 1, 0.869565); the left patch still has high R and low B, while the right shows the opposite. Applying the respective gain to each side can restore neutrality, but requires regional labels and sufficient samples.

The shared gain gives left (0.417391, 0.30, 0.182609) and right (0.182609, 0.30, 0.417391). A symmetric global average hides opposite regional residuals. Transfer: if one half lacks a neutral label, which output is incomplete rather than assignable a zero error?

Local methods also require checking boundaries. Hard gain switching may create seams where the actual illumination is continuous; the illumination in this chapter's generator really does jump by region, and the local ground truth is known, so accurate recovery is merely the result of this discrete model. A more advanced task could add continuous illumination and gain interpolation, and evaluate boundaries separately, rather than treating all local strategies as improvements without cost.

### 6.5.3 Saturation, black level, and masks

**Worked example 6-11: Even the correct gain cannot recover clipped values.** ρR=0.6, eR=2, and the original R=1.2 is limited by the upper bound to 1. Even with the correct estimate gR=0.5, the output is only 0.5, less than the true object signal 0.6. Correct direction and recovery of color information are two different conclusions; for clipped pixels, retain the original saturation label.

Clipping maps all raw R≥1 to the same stored value, so multiplying by 0.5 cannot distinguish 1.2 from 1.4. Retain saturation even when the corrected result lies within range. Transfer: why must excluded estimation pixels remain in the fixed evaluation region?

Sample selection and output application are also different. Excluding a point for estimation does not mean it can be removed from the final image and evaluation; this chapter still scores the entire region. Otherwise, a method could improve its average by deleting difficult cases without improving actual imaging.

A saturated channel loses magnitude, and the unsaturated channels cannot guarantee that it can be uniquely recovered. Ambiguity between object reflectance and illumination remains; further recovery requires a new model or acquisition information. Filling in values based on neighboring colors is a separate algorithm; preserve the original saturation label and evaluate it independently. The basic program applies only gains and a fixed matrix, deliberately leaving residual error to help students distinguish “correct direction estimation” from “complete recovery of image information.”

In dark regions, the issue may be a small signal rather than a different illumination direction. Residual bias becomes larger relative to the signal, making channel ratios prone to deviation; statistical thresholds can exclude some unreliable samples, but may also leave a region with no information at all. An empty region should have an explicit status, original sample count, and valid sample count, rather than having missing data replaced by a zero angle. Keep failure records in the per-scene table to avoid having the success average cover only easy inputs.

### 6.5.4 Estimation error and color observation

The direction angle for a single illuminant is:

$$
\theta=\arccos\!\left(\frac{\widehat e\cdot e}{\lVert\widehat e\rVert\lVert e\rVert}\right)\frac{180}{\pi}\tag{6-5}
$$

The vectors must be nonzero, and during floating-point computation the cosine is constrained to [−1, 1]; the result is in degrees. For mixed light, compare by region; for real photographs without an external illumination reference, do not fill in ground-truth angles. A CCT label or automatic WB mode cannot replace ground-truth direction e.

**Worked example 6-12: Gain is not the illumination vector.** e=(2, 1, 1), and the ideal gain is (0.5, 1, 1). Taking its reciprocal gives ehat=(2, 1, 1), with an angle of zero; calculating the angle directly between g and e would yield a nonzero value, incorrectly rejecting ideal compensation.

Color error is evaluated separately by comparing z with fixed Mρ. A zero illumination angle does not guarantee zero color MAE; saturation and response mismatch are counterexamples. Nor does balance in a neutral region guarantee that all color patches are correct. Evaluation cannot use a single overall score in place of evidence from the inputs, parameters, and pixels.

## 6.6 Temporal smoothing, learning methods, and device observation

### 6.6.1 Per-frame estimation and gain smoothing

The unsmoothed estimate comes from this frame's input before white balance; the gain used in practice can be smoothed in the log domain. Let hc=log₂(gc); this chapter's extension uses:

$$
h_{k,c}=(1-\beta)h_{k-1,c}+\beta\widehat h_{k,c}\tag{6-6}
$$

Green is fixed at 1, corresponding to hG=0; β=1 means no smoothing, while β=0.5 means half-step smoothing. Retain both the raw estimate and applied gain for each frame; do not record only the final smoothed value. This extension processes already-acquired RAW, applying the gain offline to the same frame; it does not simulate device-request latency.

### 6.6.2 Stability, latency, and illumination changes

After illumination changes, smoothing may reduce gain jumps but cause color to temporarily deviate from the new reference. Report both gain differences in log₂ and angular adaptation; do not ignore prolonged error just because the color is smoother, and do not judge transition quality by looking only at the final value.

L06 provides 24 frames of a known neutral sequence, with the illumination switching at frame 8; the initial applied gain already corresponds to the old illumination, avoiding mixing initialization with the illumination change. The adaptation criterion can be defined as an angle ≤1° for three consecutive frames; record the window and confirmation, and do not apply the brightness tolerance units of Chapter 5.

Temporal smoothing requires observing both parameters and images. A small change in one channel's gain may simply mean that smoothing is very strong; it does not indicate that the gain is keeping up with the actual illumination. The neutral-patch residual, regional angle, and number of frames to sustained adaptation during the transition respectively address color performance, estimated direction, and the temporal task. This chapter uses known neutral inputs to rule out changes in scene content; subject motion, occlusion, and exposure changes in real video should be listed as separate events and not all counted as illumination changes.

If a region loses its valid samples, the smoothing rule should also have a branch for this case. Updating toward a missing estimate has no mathematical meaning; holding the old value, switching to another prior, and expanding the region are different fallback strategies. An advanced experiment could occlude the gray card for several consecutive frames, specify the fallback in advance, and then observe the angle and jumps after recovery. Do not calculate adaptation time only over valid frames while deleting the occlusion period, or the reported duration of actual failure will be underestimated.

### 6.6.3 Learning priors and generalization

Learning-based estimation uses illumination, reflectance, sensor, and target priors from the training data; it can go beyond a simple mean, but still requires stating the input domain, label sources, and training distribution. Across sensors, differences in response may change the channel direction for the same spectrum, so input normalization and old labels cannot simply be reused.

The crosstalk extension in this chapter changes the input using a fixed non-diagonal response matrix, while M remains in its original teaching configuration. The gray card may be calibrated to be approximately neutral, but color-object errors remain; this shows that migration of priors and models requires new evidence, not that a particular real learning method must fail. Full training and learning-based ISP are covered in Chapter 14.

### 6.6.4 Device requests and actual processing

Device observation should distinguish four layers: algorithm estimate, request object, result metadata, and actual image. A requested gain being written to the object proves only that the application submitted the value; the value reported in the result can be used to check execution constraints; an image from the same stage helps explain color changes. Without RAW, JPEG still includes other processing and cannot be used to directly infer sensor response from a three-channel compositing model. Registering the evidence at each layer separately is more accurate than labeling a single photo “manual WB successful.”

Switching between automatic and manual modes may also span in-flight requests. After locking the current automatic result, wait for the corresponding result before recording the parameters used; do not assume that the most recently viewed preview frame is the one from the moment of locking. Specific switching procedures and mode support must be verified for the interface and device; this chapter adds no device-execution procedure and does not fill in frame latency that has not been measured. Experiments can first practice matching raw estimates to applied values on offline sequences, then design fields for real logs.

Transferring color parameters also requires a brightness scale. A green-normalized gain may be less than one, while the device's effective range may differ; scaling all gains up preserves direction but changes common image brightness and clipping headroom. If exposure compensation is then reduced, record it as joint control. Do not call the original AWB method an unchanged port merely because the final neutral patches are equal. Differences among the model, interface, and task must be retained separately.

Camera2 `COLOR_CORRECTION_GAINS` uses four channels: R, G_even, G_odd, and B; the result records the gains actually applied. The three-channel model in this chapter is not this object's memory layout. For manual color control, verify `CONTROL_AWB_MODE_OFF`, `COLOR_CORRECTION_MODE_TRANSFORM_MATRIX`, and the available keys; when AWB is enabled, do not assume that the given matrix and gains are applied [3].

AWB lock preserves the automatic result; it neither provides spectral ground truth nor means that arbitrary manual color parameters will take effect. As an optional device observation, record the mode, lock, request, result frame, exposure, gains, matrix, input state, and image timestamp; mark missing fields separately. An ordinary JPEG cannot automatically recover true RAW color or a proprietary AWB strategy.

**Classroom exercise E05: Mixing and time.** For two left/right light sources, explain whether a unique global e exists; for an illumination step, describe the smoothing domain, affected frames, and adaptation cost. Choose regional angular, color-error, and temporal metrics separately; do not mix units.

### 6.6.5 Live Android Camera2 AWB, Black-Level Offset Trap, and Cross-Sensor CCM Verification

**In plain terms.** Seventeen RAW + JPEG pairs of a warm wooden wall above a dark gray desk test white balance on a real phone. The RAW values stay the same whichever white-balance setting is chosen, which shows that white balance and the color matrix are applied after RAW. A large warm-colored surface pulls the gray-world estimate off, forgetting to subtract the black level ruins the estimate (a 14° error), and a color matrix taken from one phone does not work on another phone's sensor.

To validate Sections 6.1–6.6 on real camera hardware, [`capture_ch06.py`](../companion/chapter_06/capture_ch06.py) acquired 17 paired `RAW_SENSOR` + `JPEG` frames on a `Google Pixel 11 Pro XL` (`kodiak`, Android 17 API 37, Camera 0 `FULL`, `4080×3064` 12-bit `GBRG` with `row_stride = 8192 B` = `16 px` row padding, `black = 256`, `white = 4095`) using 100% public Android Camera2 APIs (`6A–6D`). Because the scene places a bright warm wood panel (~75% of the frame) above a dark neutral desk surface, it directly tests Chapter 6's dominant-color wall, black-level offset, manual-gain, and cross-sensor CCM contracts:

1. **Linear 12-bit `RAW_SENSOR` invariance across 15 AWB/manual states (`6A–6C`):** With manual exposure and `ISO 200` locked, switching across `AUTO`, `AWB_LOCK`, five Camera2 presets (`INCANDESCENT`, `FLUORESCENT`, `DAYLIGHT`, `CLOUDY_DAYLIGHT`, `SHADE`), and six manual gain settings kept linear 12-bit `RAW` channel means rock-solid (`RAW_G = 0.1174–0.1179`, `CV = 0.15%`, Figure 6-2a), while hardware `JPEG` RGB swung wildly from `AUTO LOCK (0.573, 0.515, 0.475)` to `SHADE (0.767, 0.296, 0.013)`. This confirms directly that AWB gains and the 3×3 CCM act downstream of linear RAW.
2. **Camera2 AWB preset locus (`6B`):** Reported `COLOR_CORRECTION_GAINS [R, G_e, G_o, B]` traced the expected physical compensation locus (Figure 6-2b): `INCANDESCENT [1.492, 1.0, 1.0, 2.380]` (low red, high blue for warm tungsten), `FLUORESCENT [2.155, 1.0, 1.0, 2.368]` (high red and blue for greenish discharge light), `DAYLIGHT [2.177, 1.0, 1.0, 1.599]`, `CLOUDY_DAYLIGHT [2.230, 1.0, 1.0, 1.540]`, and `SHADE [2.475, 1.0, 1.0, 1.335]` (high red, low blue for cool blue sky light).
3. **Sub-unity gains, common-scale brightness shift, and `AWB=AUTO` override (`6C`):** Under `CONTROL_AWB_MODE_OFF` + `COLOR_CORRECTION_MODE_TRANSFORM_MATRIX`, `kodiak` applied sub-unity `[0.625, 1.0, 1.0, 1.429]` verbatim (`JPEG = (0.415, 0.609, 0.171)`) without clamping `g_R` to `1.0`. Rescaling all four gains by `1.6×` to `[1.0, 1.6, 1.6, 2.286]` landed on the exact same normalized chromaticity point `(0.625, 1.429)` in Figure 6-2b while increasing hardware JPEG green luma by `+21%` (`0.609 → 0.737`, Section 6.3.2). Conversely, submitting manual `[2.8, 1.0, 1.0, 1.0]` while leaving `CONTROL_AWB_MODE_AUTO` enabled was completely overridden by the device to `[1.314, 1.0, 1.0, 2.473]`.
4. **Warm wood-wall bias and real black-level offset collapse (`6A` RAW):** On the locked 12-bit linear RAW frame (`003_shot_1_f01`), estimating from the dark neutral desk ROI with proper black subtraction (`BL = 256`) yielded `g = (1.213, 1.000, 2.690)` (`2.30°` from `kodiak` Auto-AWB `[1.285, 1.0, 2.472]`). Whole-frame Gray-World drifted further to `(1.177, 1.000, 2.774)` (`3.33°`) because the warm wood wall (`7×` brighter than the desk) dominated the mean. Most dramatically, **omitting black-level subtraction (`BL = 0`, leaving a `+0.0625` additive pedestal on all three channels) collapsed the dark-desk gain estimate to `(1.048, 1.000, 1.198)` — a `14.4°` angular failure** confirming Worked Example 6-7 on live sensor data (Figure 6-3a).
5. **Cross-sensor 3×3 CCM non-transferability (`kodiak` vs. `p26`):** Comparing `Pixel 11 Pro XL` (`kodiak`, 12-bit `GBRG`) `COLOR_CORRECTION_TRANSFORM` `[[+1.582, +0.285, −0.867], [−0.629, +1.625, +0.004], [−0.340, −0.766, +2.105]]` against `Qualcomm p26` (`vienna`, 10-bit `BGGR` from Chapter 3) `[[+2.195, −1.281, +0.086], [−0.641, +1.867, −0.227], [−0.156, −1.508, +2.656]]` shows that while both preserve neutral white (row sums `≈ 1.000`), applying `p26`'s CCM directly to 24 `kodiak` linear WB patches yields a transfer `RMSE = 0.263` (vs. `1.26×10⁻¹⁶` self-fit, Figure 6-3c), proving that CCMs are sensor-specific.

Table 6-1 summarizes the live Camera2 AWB and color measurements.

*Table 6-1: Live Android Camera2 AWB & color verification on `Pixel 11 Pro XL` (`kodiak`, 12-bit `GBRG` RAW, API 37) and cross-sensor CCM check.*

| Experiment | Setting / Estimator | Actual Gains `[R, G, B]` | Linear `RAW (R, G, B)` | Hardware `JPEG (R, G, B)` | Chapter 6 Contract Verified |
|---|---|---|---|---|---|
| **6A** `AWB_LOCK` | `AWB=AUTO`, `LOCK=1` (`st=3`) | `[1.285, 1.00, 2.472]` | `(0.1000, 0.1177, 0.0424)` | `(0.573, 0.515, 0.475)` | Locked steady reference (6.6.4) |
| **6B** `INCANDESCENT` | `CONTROL_AWB_MODE = 2` | `[1.492, 1.00, 2.380]` | `(0.0998, 0.1175, 0.0423)` | `(0.632, 0.486, 0.442)` | RAW invariant; preset shifts ISP (6.1.4) |
| **6B** `FLUORESCENT` | `CONTROL_AWB_MODE = 3` | `[2.155, 1.00, 2.368]` | `(0.0999, 0.1175, 0.0423)` | `(0.733, 0.367, 0.364)` | High R & B compensate green peak |
| **6B** `DAYLIGHT` / `SHADE` | `MODE = 5` / `MODE = 8` | `[2.177, 1, 1.599]` / `[2.475, 1, 1.335]` | `(0.1000, 0.1176, 0.0424)` | `(0.741, 0.351, 0.007)` / `(0.767, 0.296, 0.013)` | RAW `CV = 0.15%` across 15 states |
| **6C** Sub-unity (Ex 6-13) | `AWB=OFF`, req `[0.625, 1, 1, 1.429]` | `[0.625, 1.00, 1.429]` | `(0.1002, 0.1178, 0.0424)` | `(0.415, 0.609, 0.171)` | Accepted without clamping on `kodiak` |
| **6C** `1.6×` Rescaled | `AWB=OFF`, req `[1.0, 1.6, 1.6, 2.286]` | `[1.000, 1.60, 2.286]` | `(0.1002, 0.1179, 0.0424)` | `(0.528, 0.737, 0.262)` | Same ray; `+21%` JPEG brightness (6.3.2) |
| **6C** `AUTO` Override | `AWB=AUTO`, req `[2.8, 1, 1, 1]` | `[1.314, 1.00, 2.473]` | `(0.1002, 0.1178, 0.0424)` | `(0.571, 0.506, 0.464)` | `AWB=AUTO` overrides manual gains (6.6.4) |
| **RAW** Offset Trap | Desk ROI `BL=256` vs. `BL=0` | `[1.213, 1, 2.690]` vs. **`[1.048, 1, 1.198]`** | — | — | Omitting black level causes **`14.4°`** collapse (Ex 6-7) |
| **CCM** Cross-Sensor | `p26` CCM on `kodiak` patches | Self-fit `1.26e-16` vs. **`0.263` RMSE** | — | — | CCMs are sensor-specific (6.4.3, 6.6.3) |

![Live 17-frame Android Camera2 AWB capture on Pixel 11 Pro XL (kodiak, 12-bit GBRG RAW, API 37)](../figures-en/ch06/ch06_awb_presets_manual_kodiak.png)

*Figure 6-2: Live 17-frame Android Camera2 AWB capture on `Pixel 11 Pro XL` (`kodiak`, 12-bit `GBRG` RAW, API 37). Top: hardware JPEG shifts across `AUTO LOCK`, `FLUORESCENT`, `SHADE`, and manual `[0.625, 1.0, 1.43]` at fixed exposure/ISO. (a) Linear 12-bit RAW means stay invariant (`CV = 0.15%`) while JPEG RGB swings across all 15 AWB/manual states. (b) Actual reported gains in normalized `(g_R/g_G, g_B/g_G)` space showing the preset locus, `AUTO_OVERRIDE_TEST` snapping back to Auto-AWB, and `[0.625, 1, 1.43]` / `[1.0, 1.6, 2.29]` occupying the exact same chromaticity ray.*

![Chapter 6 color-science contracts](../figures-en/ch06/ch06_awb_theory_and_real_kodiak.png)

*Figure 6-3: Chapter 6 color-science contracts. (a) Real `kodiak` 12-bit RAW estimators: Neutral-Desk ROI (`BL = 256`) tracks Camera2 Auto-AWB within `2.3°`, while skipping black-level subtraction (`BL = 0`) collapses `g_B` from `2.69` to `1.20` (`14.4°` error). (b) Log-domain temporal smoothing (Eq. 6-6) across an illumination step at frame 8 with occluded neutral ROI held on frames 9–11 (`β = 1.0` adapts by frame 10; `β = 0.5` adapts smoothly by frame 18). (c) Cross-sensor 3×3 CCM differences between `Pixel 11 Pro XL` (`kodiak`) and `Qualcomm p26` (`vienna`), producing `0.263` transfer RMSE.*

**Worked example 6-13: Device example—manual white-balance request, common-scale rescaling, and `AWB=AUTO` override on `Pixel 11 Pro XL` (`kodiak`).** On the live `Pixel 11 Pro XL` (`kodiak`, Android 17 API 37), disabling AWB (`CONTROL_AWB_MODE_OFF`) and setting `COLOR_CORRECTION_MODE_TRANSFORM_MATRIX` allows direct testing of the green-normalized gain `g = (0.625, 1.0, 1.0, 1.42857)` from Worked Example 6-6. Unlike devices that clamp gains below `1.0`, `kodiak` accepted and reported `[0.625, 1.0, 1.0, 1.429]` verbatim (`JPEG = (0.415, 0.609, 0.171)`). Rescaling all four gains by `1.6×` to `[1.0, 1.6, 1.6, 2.286]` (bringing every channel inside the universally guaranteed `[1, 3]` Camera2 range) preserved the exact chromaticity ratio while raising JPEG green luma by `+21%` (`0.609 → 0.737`), proving that common rescaling alters brightness and clipping headroom. Finally, submitting manual `[2.8, 1.0, 1.0, 1.0]` while leaving `CONTROL_AWB_MODE_AUTO` enabled resulted in `kodiak` overriding the manual gains and returning `[1.314, 1.0, 1.0, 2.473]` (`JPEG = (0.571, 0.506, 0.464)`). Classroom question: Why does Camera2's `RggbChannelVector` expose two green channels (`G_even`, `G_odd`), while the three-channel model in this chapter uses only one?

## Chapter Summary and Comprehension Check

A sensor reading mixes illumination, object reflectance, and the sensor's spectral response, so the same reading can be explained by different light–object pairs; white balance needs an assumption to choose one. Gray world assumes that the scene averages to neutral, whereas a neutral ROI uses a local label. Both must be computed on linear data before white balance is applied, with masks that exclude dark, clipped, or offset-corrupted samples. Estimating the illuminant and applying the correction (gains, then a color correction matrix, then output encoding) are separate steps, and each changes something different. Colorful scenes, mixed lighting, and clipping break the assumptions in predictable ways, and temporal smoothing trades stability for adaptation lag. On the real device, the black-level offset trap and the poor transfer of a CCM between sensors show why these contracts matter.

After completing this chapter, answer the following without looking at the text:

1. Which neutral assumption does the current estimate use, and in which kinds of scenes does it fail?
2. What do white-balance gains, the CCM, the white point, and output encoding each change?
3. Where does the reference come from, and without ground truth, which observations can still support a conclusion?

## Homework

Undergraduates must complete H01—H06; graduate students additionally complete H07—H08.

**H01 Concept.** Use equations (6-2) to construct two legal combinations that produce the same reading, and explain the additional conditions and the limits of the diagonal model.

**H02 Calculation.** Mean (0.2, 0.4, 0.25); use green as the reference to calculate gains and apply them to (0.1, 0.2, 0.05). Explain the near-zero denominator and normalization.

**H03 Calculation.** Use the H02-corrected result and the fixed M in equations (6-4) to calculate the target linear RGB; specify column vectors, ordering, and the unclipped state.

**H04 Concept.** Distinguish the illumination vector, WB gains, white point, CCM, CCT, and encoding; explain why neutral balancing is not equivalent to complete color accuracy.

**H05 Diagnosis.** For color cast on a red wall, abnormal highlight color, and lag after a change in light source, give two causes and one discriminating check for each.

**H06 Design.** Fairly compare whole-image gray world with a given neutral ROI, fixing the input, common valid mask, CCM, and display; record the source of ground truth and failures.

**H07 Research.** Compare global and local WB in two illumination regions; define regional ground truth, angular, color, and boundary metrics, and explain why the global average is insufficient.

**H08 Research.** Using a known sequence, compare no smoothing with fixed log-domain smoothing, evaluating jumps and adaptation; then change only the crosstalk response and analyze model transfer and label changes.

## Lab L06: Linear-domain white-balance estimation and counterexamples

**Companion code:** Companion package in [`english/companion/chapter_06/`](../companion/chapter_06/__init__.py): [`awb.py`](../companion/chapter_06/awb.py) (common valid mask, Gray-World & Neutral-ROI estimation, angular error Eq. 6-5, fixed-stage WB+CCM Eq. 6-4, crosstalk, and log-domain temporal smoothing Eq. 6-6), [`color.py`](../companion/chapter_06/color.py) (linear 3×3 CCM least-squares fit and illuminant transfer), [`capture_ch06.py`](../companion/chapter_06/capture_ch06.py) (live Android Camera2 AWB preset & manual-gain capture), [`analyze_ch06.py`](../companion/chapter_06/analyze_ch06.py), and [`run_lab_l06.py`](../companion/chapter_06/run_lab_l06.py).

**Live capture or archived dataset:** Connect any Android Camera2 `FULL`/`LEVEL_3` phone over `adb` and run:

```sh
bash english/companion/common/build_apk.sh
PYTHONPATH=english python3 -m companion.chapter_06.capture_ch06 --serial <DEVICE_SERIAL> --install-apk --out english/data/captures/ch06_kodiak
PYTHONPATH=english python3 -m companion.chapter_06.analyze_ch06 --data english/data/captures/ch06_kodiak --figures english/figures-en/ch06
PYTHONPATH=english python3 -m companion.chapter_06.run_lab_l06 --data english/data/captures/ch06_kodiak --output /tmp/ch06-l06
```

Without a physical phone, download the complete 17-frame `Pixel 11 Pro XL` (`kodiak`) 12-bit RAW + JPEG dataset (`ch06_kodiak_dataset.tar.gz`, `279 MB`) from the textbook Google Drive archive ([`ch06_kodiak`](https://drive.google.com/drive/folders/14UHNsM5exOYDPMOva4LhSkoBzTs5jygh)), or run `run_lab_l06.py` directly against the committed `ch06_kodiak_raw_thumb.npz` and CSVs in `english/data/captures/ch06_kodiak/`.

### L06.1 Data, masks, and reference

Data ID `CH06-L06-V1`, version `CH06-L06-REF-V1`. A 16×24 three-channel linear image, with four object signals: (0.3, 0.3, 0.3), (0.6, 0.15, 0.15), (0.15, 0.6, 0.15), (0.15, 0.15, 0.6). In the neutral-rich scene, the four signals repeat every three columns along x, making the average reflectance neutral both across the entire image and in each half. Table 6-2 lists the scenes in the Lab L06 input and their known neutral labels.

*Table 6-2: Input table with known labels. The left and right regions are x:[0, 12), [12, 24); regional ground truth is recorded separately.*

| Scene | Object distribution | Illumination | Known neutral labels |
|---|---|---|---|
| neutral_rich | Equal amounts of four signals | (1.6, 1, 0.7) | Neutral patches |
| red_wall | Red objects everywhere except for a small gray card | (1.6, 1, 0.7) | y:[4, 8), x:[4, 8) |
| mixed | Complete sets of four colors in each half | Left (1.6, 1, 0.7), right (0.7, 1, 1.6) | Neutral patches in both halves |
| saturated | Equal amounts of four colors | (2, 1, 0.7) | Neutral patches; red patch R is clipped |

The observation is e⊙ρ restricted to [0, 1]. A common valid sample must have all channels strictly within (0.01, 0.98) and must be unsaturated in the original values; all three channels share the same mask. Unit gain, whole-image gray world, and the given neutral ROI share the same input; `--local` estimates separately from the left and right neutral labels, and explicitly fails if either region lacks samples.

The reference is always Mρ, with illumination green equal to 1. The angle is calculated by comparing the inverse gains with known e; the global angle for mixed illumination is undefined, while regional angles are retained. Color MAE uses all output pixels; saturated points excluded during estimation must not then be removed from evaluation. Report original saturation and output out-of-range values separately.

### L06.2 Steps and complete reference program

1. **Contract and predictions, 15 minutes.** Record the linear input, labels, gain reference, and fixed M; first predict the red-wall and mixed-illumination cases.
2. **Estimation and execution, 35 minutes.** Compare the three baselines, saving sample counts, means, gains, and outputs.
3. **Single-illumination evaluation, 25 minutes.** Calculate directional angles and fixed-region linear MAE, and inspect the uniformly encoded PPM.
4. **Failures, 25 minutes.** Retain the red wall, clipping, and mixed illumination; for local or crosstalk cases, change only one factor.
5. **Report, 20 minutes.** Explain what information each method depends on and which conclusions cannot be supported without ground truth.

Use [`awb.py`](../companion/chapter_06/awb.py) to verify the common valid mask, green-normalized estimation, crosstalk sensitivity, and log-domain temporal smoothing with occlusion hold, and [`color.py`](../companion/chapter_06/color.py) for linear 3×3 CCM fitting. Then run `run_lab_l06.py` to validate both the synthetic counterexamples (`neutral_rich`, `red_wall`, `mixed`, `saturated`) and the real `Pixel 11 Pro XL` (`kodiak`) 12-bit `GBRG` RAW black-level offset trap (`2.31°` with `BL = 256` vs. `14.34°` without black subtraction):

```bash
PYTHONPATH=english python3 -m companion.chapter_06.awb --output /tmp/l06-awb
PYTHONPATH=english python3 -m companion.chapter_06.color --output /tmp/l06-color
PYTHONPATH=english python3 -m companion.chapter_06.run_lab_l06 --data english/data/captures/ch06_kodiak --output /tmp/l06-verify
```

### L06.3 Outputs, stratification, and submission

`statistics.csv` saves the regional statistic selection, sample count, mean, gains, and validity; the left and right records for a global method share the same estimate. `metrics.csv` saves regional angles, linear MAE, original clipping, processing out-of-range values, and status. If a local method lacks a region, retain empty metrics and a failure status, and do not output an image falsely presented as valid.

For each scene, the CSV saves the reference and target linear results; the PPM uses the same fixed sRGB encoding. The input to `--temporal` is a separately specified neutral sequence, and the output includes raw/smoothed gains and angles; `--cross-talk` changes the observation response using ((1, 0.1, 0), (0, 1, 0), (0.05, 0, 1)), changing the input hash while keeping the reference fixed at Mρ.

Submit a 1—2-page report, code version, reproduction command, masks and hashes, statistics/gain tables, regional metrics, a uniform comparison, and one failure. Undergraduate extension: choose a mask or local method; graduate extension: choose temporal behavior or response mismatch. Grading: predictions 15%, estimation and domain 25%, records 20%, evaluation 25%, failures and limitations 15%. For real captures without an external illumination reference, do not fill in synthetic angular ground truth.

## Project Starting Point and Key Terms

The “AWB Estimation and Color Contract Card” includes the input domain, mask, assumptions, gain normalization, CCM, target space, encoding, ground-truth scope, and temporal strategy. P01 replaces Chapter 3 fixed WB with an interpretable estimate; P02 retains multi-frame consistency; P04 studies mixed illumination or cross-sensor cases; Chapter 7 continues with unified evaluation. Table 6-3 lists the key terms and abbreviations introduced in this chapter.

*Table 6-3: Key terms and abbreviations in Chapter 6.*

| Term | Meaning in this chapter |
|---|---|
| Illumination estimation | Inferring the direction of teaching e under additional assumptions |
| Gray world | The assumption that the valid average reflectance is neutral |
| Neutral ROI | Locally sampled data with given labels; not equivalent to automatic detection |
| White point | A reference specified for a particular color representation and viewing condition |
| Angular error | Difference in illumination direction; not directly comparable with gains |
| Chromatic adaptation | Also requires spatial information, source white, target white, and a specific model |
| Temporal smoothing | A tradeoff between stability and adaptation speed |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.

[2] CIE. *CIE 1931 colour-matching functions, 2 degree observer*, DOI 10.25039/CIE.DS.xvudnb9b: `https://cie.co.at/datatable/cie-1931-colour-matching-functions-2-degree-observer`. This chapter only checks the observer and data source; it does not claim to have completed standard colorimetric calibration.

[3] Android Developers. *CaptureRequest*: `https://developer.android.com/reference/android/hardware/camera2/CaptureRequest`, public semantics for color gains, modes, and matrices; verified on `Pixel 11 Pro XL` (`kodiak`, API 37) and `Qualcomm p26` (`vienna`, API 36).
