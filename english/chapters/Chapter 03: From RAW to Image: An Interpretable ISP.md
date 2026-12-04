# Chapter 03: From RAW to Image: An Interpretable ISP

Let us return to the window-side portrait in Chapter 1. This time, keep the capture unchanged and vary only the processing settings: the same RAW can produce a warmer or cooler face, brighter or darker shadows, and softer or more sharply outlined contours. Explaining these differences requires knowing what data each step receives, what quantities it changes, and which information still comes from sampling versus which information has been estimated. This chapter traces pixels through a minimal image signal processing pipeline (ISP pipeline), extending the RAW input contract from Chapter 2 to a displayed image.

**Learning objectives**

After completing this chapter, you should be able to:

1. Describe the inputs, outputs, functions, and failure modes of the main ISP modules, distinguishing sampling correction, missing-color estimation, image enhancement, and output representation.
2. Trace a pixel as it changes from Bayer RAW to linear RGB and encoded RGB, recording the data domain, channels, range, and clipping locations, and explain the additional conventions required for Y′CbCr output.
3. Implement assigned stages of a minimal teaching ISP according to given rules, and use per-stage records and single-factor ablations to diagnose at least one incorrect setting and explain the limits of the evidence.

**Prerequisites and scope.** Complete CH02. Estimated discussion 90 minutes, assigned stages 3–4 hours, advanced transfer 1–2 hours; these remain unobserved. Submit stage arrays, a fixed-condition comparison and an individual diagnosis.

This chapter requires the array, black and white level, Bayer phase, and noise concepts from Chapters 1 and 2. Neighborhood filtering is introduced using small arrays in Section 3.5. Passages labeled “Graduate discussion” analyze ordering, nonlinearity, and quantization. Worked examples, color matrices, and L03 data are teaching designs, not calibration or measurement results for any particular phone. The basic path uses fixed parameters; automatic white balance, image quality evaluation, HDR, and learning-based ISPs are covered in Chapters 6, 7, 8, and 14, respectively.

## 3.1 Data domains from RAW to displayed image

### 3.1.1 Start with the input contract

Chapter 2 interprets RAW as “code values plus metadata.” Before reading, check the dimensions, active area, bit depth, storage layout, Bayer phase, and black and white levels. The processing program also needs to know which steps have already been performed on the input: raw code values, black-subtracted values, and normalized samples cannot all use the same entry point without a clearly stated status.

This chapter starts with an unpacked single-channel integer array. Let the height and width be <!-- inline-equation-source $`H`$ --><img src="../figures/equations/ch03-inline-44bd7ae60f478fae.png" width="19" height="19" alt="H"> and <!-- inline-equation-source $`W`$ --><img src="../figures/equations/ch03-inline-fcb5f40df9be6bae.png" width="21" height="19" alt="W">, respectively, so the array shape is <!-- inline-equation-source $`H\times W`$ --><img src="../figures/equations/ch03-inline-f293fd22c4378a99.png" width="55" height="19" alt="H\times W">. The Bayer phase determines the color measured at each location. For example, the top-left four positions of an RGGB pattern are red, green, green, and blue, respectively. A single value at a location does not constitute complete RGB; the other two color components must be estimated.

The minimal pipeline first corrects the offset, then reconstructs color, adjusts fixed gains and color relationships, and finally converts to the specified output representation. Figure 3-1 separates the image flow from the parameter sources.

```mermaid
flowchart LR
    A["RAW code values<br/>H×W"] --> B["Black subtraction and normalization<br/>Bayer floating-point samples"]
    B --> C["Bilinear demosaicing<br/>Sensor linear RGB"]
    C --> D["Fixed white balance<br/>Linear RGB"]
    D --> E["Color matrix<br/>Target linear RGB"]
    E --> F["Fixed tone, range limiting<br/>Output encoding and quantization"]
    F --> G["Encoded RGB<br/>Saving and consistent display"]
    P["Input contract: phase, black/white levels"] -.-> B
    P -.-> C
    Q["Teaching configuration: WB, CCM, output conventions"] -.-> D
    Q -.-> E
    Q -.-> F
```

*Figure 3-1 Image flow and parameter flow in the minimal teaching ISP. Fixed WB is applied after demosaicing to make per-pixel verification easier; the conditions for this ordering are discussed in 3.6.*

### 3.1.2 Two kinds of linear RGB

The three channels produced by demosaicing still reflect the sensor filters and responses; they are **sensor linear RGB**. Different sensors may produce different values for the same object. If output to a common target color space is required, they should be transformed to **target linear RGB** under clearly specified calibration conditions. The synthetic data in this chapter directly specifies this transformation; it does not claim to provide spectral calibration for a physical camera.

“Linear” describes the relationship between numerical values and signal quantity; it does not by itself specify a color space. Under the assumption of no clipping, a normalized array has values that double when the signal doubles; however, it must still be stated separately whether its three channels represent sensor responses or linear components in the sRGB primaries.

For example, the same <!-- inline-equation-source $`(0.2, 0.3, 0.1)`$ --><img src="../figures/equations/ch03-inline-393277f7e54de95a.png" width="93" height="23" alt="(0.2, 0.3, 0.1)"> cannot be interpreted directly as the same color if the target primaries or white point differ. Subsequent output encoding also changes the relationship between numerical values and linear signals. The ICC description of sRGB defines the primaries, white point, and transfer function together, showing that the name “RGB” alone is insufficient [2].

### 3.1.3 Encoded RGB, Y′CbCr, and files

After applying output encoding to the target linear channel <!-- inline-equation-source $`C`$ --><img src="../figures/equations/ch03-inline-6b23c0d5f35d1b11.png" width="17" height="20" alt="C">, this chapter denotes it by <!-- inline-equation-source $`C′`$ --><img src="../figures/equations/ch03-inline-d7c3e4828c201fc2.png" width="22" height="20" alt="C′">; the three channels are <!-- inline-equation-source $`R′, G′, B′`$ --><img src="../figures/equations/ch03-inline-f6a3d7ae378faef7.png" width="71" height="22" alt="R′, G′, B′">. For example, sRGB uses a piecewise transfer function; see 3.5.3 for the specific formula. Two arrays both called RGB—one in the linear domain and the other in the encoded domain—cannot be compared directly using the same error definition.

YUV is often used as an engineering umbrella term; here, **Y′CbCr** refers to a digital representation of a luma-related component and chroma-difference components. Its matrix coefficients, range, chroma sampling location, and memory layout must each be specified. 3.5.4 uses the coefficients of BT.601 as a separate teaching example; the required output for L03 remains encoded RGB.

Saving a file introduces another layer of conventions: the container, compression, color description, and pixel layout all affect subsequent reading. L03 uses PPM as a teaching preview file to avoid dependencies on image libraries, and stores the convention “interpret as sRGB” separately in the configuration. PPM itself does not embed this experiment’s color configuration, so viewer behavior must still be checked; numerical evaluation uses stage data and does not infer linear signals from screenshots.

### 3.1.4 A tracking table is more reliable than variable names

| Stage | Shape/channels | Data domain and scale | Information that must be retained |
|---|---|---|---|
| Unpacked RAW | H×W, single sample | Integer DN | Bit depth, black/white levels, CFA, active area |
| Black subtraction and normalization | H×W, single sample | Bayer floating point; dimensionless | Black subtraction completed, negative values and original saturation mask |
| Demosaicing | H×W×3, R/G/B | Sensor linear RGB | Phase, interpolation, boundary rules |
| Fixed WB | H×W×3, R/G/B | Linear RGB with channel gains applied | Three gains, application location |
| CCM | H×W×3, R/G/B | Target linear RGB | Matrix direction, target space, parameter source |
| Output encoding | H×W×3, R′/G′/B′ | Specified transfer function; floating point [0, 1] | Tone curve, range limiting, encoding function |
| Quantization | H×W×3, three integers | 8 bits in this chapter, 0–255 | Rounding, layout, output color convention |

*Table 3-1 Minimal ISP stage contract. The first four floating-point stages are not immediately clipped to meet display requirements.*

**Classroom exercise E01: Track the data domain.** One file is labeled “RGGB, 12 bits, black level 64, white level 4095”; another array is labeled “already black-subtracted and normalized.” For each, state where it enters Figure 3-1. Then explain what error would be hidden by naming both arrays `raw`.

## 3.2 Black level, defective pixels, and lens shading

### 3.2.1 Subtract black only once

Using Equation (2-8) from Chapter 2 again, apply the following to the raw code values <!-- inline-equation-source $`v`$ --><img src="../figures/equations/ch03-inline-4c94485e0c21ae6c.png" width="12" height="15" alt="v">:

<!-- equation-source
$$
x=\frac{v-b}{w-b}\tag{3-1}
$$
-->
<img src="../figures/equations/ch03-3-1.png" width="174" height="59" alt="Equation (3-1): x=\frac{v-b}{w-b}">

The units of <!-- inline-equation-source $`b, w, v`$ --><img src="../figures/equations/ch03-inline-dc34ab73724ab43d.png" width="46" height="22" alt="b, w, v"> are DN; <!-- inline-equation-source $`x`$ --><img src="../figures/equations/ch03-inline-2d711642b726b044.png" width="14" height="15" alt="x"> is dimensionless. Using fixed scalar black and white levels here is a teaching simplification. For real inputs that provide per-channel or per-frame levels, the contract should specify their coordinates and correspondence.

**Worked example 3-1: Where does the error occur for the same code value?** Take <!-- inline-equation-source $`v = 100, b = 64, w = 4095`$ --><img src="../figures/equations/ch03-inline-3db2dc73d25619c6.png" width="182" height="22" alt="v = 100, b = 64, w = 4095">; the correct result is <!-- inline-equation-source $`36/4031 \approx 0.008931`$ --><img src="../figures/equations/ch03-inline-affecbf9678e61d8.png" width="142" height="23" alt="36/4031 \approx 0.008931">. If the black level is incorrectly set to 80, the result is <!-- inline-equation-source $`20/4015 \approx 0.004981`$ --><img src="../figures/equations/ch03-inline-55ad11bd3a635ebc.png" width="142" height="23" alt="20/4015 \approx 0.004981">; if 0.008931, which is already normalized, is treated as DN and black-subtracted again, the result is approximately −0.015875. The former is a parameter error, while the latter is an input-stage error; both can darken the shadows, but they require different checks.

**Reasoning and transfer.** Subtract offset once and divide by usable range. Check the first floating stage from original codes before later color. Transfer: which stage record distinguishes incorrect black from repeated normalization?

Retain values below the black level as negative to avoid truncating noise before calculating the mean. Record a saturation mask where raw code values reach the white level; darkening them later cannot recover highlight differences that have already been lost. Components below 0 or above 1 at the output stage may also result from gain and matrix operations and should be recorded separately as processing-range events.

### 3.2.2 Known defective pixels and same-color neighborhoods

Defective pixel correction (DPC) requires evidence of a defect. The advanced path in this chapter provides a table of known coordinates and replaces values only at those locations. Adjacent Bayer-domain samples are often different colors, so the four samples immediately above, below, left, and right cannot simply be averaged to replace a red sample.

**Worked example 3-2: Replace a labeled defective red pixel.** An interior red sample is labeled defective; the black-subtracted red samples two pixels away to its left, right, above, and below are 240, 260, 250, and 250 DN, respectively. The simple replacement value is 250 DN. If instead the immediately adjacent green samples are used, their average may be 440 DN, contaminating the red information with a channel having a different response. This same-color average also assumes the neighborhood varies smoothly; edges require separate inspection.

**Reasoning and transfer.** Choose neighbors by CFA color and offset, not immediate adjacency. The four red values average 250 DN; replacement requires a known defect and local smoothness. Transfer: what evidence is needed for a defect on an edge?

An isolated bright point could also be a small light, a reflection, or a star. Replacing every local maximum would erase genuine detail as well. Dynamic defect detection must take into account repeated frames, neighborhood structure, or temperature/gain conditions; this chapter only discusses this failure mode. The saturation mask, defect table, and below-black-level mask remain separate.

### 3.2.3 Lens shading is a spatial gain

Lens shading correction (LSC) uses spatially dependent gains, potentially different for each channel, to compensate for nonuniform response. The teaching form is:

<!-- equation-source
$$
y_c(p)=g_c(p)\,x_c(p)\tag{3-2}
$$
-->
<img src="../figures/equations/ch03-3-2.png" width="236" height="38" alt="Equation (3-2): y_c(p)=g_c(p)\, x_c(p)">

<!-- inline-equation-source $`p`$ --><img src="../figures/equations/ch03-inline-148de9c5a7a44d19.png" width="13" height="18" alt="p"> denotes pixel coordinates, <!-- inline-equation-source $`c`$ --><img src="../figures/equations/ch03-inline-2e7d2c03a9507ae2.png" width="11" height="15" alt="c"> denotes the color corresponding to that location, and the gain <!-- inline-equation-source $`g_c`$ --><img src="../figures/equations/ch03-inline-a4676088e867baee.png" width="19" height="18" alt="g_c"> is dimensionless; the input has already had black subtracted. The calibration table must correspond to the same active area, dimensions, and phase. If a sparse grid is interpolated, the grid locations and interpolation method must also be recorded.

This operation changes the numerical magnitude without moving coordinates. Radial distortion and misalignment of edges between colors require a geometric model; they are not directly corrected by the pointwise multiplication in Equation (3-2). In practice, one also cannot simply attribute all “darkness at the corners” to the lens: scene illumination may itself vary.

### 3.2.4 Noise after brightening

If a sample has mean <!-- inline-equation-source $`\mu`$ --><img src="../figures/equations/ch03-inline-492247e1bab15272.png" width="14" height="18" alt="\mu"> and noise standard deviation <!-- inline-equation-source $`\sigma`$ --><img src="../figures/equations/ch03-inline-9c3245dfb4ac54c1.png" width="14" height="15" alt="\sigma">, and is multiplied by a fixed positive gain <!-- inline-equation-source $`g`$ --><img src="../figures/equations/ch03-inline-cd0aa9856147b6c5.png" width="12" height="18" alt="g">, then, without clipping or quantization:

<!-- equation-source
$$
\text{mean}=g\mu;\quad \text{standard deviation}=g\sigma;\quad \text{variance}=g^2\sigma^2;\quad \mathrm{SNR}=\mu/\sigma\tag{3-3}
$$
-->
<img src="../figures-en/equations/ch03-3-3.png" width="872" height="82" alt="Equation (3-3): \text{mean}=g\mu;\quad \text{standard deviation}=g\sigma;\quad \text{variance}=g^2\sigma^2;\quad \mathrm{SNR}=\mu/\sigma">

**Worked example 3-3: Corner gain is 2.** The input signal is 100 DN with standard deviation 5 DN; after correction, the signal is 200 DN, the standard deviation is 10 DN, and the variance is 100 DN²; the SNR remains 20. The corners are brighter, and the existing noise is more visible. This connects to the conclusion in Chapter 2 that “gain changes numerical values; information content must be assessed separately.”

If the gain comes from inaccurate calibration, it will also introduce spatial or color bias. If the gain pushes the result to the output limit, clipping will violate the conditions of Equation (3-3). Assessment should consider both the correction objective and these costs.

**Classroom exercise E02: Correction and noise.** For <!-- inline-equation-source $`v = 164, b = 64`$ --><img src="../figures/equations/ch03-inline-085503477cfc2d02.png" width="109" height="22" alt="v = 164, b = 64">, first calculate the signal in the black-subtracted DN domain, then apply the shading gain 1.5. The original noise standard deviation is 4 DN; calculate the output standard deviation and variance. Explain why subtracting black again cannot be treated as stronger correction.

## 3.3 Demosaicing and interpolation artifacts

### 3.3.1 One sample and three colors

Demosaicing constructs complete RGB at every location: it retains the observed color and estimates the other two colors. This task is distinct from the remosaic in CH02: the latter rearranges the array layout, while the former fills in the color components at every location. The bilinear method independently estimates missing colors from nearby samples of the same color; see [3] for an introduction to and rules from the original paper.

```text
RGGB; rows and columns are indexed starting at 1:
         column 1 column 2 column 3 column 4
row 1       R   G   R   G
row 2       G   B   G   B
row 3       R   G   R   G
row 4       G   B   G   B
```

*Figure 3-2 RGGB position layout. The L03 program uses zero-based indices internally; the origin remains at the upper left.*

### 3.3.2 Bilinear Rules for the Three Position Types

Let the black-subtracted, normalized Bayer value be <!-- inline-equation-source $`x(i,j)`$ --><img src="../figures/equations/ch03-inline-8a531777779c49b2.png" width="45" height="23" alt="x(i, j)">. At an interior red position:

<!-- equation-source
$$
\begin{aligned}
R&=x(i,j)\\
G&=\frac{x(i-1,j)+x(i+1,j)+x(i,j-1)+x(i,j+1)}{4}\\
B&=\frac{x(i-1,j-1)+x(i-1,j+1)+x(i+1,j-1)+x(i+1,j+1)}{4}
\end{aligned}\tag{3-4}
$$
-->
<img src="../figures/equations/ch03-3-4.png" width="639" height="127" alt="Equation (3-4): \begin{aligned} R&amp;=x(i, j)\\ G&amp;=\frac{x(i-1, j)+x(i+1, j)+x(i, j-1)+x(i, j+1)}{4}\\ B&amp;=\frac{x(i-1, j-1)+x(i-1, j+1)+x(i+1, j-1)+x(i+1, j+1)}{4} \end{aligned}">

At an interior blue position, the roles of red and blue are swapped. Interior green positions must be distinguished by the row they lie in: in a red row, the two horizontal neighbors are red samples and the two vertical neighbors are blue samples; in a blue row, the directions are reversed. Table 3-2 lists all four phase positions.

| Interior RGGB position | Value retained | Red estimate | Green estimate | Blue estimate |
|---|---|---|---|---|
| R | R | Itself | Average of four axial neighbors | Average of four diagonal neighbors |
| G, in an R row | G | Average of two horizontal neighbors | Itself | Average of two vertical neighbors |
| G, in a B row | G | Average of two vertical neighbors | Itself | Average of two horizontal neighbors |
| B | B | Average of four diagonal neighbors | Average of four axial neighbors | Itself |

*Table 3-2 Bilinear rules for interior points; each estimate uses only observations of the corresponding color.*

**Worked example 3-4: Reconstruct (2, 2).** Use the array in Part A of L03; this position is a blue sample. The black-subtracted diagonal red samples are 256, 272, 240, and 264 DN; the axial green samples are 448, 444, 452, and 440 DN; and the center blue sample is 126 DN. Therefore, RGB on the black-subtracted DN scale is <!-- inline-equation-source $`(258, 446, 126)`$ --><img src="../figures/equations/ch03-inline-b838d4d64e8c7df6.png" width="103" height="23" alt="(258, 446, 126)">, and after normalization it is <!-- inline-equation-source $`(258,446,126)/4031 \approx (0.064004,0.110643,0.031258)`$ --><img src="../figures/equations/ch03-inline-7f0562c15e0d16c4.png" width="373" height="23" alt="(258,446,126)/4031 \approx (0.064004,0.110643,0.031258)">. Red and green are estimates, while blue comes from the center sample; these three values do not have the same observational status.

**Reasoning and transfer.** Red sum 1032/4=258, green sum 1784/4=446, blue center 126; then divide by 4031. Transfer: which components lose trustworthy support if a diagonal red sample clips?

### 3.3.3 Boundaries and Cropping Phase

There are no samples outside the boundary, so a rule must be specified. One option is to retain only valid same-color neighbors and renormalize; another is to define an extension. This chapter L03 uses **mirror extension without repeating edge pixels**: for an axis of length <!-- inline-equation-source $`n`$ --><img src="../figures/equations/ch03-inline-1b16b1df538ba12d.png" width="14" height="15" alt="n">, index −1 maps to 1, and index <!-- inline-equation-source $`n`$ --><img src="../figures/equations/ch03-inline-1b16b1df538ba12d.png" width="14" height="15" alt="n"> maps to <!-- inline-equation-source $`n-2`$ --><img src="../figures/equations/ch03-inline-cf7e2b71151c83db.png" width="42" height="20" alt="n-2">. The mirror mapping preserves index parity, so the required positions still come from samples of the same color. Each axis of the smallest array must be at least 2.

For example, at the upper-left red position (1, 1), the upper and left green neighbors are obtained by mirroring (2, 1) and (1, 2), respectively; each appears twice in the four-point average. Filling the entire Bayer array using ordinary “edge-value replication” would copy red samples into positions that should be green, and must be handled separately.

The phase also changes after cropping: if an RGGB image is cropped starting at the original (1, 2), the new upper-left pixel is green, and the new 2×2 pattern is GRBG. If cropping starts at (2, 1), the pattern is GBRG; if it starts at (2, 2), it is BGGR. The input row and column offsets must be updated along with the phase.

**Worked example 3-5: Misreading the phase.** For the same array, change RGGB to BGGR, changing only the interpretation declaration. The demosaicing result in Worked example 3-4 swaps red and blue, becoming <!-- inline-equation-source $`(126,446,258)/4031`$ --><img src="../figures/equations/ch03-inline-59e6c99615c11db3.png" width="143" height="23" alt="(126,446,258)/4031">. This occurs before fixed WB; applying fixed gains afterward further amplifies or recombines the color cast. One cannot conclude directly from the final color cast that only WB was wrong.

**Reasoning and transfer.** Stored samples receive wrong color identities:red/blue exchange before WB. Later gains/matrix can conceal that simple exchange. Transfer: which known-color or constant-field test finds the phase fault without guessing WB?

**Classroom exercise E03: Reconstruct an interior point and predict.** Work through Worked example 3-4 independently, then calculate the RGB at (2, 3) using Table 3-2. Predict which output components are swapped when the phase is misread as BGGR, and which center sample remains unchanged.

### 3.3.4 Why Slanted Edges and Fine Textures Are Difficult

Bilinear methods interpret neighborhood variation as smooth change. If a neighborhood spans a strong edge, signals from the two sides will mix; if fine texture approaches or exceeds the resolvable frequency of color sampling, different channels will also produce inconsistent estimates, resulting in zippering, false color, or detail loss [3].

These artifacts should be examined at the same scale and with the same crop. Enlarging a result on its own or showing only flat color patches can conceal problems in high-frequency regions. L03 places a neutral patch, a slanted edge, and one-pixel-wide stripes in the same generated scene, allowing students to observe the successes and failures of the same method.

Edge-aware methods select neighborhoods according to direction or use relationships between channels; better linear filters can also enlarge the support region and include cross-channel correction [3]. These methods change the assumptions and computation, so “a more complex algorithm” does not directly imply better results in every scene. Research extensions should first fix the input, boundary, color processing, and evaluation, and then replace one demosaicing module.

### 3.3.5 The assessed normalized-convolution boundary

The student companion uses available same-color samples and renormalizes their weights. For color c, let M_c be 1 at measured locations of that color and 0 elsewhere; use K=[[1, 2, 1], [2, 4, 2], [1, 2, 1]]. At a missing component, estimate (K*(M_c·x))/(K*M_c); preserve the measured component. Zero padding outside the image contributes neither value nor weight. A zero denominator is a contract failure, not a black pixel.

Renormalization preserves constant color at the finite boundary. Interior estimates match the earlier bilinear rules, but border estimates can differ from mirror extension. Record the variant before comparing. M_c is a color-support mask, not a finite/unsaturated sensor mask. Raw validity is retained separately; the reference does not claim every interpolated component avoids clipped support.

For 2×2 RGGB, only one red location is available. Its propagated value is an estimate from limited support, not evidence of unseen texture. Check sample retention and known colors, rather than accepting an array merely because its shape is correct.

## 3.4 Fixed White Balance and Color Matrix

### 3.4.1 Given White-Balance Gains

White balance (WB) here means applying given channel gains. Auto white balance (AWB), by contrast, requires estimating parameters based on the scene; this chapter does not derive gains from the image. For the sensor-linear RGB column vector <!-- inline-equation-source $`r`$ --><img src="../figures/equations/ch03-inline-454349e422f05297.png" width="12" height="15" alt="r">, define:

<!-- equation-source
$$
u=Dr;\quad D=\mathrm{diag}(g_R,g_G,g_B)\tag{3-5}
$$
-->
<img src="../figures/equations/ch03-3-5.png" width="336" height="38" alt="Equation (3-5): u=Dr;\quad D=\mathrm{diag}(g_R, g_G, g_B)">

The gains are positive and dimensionless. This chapter uses the same gain for both green positions; if actual data provide two different green gains, this three-channel simplification needs to be reconsidered. AOSP’s color-correction documentation gives the convention for four-channel gains in the Bayer domain and a 3×3 matrix after demosaicing [4]; applying fixed WB afterward in this chapter is a teaching choice for ease of hand calculation, and the conditions for equivalence are discussed in 3.6.3.

**Worked example 3-6: A neutral patch and a sample point.** Take <!-- inline-equation-source $`D = \mathrm{diag}(1.5,1,2)`$ --><img src="../figures/equations/ch03-inline-13da5a44a74d23d2.png" width="132" height="23" alt="D = \mathrm{diag}(1.5,1,2)">. The teaching neutral patch has sensor RGB <!-- inline-equation-source $`(0.08,0.12,0.06)`$ --><img src="../figures/equations/ch03-inline-69224a6254b1e22c.png" width="117" height="23" alt="(0.08,0.12,0.06)">; multiplying by the gains gives <!-- inline-equation-source $`(0.12,0.12,0.12)`$ --><img src="../figures/equations/ch03-inline-77ecc93c39ba1161.png" width="117" height="23" alt="(0.12,0.12,0.12)">. This is a neutral relationship specified by the generative model and cannot establish the true illuminant from the average of an arbitrary color scene. The pixel in Worked example 3-4 becomes <!-- inline-equation-source $`(387,446,252)/4031 \approx (0.096006,0.110643,0.062515)`$ --><img src="../figures/equations/ch03-inline-6b15ee595dfa2c0a.png" width="373" height="23" alt="(387,446,252)/4031 \approx (0.096006,0.110643,0.062515)">.

### 3.4.2 The Color Matrix Mixes Channels

A color correction matrix (CCM) combines the gain-adjusted sensor channels into target linear RGB:

<!-- equation-source
$$
z=Mu=MDr\tag{3-6}
$$
-->
<img src="../figures/equations/ch03-3-6.png" width="218" height="38" alt="Equation (3-6): z=Mu=MDr">

This chapter always uses column vectors: each row of the matrix produces one output channel. L03 uses the following synthetic matrix, with the output defined as target linear sRGB; this specification is for generating a comparable reference and does not constitute calibration of a real sensor.

<!-- equation-source
$$
M=\begin{bmatrix}
1.10&-0.10&0.00\\
-0.05&1.10&-0.05\\
0.00&-0.10&1.10
\end{bmatrix}\tag{3-7}
$$
-->
<img src="../figures/equations/ch03-3-7.png" width="340" height="88" alt="Equation (3-7): M=\begin{bmatrix} 1.10&amp;-0.10&amp;0.00\\ -0.05&amp;1.10&amp;-0.05\\ 0.00&amp;-0.10&amp;1.10 \end{bmatrix}">

Each row of the matrix sums to 1, so <!-- inline-equation-source $`(a,a,a)`$ --><img src="../figures/equations/ch03-inline-62948eaa02681414.png" width="57" height="23" alt="(a, a, a)"> remains <!-- inline-equation-source $`(a,a,a)`$ --><img src="../figures/equations/ch03-inline-62948eaa02681414.png" width="57" height="23" alt="(a, a, a)"> under this synthetic transformation. However, “each row sums to 1” alone cannot prove that a real camera reproduces color accurately; reference colors and calibration conditions are still required.

**Worked example 3-7: From WB to CCM.** For <!-- inline-equation-source $`(387,446,252)/4031`$ --><img src="../figures/equations/ch03-inline-50cfc490c9763ca5.png" width="143" height="23" alt="(387,446,252)/4031">, the output is <!-- inline-equation-source $`(381.1,458.65,232.6)/4031 \approx (0.094542,0.113781,0.057703)`$ --><img src="../figures/equations/ch03-inline-3d2633fd17571fea.png" width="418" height="23" alt="(381.1,458.65,232.6)/4031 \approx (0.094542,0.113781,0.057703)">. Red is composed of red and green; green also uses red and blue. Transposing the matrix or switching to row-vector multiplication gives a different result, so it is essential to verify the convention.

**Reasoning and transfer.** For column vectors, row 1 gives 1.1×387−.1×446=381.1, row 2−.05×387+1.1×446−.05×252=458.65, row 3−.1×446+1.1×252=232.6. Transfer: which transpose is needed for row-array multiplication?

### 3.4.3 Negative Values, Out-of-Range Values, and Color Judgments

A matrix with negative coefficients can produce negative components; channel gains can also push values above 1. For example, Equation (3-7) gives <!-- inline-equation-source $`z = (-0.025,0.875,-0.025)`$ --><img src="../figures/equations/ch03-inline-175581035de6f8d3.png" width="194" height="23" alt="z = (-0.025,0.875,-0.025)"> for <!-- inline-equation-source $`u = (0.05,0.8,0.05)`$ --><img src="../figures/equations/ch03-inline-9ecc44e3af502b71.png" width="139" height="23" alt="u = (0.05,0.8,0.05)">. These two negative values arise from matrix combinations, for a different reason than RAW values below the black level. Preserve them at intermediate stages and handle them explicitly at the output mapping stage.

If the input has not yet saturated but a channel reaches 1.2 after WB, this indicates that the value at this stage exceeds this chapter’s normalized output range; it does not imply that the sensor has already saturated. If it is immediately clipped to 1, the subsequent matrix cannot use the original 1.2. Early range limiting is a real operation, and its location must be recorded.

Color comparisons should use the same target space, encoding, crop, and viewing conditions. Without reference colors, one can record “changes in the channel ratios of a candidate neutral patch, ” but cannot calculate the true illumination error or declare skin tones accurate from this alone. Chapter 6 further discusses color science and parameter estimation.

**Classroom exercise E04: Fixed color processing.** For <!-- inline-equation-source $`r = (0.4,0.3,0.1)`$ --><img src="../figures/equations/ch03-inline-5d5dd2728945a190.png" width="121" height="23" alt="r = (0.4,0.3,0.1)">, first apply <!-- inline-equation-source $`D = \mathrm{diag}(1.5,1,2)`$ --><img src="../figures/equations/ch03-inline-13da5a44a74d23d2.png" width="132" height="23" alt="D = \mathrm{diag}(1.5,1,2)">, then apply <!-- inline-equation-source $`M`$ --><img src="../figures/equations/ch03-inline-08f271887ce94707.png" width="21" height="19" alt="M"> from Equation (3-7). List the values at both stages. Also identify the components of <!-- inline-equation-source $`u = (0.05,0.8,0.05)`$ --><img src="../figures/equations/ch03-inline-9ecc44e3af502b71.png" width="139" height="23" alt="u = (0.05,0.8,0.05)"> that need to be handled at the output stage after the CCM, and explain their origin.

## 3.5 Denoising, Sharpening, Tone, and Output Encoding

### 3.5.1 Neighborhood Filtering and the Cost to Detail

To understand filtering, first use a one-dimensional linear signal <!-- inline-equation-source $`x_i`$ --><img src="../figures/equations/ch03-inline-4f0f1e4a3167d257.png" width="19" height="17" alt="x_i"> and a three-point smoothing kernel. Let the boundary rule be fixed; then:

<!-- equation-source
$$
(h*x)_i=\frac{x_{i-1}+2x_i+x_{i+1}}{4};\quad h=[1,2,1]/4\tag{3-8}
$$
-->
<img src="../figures/equations/ch03-3-8.png" width="446" height="57" alt="Equation (3-8): (h*x)_i=\frac{x_{i-1}+2x_i+x_{i+1}}{4};\quad h=[1,2,1]/4">

The kernel weights sum to 1, so a constant region retains its original value. If the noise in the three samples is independent and has the same variance <!-- inline-equation-source $`\sigma^2`$ --><img src="../figures/equations/ch03-inline-914fbbb84366f58b.png" width="21" height="21" alt="\sigma^2">, the output variance after filtering is the sum of the squared weights multiplied by the variance, namely <!-- inline-equation-source $`3\sigma^2/8`$ --><img src="../figures/equations/ch03-inline-207372554be8d744.png" width="45" height="25" alt="3\sigma^2/8">. Signal-dependent noise, spatial correlation, or location-dependent variance in Chapter 2 requires this simplification to be revised.

**Worked example 3-8: The benefit and cost of the same filter.** In a flat region, when the noise standard deviation is 4, the standard deviation after filtering is <!-- inline-equation-source $`4\sqrt{3/8} \approx 2.449`$ --><img src="../figures/equations/ch03-inline-3851151b6fc97172.png" width="110" height="27" alt="4\sqrt{3/8} \approx 2.449">. But for the step <!-- inline-equation-source $`[0,0,0,1,1,1]`$ --><img src="../figures/equations/ch03-inline-212ace3082da5fa4.png" width="97" height="23" alt="[0,0,0,1,1,1]">, applying fixed mirror boundaries gives <!-- inline-equation-source $`[0,0,0.25,0.75,1,1]`$ --><img src="../figures/equations/ch03-inline-a974077c3a7e2f57.png" width="138" height="23" alt="[0,0,0.25,0.75,1,1]">. Reduced variation occurs alongside softened edges. Showing only a flat region cannot demonstrate that detail is also preserved.

Filtering in RGB, RAW, or a chrominance domain changes different things. Applying an ordinary RGB neighborhood kernel directly to Bayer data mixes color samples, so the corresponding processing must first be defined. The L03 baseline does not include denoising; the advanced group inserts one fixed filter at the specified linear RGB stage and retains the unfiltered baseline.

### 3.5.2 Unsharp Masking and Overshoot

Unsharp masking increases the difference between the original signal and its smoothed result:

<!-- equation-source
$$
y=x+\alpha(x-h*x)\tag{3-9}
$$
-->
<img src="../figures/equations/ch03-3-9.png" width="251" height="38" alt="Equation (3-9): y=x+\alpha(x-h*x)">

<!-- inline-equation-source $`\alpha \ge 0`$ --><img src="../figures/equations/ch03-inline-5739c66b58d43664.png" width="44" height="20" alt="\alpha \ge 0"> is a dimensionless strength, and all signals are in the same data domain. The “sharpness” here comes from increased local contrast; it does not automatically mean that lost detail has been recovered.

**Worked example 3-9: Sharper can also mean bright edges.** For the step in Worked example 3-8, take <!-- inline-equation-source $`\alpha = 1`$ --><img src="../figures/equations/ch03-inline-b62e17f07daf8575.png" width="44" height="19" alt="\alpha = 1"> to obtain <!-- inline-equation-source $`[0,0,-0.25,1.25,1,1]`$ --><img src="../figures/equations/ch03-inline-61663f94892eaecf.png" width="150" height="23" alt="[0,0,-0.25,1.25,1,1]">. Overshoot occurs on both sides of the edge. If the result is then clipped to [0, 1], the six samples happen to return exactly to the original step, but the evidence of overshoot in the intermediate result is hidden. With noisy texture or a different input, the clipped result may not behave this way; save both the pre-clipping range and the final local image.

Denoising followed by sharpening and sharpening followed by denoising can differ under different adaptive weights, thresholds, and clipping locations. A research comparison needs to specify the actual operators; the foundational course first completes verification of a single filter and a single unsharp-masking operation.

### 3.5.3 Tone Curve and sRGB Encoding

Tone mapping specifies how image signals are brought into the output range; the output transfer function specifies how target linear components are encoded. Record them separately. In a teaching example limited to <!-- inline-equation-source $`[0,1]`$ --><img src="../figures/equations/ch03-inline-463f2998327eb3a6.png" width="37" height="23" alt="[0,1]">, <!-- inline-equation-source $`T(C) = \sqrt{C}`$ --><img src="../figures/equations/ch03-inline-f57cbc646874abd1.png" width="87" height="26" alt="T(C) = \sqrt{C}"> can be used to brighten midtones, but this is an additional tone curve and cannot be called exact sRGB encoding. To isolate color and phase errors in L03, fix the tone mapping as the identity mapping <!-- inline-equation-source $`T(C)=C`$ --><img src="../figures/equations/ch03-inline-f8aa9ac5281a8165.png" width="74" height="23" alt="T(C)=C">.

For a range-limited target linear sRGB channel <!-- inline-equation-source $`C \in [0,1]`$ --><img src="../figures/equations/ch03-inline-f9a641b30e48a5df.png" width="68" height="23" alt="C \in [0,1]">, sRGB encoding uses [2]:

<!-- equation-source
$$
f(C)=C'=\begin{cases}
12.92\,C, & C\le 0.0031308\\
1.055\,C^{1/2.4}-0.055, & C>0.0031308
\end{cases}\tag{3-10}
$$
-->
<img src="../figures/equations/ch03-3-10.png" width="516" height="63" alt="Equation (3-10): f(C)=C&#x27;=\begin{cases} 12.92\, C, &amp; C\le 0.0031308\\ 1.055\, C^{1/2.4}-0.055, &amp; C&gt;0.0031308 \end{cases}">

**Worked example 3-10: How linear 0.18 is saved.** <!-- inline-equation-source $`C = 0.18`$ --><img src="../figures/equations/ch03-inline-9c341f995b87ecd6.png" width="66" height="20" alt="C = 0.18"> gives <!-- inline-equation-source $`C′ \approx 0.461356`$ --><img src="../figures/equations/ch03-inline-0314358aeaa185af.png" width="103" height="20" alt="C′ \approx 0.461356">; then apply this chapter’s 8-bit rounding rule:

**Reasoning and transfer.** After identity tone, encoding gives 1.055×.18^(1/2.4)−.055≈.461356; half-up quantization gives 118. Transfer: what extra operation does a square-root tone introduce, and which domain should define error?

<!-- equation-source
$$
q=\lfloor 255C'+0.5\rfloor\tag{3-11}
$$
-->
<img src="../figures/equations/ch03-3-11.png" width="239" height="39" alt="Equation (3-11): q=\lfloor 255C&#x27;+0.5\rfloor">

This gives 118. If 0.18 is mistakenly treated directly as an encoded value and saved, the result is 46. This difference comes from the output interpretation and cannot be attributed to a change in exposure. The result also changes if <!-- inline-equation-source $`\sqrt{C}`$ --><img src="../figures/equations/ch03-inline-00e8ce193ecd9ada.png" width="30" height="24" alt="\sqrt{C}"> is added before the identity tone mapping, because that adds a processing operation.

The order of range limiting, encoding, and quantization must be fixed. L03 records the unrestricted target linear RGB after the CCM, then apply identity tone mapping, clip to [0, 1], execute Equation (3-10), and execute Equation (3-11). There is no range limiting before the matrix. The error distributions of 8-bit linear quantization and 8-bit encoded quantization differ; graduate students analyze this in H08.

### 3.5.4 Y′CbCr Matrix, Range, and Layout

As an independent output example, use the nonlinear components and chrominance construction in Section 2.5 of BT.601-6 [5]. Let the input <!-- inline-equation-source $`R′, G′, B′ \in [0,1]`$ --><img src="../figures/equations/ch03-inline-c05ffc643fc87f05.png" width="121" height="24" alt="R′, G′, B′ \in [0,1]"> already follow the encoding and color conventions of this example:

<!-- equation-source
$$
\begin{aligned}
Y'&=0.299R'+0.587G'+0.114B'\\
C_b&=(B'-Y')/1.772;\quad C_r=(R'-Y')/1.402
\end{aligned}\tag{3-12}
$$
-->
<img src="../figures/equations/ch03-3-12.png" width="470" height="62" alt="Equation (3-12): \begin{aligned} Y&#x27;&amp;=0.299R&#x27;+0.587G&#x27;+0.114B&#x27;\\ C_b&amp;=(B&#x27;-Y&#x27;)/1.772;\quad C_r=(R&#x27;-Y&#x27;)/1.402 \end{aligned}">

Under this normalized convention, the nominal range of <!-- inline-equation-source $`Y′`$ --><img src="../figures/equations/ch03-inline-018882aa4b495ab4.png" width="22" height="18" alt="Y′"> is <!-- inline-equation-source $`[0,1]`$ --><img src="../figures/equations/ch03-inline-463f2998327eb3a6.png" width="37" height="23" alt="[0,1]">, and that of <!-- inline-equation-source $`C_b, C_r`$ --><img src="../figures/equations/ch03-inline-8ea6b263f8b606a7.png" width="48" height="22" alt="C_b, C_r"> is <!-- inline-equation-source $`[-0.5,0.5]`$ --><img src="../figures/equations/ch03-inline-33c4cdfd561a8ffa.png" width="74" height="23" alt="[-0.5,0.5]">. For 8-bit limited range, use:

<!-- equation-source
$$
\begin{aligned}
Y_8&=\lfloor 16+219Y'+0.5\rfloor\\
C_{b,8}&=\lfloor 128+224C_b+0.5\rfloor\\
C_{r,8}&=\lfloor 128+224C_r+0.5\rfloor
\end{aligned}\tag{3-13}
$$
-->
<img src="../figures/equations/ch03-3-13.png" width="317" height="89" alt="Equation (3-13): \begin{aligned} Y_8&amp;=\lfloor 16+219Y&#x27;+0.5\rfloor\\ C_{b,8}&amp;=\lfloor 128+224C_b+0.5\rfloor\\ C_{r,8}&amp;=\lfloor 128+224C_r+0.5\rfloor \end{aligned}">

**Worked example 3-11: A neutral encoded value.** For input <!-- inline-equation-source $`(0.5,0.5,0.5)`$ --><img src="../figures/equations/ch03-inline-eafb8a802a35a843.png" width="93" height="23" alt="(0.5,0.5,0.5)">, the result is <!-- inline-equation-source $`Y′ = 0.5, C_b = C_r = 0`$ --><img src="../figures/equations/ch03-inline-2544c2db567d68c3.png" width="157" height="22" alt="Y′ = 0.5, C_b = C_r = 0">, and the limited-range output is <!-- inline-equation-source $`(126,128,128)`$ --><img src="../figures/equations/ch03-inline-40b9ff540f3210b7.png" width="103" height="23" alt="(126,128,128)">. If this book additionally defines the full-range teaching mapping <!-- inline-equation-source $`Y_8 = \lfloor 255Y′+0.5\rfloor`$ --><img src="../figures/equations/ch03-inline-96b22f19afdb794a.png" width="137" height="23" alt="Y_8 = \lfloor 255Y′+0.5\rfloor">, the same luminance-related component gives 128. Thus, the same matrix can produce numerical differences when the range mapping differs. The decoding end must use the matching convention.

This example demonstrates the role of matrices and ranges; it does not automatically declare the sRGB output of L03 to be a complete BT.601 video signal. Conversion to video also requires matching the target primaries, white point, transfer function, and sampling rules; merely changing the matrix name is not enough.

4:4:4 retains three components at every position; common 4:2:0 uses fewer chroma samples over a 2×2 luma region. The specific sampling phase, downsampling filter, and layout must be specified separately. Planar storage, interleaved storage, row stride, and padding affect how bytes are interpreted; they cannot be uniquely determined from “4:2:0”. Detailed buffers and device output are covered in Chapters 15 and 16.

## 3.6 Module Order, Ablations, and the Relationship Between a Teaching ISP and a Device ISP

### 3.6.1 Freeze a Baseline

A baseline makes an individual change attributable. Fix the input, phase, black and white levels, boundaries, WB, CCM, tone, and output, then modify just one setting. For example, change the black level from 64 to 80 while keeping the other configuration the same. Compare not only the final shadows but also the normalization stage; if that stage is already different, subsequent color casts are the result of propagated differences.

At minimum, record each stage's shape, domain, range, proportion of negative or out-of-range values, selected pixels, and complete parameters. The saturation mask must always come from the original RAW; it must not be replaced by the output values of the final 255.

| Observation | Candidate cause | First check | Evidence limitation |
|---|---|---|---|
| Shadows are uniformly too dark | Black level too high, black level subtracted twice, different tone | Raw code values and the first floating-point stage | Final darkening does not uniquely identify the cause |
| Red-blue relationship changes | CFA phase, channel order, fixed WB | CFA, demosaicing, and WB stages | The mean of a color scene cannot be treated as the ground truth for illumination |
| Corners brighten and variation increases | Shadow gain, different scene or exposure | Spatial gain on the same input and ranges before and after correction | Capture and display must be fixed |
| Bright or dark lines at edges | Unsharp-mask overshoot, interpolation, or input structure | Uncropped edge profile | Clipping can hide numerical overshoot |
| Output is too dark | Not encoded, decoded twice, different tone or capture | Output function and save convention | A screenshot cannot replace a linear record |

*Table 3-3 Symptoms, candidate causes, and checks that distinguish them.*

### 3.6.2 Single-Item Ablations and the First Difference

Here, ablation means removing a module or changing one parameter while keeping the other conditions constant, then checking whether the prediction holds. Error diagnosis can be organized as in Figure 3-3.

```mermaid
flowchart TD
    A["Fix the input and complete baseline"] --> B["First write down the prediction for the erroneous setting"]
    B --> C["Change just one item and save each stage"]
    C --> D["Locate the first difference<br/>Check domain, phase, units, and range"]
    D --> E["Correct the setting and rerun"]
    E --> F["Compare recovery and stress cases<br/>State the conclusion and next check"]
```

*Figure 3-3 A verifiable error-diagnosis path. Restoring the correct parameters validates the causal chain; stress inputs test the limits of the conclusion.*

**Classroom exercise E05: Locate the error.** Two pipelines use the same original RAW. Their normalization stages match; at the demosaicing stage, the red and blue channels are swapped, and the WB and output stages differ thereafter. List two candidate causes, the first check, and a recovery test. Then discuss: why is the evidence weaker when all you see is a final image with a blue cast?

### 3.6.3 Graduate Discussion: When Are Operations Equivalent in Order?

Let <!-- inline-equation-source $`L`$ --><img src="../figures/equations/ch03-inline-72dfcfb0c470ac25.png" width="15" height="19" alt="L"> be a linear demosaicing operation with fixed phase and boundaries, applied independently to each color; let <!-- inline-equation-source $`D_{\mathrm{RAW}}`$ --><img src="../figures/equations/ch03-inline-554a956b60b46248.png" width="48" height="21" alt="D_{\mathrm{RAW}}"> multiply samples by a fixed gain according to their sampling color; and let <!-- inline-equation-source $`D_{\mathrm{RGB}}`$ --><img src="../figures/equations/ch03-inline-a9de35834ff2ceaa.png" width="45" height="20" alt="D_{\mathrm{RGB}}"> apply the corresponding fixed R, G and B gains to the output channels. If both green positions share a gain, and there is no clipping, rounding, or adaptive weighting, then:

<!-- equation-source
$$
L(D_{\mathrm{RAW}}x)=D_{\mathrm{RGB}}L(x)\tag{3-14}
$$
-->
<img src="../figures/equations/ch03-3-14.png" width="291" height="38" alt="Equation (3-14): L(D_{\mathrm{RAW}}x)=D_{\mathrm{RGB}}L(x)">

The reason is that every missing color is a weighted sum of samples of the same color: <!-- inline-equation-source $`\sum a_k(g_c x_k)=g_c\sum a_k x_k`$ --><img src="../figures/equations/ch03-inline-3327114afd4a545d.png" width="174" height="23" alt="\sum a_k(g_c x_k)=g_c\sum a_k x_k">. The observed samples also satisfy this relationship. Boundary extension must still use samples of the same color. When the two green gains differ, the weights depend on the image, or intermediate quantization is used, the conditions for this proof are not all met.

**Worked example 3-12: Clipping breaks equivalence.** A two-point neighborhood for estimating red contains 0.4 and 0.8, and the red gain is 2. Multiplying first and clipping to [0, 1] before averaging gives <!-- inline-equation-source $`(0.8+1)/2=0.9`$ --><img src="../figures/equations/ch03-inline-57bc4d994754a7c6.png" width="123" height="23" alt="(0.8+1)/2=0.9">; averaging first and then multiplying and clipping gives <!-- inline-equation-source $`\mathrm{clip}(0.6\times 2)=1`$ --><img src="../figures/equations/ch03-inline-9d22569f19119299.png" width="119" height="23" alt="\mathrm{clip}(0.6\times 2)=1">. The input and gain are the same; the difference comes from where the nonlinear constraint is applied.

**Reasoning and transfer.** Without clipping, both averaging/gain routes give 1.2. Clipping first changes one contributor and gives .9; clipping later gives 1. Transfer: remove clipping to verify equality, then explain why two different linear channel matrices still need not commute.

CCM and WB present another ordering issue: <!-- inline-equation-source $`MD`$ --><img src="../figures/equations/ch03-inline-7abcf6dac49247ef.png" width="35" height="19" alt="MD"> and <!-- inline-equation-source $`DM`$ --><img src="../figures/equations/ch03-inline-6a3aea19761ac823.png" width="35" height="19" alt="DM"> are generally not equal. Using <!-- inline-equation-source $`r=(0.4,0.3,0.1)`$ --><img src="../figures/equations/ch03-inline-b70b3e95a8d14205.png" width="121" height="23" alt="r=(0.4,0.3,0.1)">, the matrix in Equation (3-7), and fixed gains gives <!-- inline-equation-source $`MDr=(0.63,0.29,0.19)`$ --><img src="../figures/equations/ch03-inline-c1bb7c710393c253.png" width="175" height="23" alt="MDr=(0.63,0.29,0.19)">, <!-- inline-equation-source $`DMr=(0.615,0.305,0.16)`$ --><img src="../figures/equations/ch03-inline-c2510cafbecda72d.png" width="191" height="23" alt="DMr=(0.615,0.305,0.16)">. Therefore, “both operations are linear” does not prove that they commute. H07 and H08 should provide specific operators and counterexamples, not just state the conclusion.

### 3.6.4 From a Teaching Pipeline to a Qualcomm System

The floating-point sequence in this chapter serves explanation and verification; device implementations may fuse modules, use finite precision, run in parallel, or add adaptive processing. The English source text introduces modular ideas involving front ends/back ends and Frame/Node/Graph/Flow [1]. We first retain the stage contracts; complex graph engines and multi-frame management are covered in later chapters according to task.

Building on CH01, Qualcomm practice first establishes an offline reference, then checks the ISP's role, application requests and results, accessible parameters, and resource budget for the target platform. The system entry points follow the source list used throughout the book; this chapter does not claim that any particular device has a particular internal processing order or performance. Chapters 15—17 document the target device, software version, and interface; the experiments in this chapter do not prove device power consumption, latency, or real-world color accuracy.

**Worked example 3-13: Device example—manually calculate one normalization step from RAW code values.** In an illustrative Camera2 RAW scenario, each RAW image must be associated with its capture result, which contains frame-level keys such as `SENSOR_EXPOSURE_TIME` and `SENSOR_SENSITIVITY` [Public documentation]; however, intermediate values for the ISP's internal stages between RAW code values and the final JPEG are not exposed through result metadata [Public documentation]. Therefore, following the data domain of 3.1, we can only manually calculate the same step externally for a known code value. Take a red sample with raw code value 1000 DN, black level 64 DN, and white level 4095 DN [Teaching example values]; subtracting black and normalizing gives (1000−64)/4031 ≈ 0.232200. Measurement boundary: 64 and 4095 are teaching settings; the actual black and white levels must be obtained from the applicable camera characteristics and available per-frame metadata, while the sample representation must be checked against the RAW format and layout. ISP internal values can only be checked on the target device using the device procedures in Chapters 15–17 and their labs. Classroom question: Why can't this 0.232200 be inferred from R1's final JPEG alone?

## Chapter Summary and Comprehension Check

An interpretable ISP starts with clearly specified inputs. Black subtraction and shadow correction modify existing samples; demosaicing estimates missing colors; fixed WB and CCM adjust channels in a clearly specified linear domain; filtering and sharpening modify local structure; tone, range limiting, encoding, and quantization determine the output representation. Stage data and parameters together support error localization; the final image is only part of the evidence.

After studying this chapter, answer the following without looking at the text:

1. What estimates does demosaicing add, and which outputs come from the original samples?
2. Which data-domain, color, and output conventions must be fixed before comparing two RGB arrays?
3. At which stage does an error first appear, and what conclusions can the current evidence support?

## Homework

Undergraduates complete H01—H06; graduate students complete the basic comprehension check and add H07—H08. For each diagnostic or research question, specify a test that can be carried out.

**H01 Concepts: Five representations.** For Bayer RAW, sensor-linear RGB, target-linear RGB, encoded RGB, and Y′CbCr, specify the meaning of each channel and the necessary conventions. Explain why identical numerical values do not guarantee identical color or brightness.

**H02 Calculation: From Bayer to fixed WB.** Use Part A of L03, with RGGB, black level 64, and white level 4095, to manually calculate the bilinear linear RGB at (2, 2), then multiply by the WB gains <!-- inline-equation-source $`(1.5,1,2)`$ --><img src="../figures/equations/ch03-inline-f4711d95ddef1baa.png" width="68" height="23" alt="(1.5,1,2)">. Specify the coordinates, neighborhood, scale, and known and estimated components. You may use formulas from the main text, but complete the calculation independently.

**H03 Calculation: Shadow gain and noise.** The signal at the corner after black subtraction is 100 DN, its noise standard deviation is 5 DN, and the shadow gain is 2. Ignoring quantization and clipping, calculate the output signal, standard deviation, variance, and SNR. Explain what conclusions can be supported by the increase in brightness.

**H04 Concepts: Operations and parameter sources.** Distinguish fixed WB, AWB, CCM, tone mapping, and output encoding, and describe the input domain, function, and parameter source for each as presented in this chapter. Identify which are estimation problems and which execute a given rule.

**H05 Diagnosis: Three symptoms.** For an incorrect black level, incorrect Bayer phase, and excessive sharpening, respectively, propose an expected symptom, one other possible cause, and one stage check that can distinguish them. Explain the limitations of looking only at the final image.

**H06 Design: Single-module comparison.** Choose one of the following modules: hot-pixel correction, shadow correction, denoising, or sharpening. Design a baseline and a single change. Fix the input, all other parameters, cropping, and display; specify stage statistics, evaluation regions, success criteria, and one failure case. If you do not run the experiment, state the conclusions as to be tested.

**H07 Research: The position of fixed WB.** Under the conditions of fixed same-color linear interpolation, shared green gain, no clipping, and infinite precision, analyze the relationship between RAW-domain WB and WB after demosaicing. Then use a specific example involving clipping, rounding, or adaptive weights to test the difference, specifying the boundaries and operators.

**H08 Research: Two quantization positions.** Compare “quantization after sensor-linear RGB” and “quantization after output encoding” in the same minimal ISP. Specify the 8-bit scale, range limiting, <!-- inline-equation-source $`\lfloor t+0.5\rfloor`$ --><img src="../figures/equations/ch03-inline-7270e39c0186823b.png" width="65" height="23" alt="\lfloor t+0.5\rfloor"> rounding, and any necessary inverse transform. Use shadows, color patches, and edges as fixed inputs, and evaluate errors in the linear target domain. Analyze whether the result transfers to another set of sensor parameters; do not directly subtract integers from two different data domains.

## Lab L03: Minimal ISP and Stage-by-Stage Error Diagnosis

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 03: [`isp.py`](../companion/chapter_03/isp.py) (bilinear demosaicing, sRGB transfer encoding, and stage-inspectable minimal ISP) building on [`sensor.py`](../companion/chapter_02/sensor.py). Run: `PYTHONPATH=english python3 -m companion.chapter_03.isp --output /tmp/ch03-isp`.

This experiment takes approximately 3 hours. Use pen and paper to check arrays, and run synthetic scenes on an ordinary computer. The program uses only the Python 3 standard library; no camera, SDK, image library, or downloaded data is needed. Predict first, then run the baseline, and finally change just one item. The reference program directly provides the rules; students must still check the sampling, interpret differences, and report failure cases.

### L03.1 Two Deterministic Teaching Inputs

**Part A: 4×4 array.** Data ID: `CH03-L03-A-V1`. 12-bit unpacked integers, RGGB, black level 64, white level 4095, row-major order, with row and column coordinates starting at 1.

| Row / Column | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| 1 | 320 | 512 | 336 | 520 |
| 2 | 508 | 190 | 516 | 196 |
| 3 | 304 | 504 | 328 | 524 |
| 4 | 500 | 184 | 512 | 190 |

*Table 3-4 L03 manual-calculation input; compared with CH02-L02-V1, only (3, 3) and (4, 4) are changed. First check unsaturated interior points.*

For the stress comparison, restore (3, 3) to 4095 and (4, 4) to 58, retaining the two special samples of CH02. The former records original saturation; the latter records a value below the black level. These two labels alone do not automatically qualify a sample for the hot-pixel list. Students should recalculate the affected interior points and explain the limitations of the reference interpolation.

**Part B: 64×64 synthetic scene.** Data ID: `CH03-L03-B-V1`. The table uses coordinates starting at 0 and half-open ranges to define the ideal sensor-linear RGB <!-- inline-equation-source $`S(y,x)`$ --><img src="../figures/equations/ch03-inline-2ddf56848989b12c.png" width="52" height="23" alt="S(y, x)"> at each position. Sample RGGB starting from the upper left; the pixels are not photographs of people, but a test scene for separately examining shadows, color, edges, and high-frequency failure cases.

| Region | Coordinate conditions | Ideal sensor RGB |
|---|---|---|
| Dark neutral | y < 24, x < 16 | (0.008,0.012,0.006) |
| Midtone neutral | y < 24, 16 ≤ x < 32 | (0.08,0.12,0.06) |
| Color patch | y < 24, 32 ≤ x < 48 | (0.20,0.06,0.025) |
| Bright color patch | y < 24, 48 ≤ x < 64 | (0.50,0.15,0.075) |
| Slanted edge | 24 ≤ y < 48 | If x < y, (0.04,0.06,0.03); otherwise, (0.4,0.6,0.3) |
| One-pixel-wide stripes | y ≥ 48, x < 32 | Even columns (0.04,0.06,0.03), odd columns (0.4,0.6,0.3) |
| High-gain color patch | y ≥ 48, x ≥ 32 | (0.8,0.15,0.05) |

*Table 3-5 Reproducible scene definition. The stripes deliberately challenge the color-sampling assumption, while the high-gain patch is used to distinguish raw saturation from processing over-range.*

Let the sampled color at this position be <!-- inline-equation-source $`c(y,x)`$ --><img src="../figures/equations/ch03-inline-60ac7e0f01e78316.png" width="48" height="23" alt="c(y, x)">, and construct the raw code value:

<!-- equation-source
$$
\begin{aligned}
\delta(y,x)&=((17y+13x)\bmod 5)-2\\
v(y,x)&=\mathrm{clip}_{[0,4095]}\bigl(64+\lfloor 4031\,S_c(y,x)+0.5\rfloor+\delta\bigr)
\end{aligned}\tag{3-15}
$$
-->
<img src="../figures/equations/ch03-3-15.png" width="498" height="67" alt="Equation (3-15): \begin{aligned} \delta(y, x)&amp;=((17y+13x)\bmod 5)-2\\ v(y, x)&amp;=\mathrm{clip}_{[0,4095]}\bigl(64+\lfloor 4031\, S_c(y, x)+0.5\rfloor+\delta\bigr) \end{aligned}">

<!-- inline-equation-source $`\delta`$ --><img src="../figures/equations/ch03-inline-d203ba01eef4198c.png" width="12" height="20" alt="\delta"> is a fixed-period perturbation from −2 to 2 DN, **not a Poisson–Gaussian random sample**. L03 shares CH02’s black and white levels and normalization scale. Use this deterministic input to check processing and diagnosis; do not use it to estimate real noise parameters. There is no random seed; the reproduction record should state “deterministic coordinate formula.”

The complete ideal RGB is known. The synthetic target reference is <!-- inline-equation-source $`z_{\mathrm{ref}}(y,x)=MD\,S(y,x)`$ --><img src="../figures/equations/ch03-inline-a88d2754117cff46.png" width="165" height="23" alt="z_{\mathrm{ref}}(y, x)=MD\, S(y, x)">, with no Bayer sampling or interpolation. It is used in the linear target domain for absolute-error comparison; the display reference is then passed through the exact same identity tone mapping, range limiting, sRGB encoding, and rounding as the output. This reference represents only the generative model used in this experiment and does not replace ground truth for real photographs.

### L03.2 Fixed workflow and execution

The baseline configuration is `b=64, w=4095, phase=RGGB, D=diag(1.5,1,2)`, and the CCM is given by Equation (3-7). Demosaicing uses Table 3-2 and the mirror boundary of 3.3.3. There is no intermediate clipping; after identity tone mapping, clipping to [0, 1] is applied only at the output. The program records raw DN, normalized Bayer, demosaiced RGB, WB, CCM, encoded RGB, and quantized output.

These commands are an instructor demonstration of the preserved mirror-boundary program. Use new output directories. Students implement L03.5; they do not submit a complete supplied reference as their own work:

```bash
python3 book/instructor/legacy/ch03_l03.py baseline results/baseline
python3 book/instructor/legacy/ch03_l03.py wrong_black results/wrong_black
python3 book/instructor/legacy/ch03_l03.py wrong_phase results/wrong_phase
```

Undergraduates should choose one erroneous setting as the main comparison; the other is optional. `wrong_black` changes only the processing black level to 80, leaving the white level at 4095; `wrong_phase` changes only the processing phase to BGGR. The generated input always remains RGGB data with black level 64, and the reference also remains unchanged. Do not regenerate a “matching reference” for the erroneous configuration.

The complete mirror-boundary demonstration is distributed to instructors. Assessed functions and independent checks are specified in L03.5; executing a reference is preparation, not a completed student implementation.

### L03.3 Predict first, then evaluate

Suggested time for each step: contract and prediction, 20 minutes; hand calculations and baseline run, 60 minutes; stage records, 25 minutes; single-setting error ablation, 35 minutes; evaluation and report, 40 minutes; 180 minutes total.

1. **Contract and prediction.** State the input, processing parameters, and stage domains. Choose one error, predict the dark-region, color, or edge behavior before seeing the results, and identify the stage where a difference is most likely to appear first.
2. **Hand calculations and baseline.** Check the two interior points (2, 2) and (2, 3) from Part A; run Part B. Check that the observed channel is preserved, the mirror boundary preserves color, and the configuration agrees with the formulas.
3. **Stage records.** Read `stages.csv` and the pixel CSV for the selected stage. The program sample coordinates `(y=2, x=2)` start from 0, that is, written as (3, 3); do not confuse these with the written (2, 2) in Part A. Per-channel values can be checked directly in the CSV for each stage.
4. **Single-setting ablation.** Compare `config.json`, confirming that the input hash is identical, the generation parameters and reference are unchanged, and only one processing setting differs. Find the first stage at which a difference appears; restore the baseline configuration, rerun in a new directory, and verify the restoration.
5. **Evaluation and failures.** Examine the five predefined ROIs, and report target-linear MAE and a same-crop display comparison. Check stripe failure and processing over-range in the high-gain patch, then use the stress test in Part A to explain raw saturation.

Mean absolute error (MAE) in the target linear domain is defined as follows:

<!-- equation-source
$$
\mathrm{MAE}_\Omega=\frac{\sum_{p\in\Omega}\sum_{c=R,G,B}\lvert z_c(p)-z_{\mathrm{ref},c}(p)\rvert}{3\lvert\Omega\rvert}\tag{3-16}
$$
-->
<img src="../figures/equations/ch03-3-16.png" width="432" height="67" alt="Equation (3-16): \mathrm{MAE}_\Omega=\frac{\sum_{p\in\Omega}\sum_{c=R, G, B}\lvert z_c(p)-z_{\mathrm{ref}, c}(p)\rvert}{3\lvert\Omega\rvert}">

<!-- inline-equation-source $`\Omega`$ --><img src="../figures/equations/ch03-inline-d6aef031749de4a7.png" width="16" height="20" alt="\Omega"> denotes the ROI at the same coordinates. Both <!-- inline-equation-source $`z`$ --><img src="../figures/equations/ch03-inline-594e519ae499312b.png" width="12" height="15" alt="z"> and the reference are in the **target linear domain without output clipping**; the scale is dimensionless and is defined by Equation (3-1) and the teaching transformation. The program uses the ROIs in Table 3-6, which must not be changed temporarily depending on whether the results look good. Interpret the unclipped linear error and display loss for the high-gain patch separately.

| ROI | y range | x range | Main check |
|---|---|---|---|
| dark | [4,20) | [4,12) | Dark-region bias and fixed perturbation |
| neutral | [4,20) | [20,28) | Channel relationships in the neutral patch |
| edge | [28,44) | [28,44) | Interpolation error across the slanted edge |
| texture | [52,60) | [4,28) | One-pixel stripes and failure of color sampling |
| high_gain | [52,60) | [36,60) | Difference between raw non-saturation and output clipping |

*Table 3-6 Fixed ROIs; coordinates start from 0, and intervals are left-closed, right-open.*

The negative-value/over-range ratio in `stages.csv` is calculated by **number of components**; at the RAW stage, the denominator is the number of samples, and at the RGB stage, it is the total number across the three channels. The raw saturation mask is stored separately in `sensor_saturated.csv`. Thus, even a “ratio” requires specifying its denominator and the stage at which it occurs.

The PPM comparison uses the same viewer, the same scaling, and a display crop at the same coordinates; output color assumptions are given in the configuration. Errors must come from actual execution on the given input; fabricated, attractive comparisons cannot substitute for run records. Without an image viewer, pixel CSVs, ROI errors, and row profiles can support numerical diagnosis; if the images have not yet been viewed, clearly state that this evidence is incomplete.

### L03.4 Submission, differentiation, and grading

Submit a 2—3-page Markdown report, with your assigned-stage implementation and reproduction commands, configuration, input hash, stage table, ROI errors, same-crop comparison or an explicit numerical alternative, one error and restoration test, and one failure/stress case. The paper-and-pencil route first completes Part A and the stage-record diagnosis; the program route completes image comparison for the synthetic scene.

```markdown
# L03 Minimal ISP Diagnostic Report

## Problem and prediction
Which error was selected, which regions are predicted to change, and at which stage will the first difference appear?

## Input and contract
Data ID, input hash, coordinates, black and white levels, phase, domains, and parameter sources.

## Baseline and single change
Python and code versions, run command, full configuration, and hand-calculation checks.

## Evidence
Stage records, fixed ROIs, linear MAE, same-crop comparison, and restoration test.

## Failures and limitations
Stripes, output clipping, or stress sampling; which conclusions apply only to the generative model.
```

Grading: problem and prediction 15%; baseline and numerical correctness 25%; records and reproducibility 20%; ablation and evaluation evidence 25%; failures and limitations 15%. Interpolation error remains even after parameter restoration; do not treat “not reduced to zero” as direct evidence that the correction was ineffective. Compare the restored erroneous setting with the limitations inherent in the baseline.

Undergraduates may choose one extension task: add a labeled red defective pixel in a smooth region and replace it using a same-color neighborhood; add one known spatial falloff to synthetic RAW, then correct it using Equation (3-2); or compare no filtering with one type of filtering or unsharp masking at a fixed linear RGB stage. For each task, provide the degradation rule, insertion stage, and an independent comparison, while keeping the reference definition consistent.

Graduate students may replace basic repeated operations with sequential or quantization experiments, but must still submit the shared contract and stage evidence. For H08, if quantization is applied in the middle of the workflow, convert the quantized values back to the original linear scale before continuing; if output quantization error is used, first invert the corresponding transfer function to map it back to the comparison domain. Additional research effort is arranged according to the project.

### L03.5 Assessed stages and RAW transfer

Implement demosaic(mosaic, pattern), encode_srgb(linear) and process(codes, black, white, cfa, gains, matrix) in [the student ISP interface](../companion/chapter_03/isp.py), reusing CH02 normalization. Return normalized mosaic, raw validity, camera RGB, balanced RGB, target-linear RGB and displayed RGB. Use normalized convolution from 3.3.5 and no intermediate range clipping. The matrix is M·rgb for column vectors, or row-array rgb·Mᵀ.

Begin with Part A and reproduce its two interior points independently. Example 3-4 is a short demonstration. Test all four CFA phases on constant-color inputs, preserve measured samples, check M on basis vectors and encoding at 0.0031308. Keep raw saturation and processing over-range separate.

Transfer one observed flat crop from the [RAW card](../data/teaching/raw-v1/DATA-CARD.md): BGGR, black 64, white 1023, 16-bit storage. Unit gains/identity matrix yield an uncalibrated preview, not physical color truth. For an unfamiliar case, change crop parity and unequal phase black levels, or clip one diagonal sample; state which estimates lose support.

Submit implementation, configuration, hashes, stage samples, boundary tests, phase fault/recovery and fixed-region results. This supports T05-A/B/C/D. The preserved Part B scene uses mirror extension; compare it only under that declared boundary, or rerun the same input/reference under a newly declared variant. A silent boundary switch is a second intervention.

Normalization, demosaicing, gains/matrix and encoding form the baseline. DPC, LSC, denoising and sharpening remain separately specified extensions; their discussion does not mean the baseline already executes them.

## Project Starting Point: Minimal ISP Data Contract and Diagnostic Card

Expand the input contract in CH02 into a one-page processing contract: input stage, module order, boundaries, sources of WB and CCM parameters, domains and ranges at each stage, tone mapping, output encoding and rounding, records of raw saturation and processing clipping, and one example of error localization.

Use this card in P01 to establish the offline processing workflow for an interpretable camera, and in P04 to record the traditional baseline. CH06 continues with parameter estimation and color science, CH07 continues with evaluation, CH08 and CH09 continue with HDR and denoising on explicitly defined data domains, and CH14 continues with learning-based ISP. Before porting to a device, target platform and interface verification for CH15—CH17 is also required.

## Key Terms

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Image signal processing/ISP | Image signal processing | The traceable pipeline from sampling to output in this chapter |
| Black level correction/BLC | Black level correction | Removes input bias and specifies the processing state |
| Defective pixel correction/DPC | Defective pixel correction | Replaces abnormal samples based on defect criteria |
| Lens shading correction/LSC | Lens shading correction | Per-channel spatial gain correction |
| Demosaicing | Demosaicing | Estimates the missing colors at each position |
| Sensor-linear RGB | Sensor-linear RGB | Linear signal representation in sensor channels |
| White balance/WB | White balance | Applies the given channel gains in this chapter |
| Auto white balance/AWB | Auto white balance | Estimates parameters from the scene; CH06 elaborates |
| Color correction matrix/CCM | Color correction matrix | Channel mixing and target transformation in the linear domain |
| Unsharp masking | Unsharp masking | Adds the difference between the signal and a smoothed result |
| Output transfer function | Output transfer function | Relationship between target linear and encoded channels |
| Clipping, quantization | Clipping, quantization | Range limiting and representation at discrete levels |
| Ablation | Ablation | Changes or removes one item while holding all other conditions fixed |
| Mean absolute error/MAE | Mean absolute error | Average absolute difference in the declared domain and ROI |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*. Local English-language manuscript, Chapter 3, *Image Signal Processor ISP*. Historical topic source; the English draft adds staged implementation, checked examples and evidence conventions.

[2] International Color Consortium. *sRGB — Three Component Color Encoding Registry*. Primaries, D65 white point, and piecewise transfer function; Equations (3-10) in this chapter are checked against it. See also the ICC’s *Specification of sRGB*.

[3] MALVAR H S, HE L W, CUTLER R. *High-quality linear interpolation for demosaicing of Bayer-patterned color images*. ICASSP, 2004, pp. 485—488. Sections 1 and 2 of the paper are used to check bilinear rules, edge artifacts, and improvement approaches; this chapter does not use its performance figures or implement its 5×5 method.

[4] Android Open Source Project. *NdkCameraMetadataTags.h*, fixed commit `a22528a`. The color correction modes specify four-channel gains in the Bayer domain and the convention for a 3×3 matrix after demosaicing. This chapter does not implement device control; device support is verified in the platform chapter.

[5] ITU-R. *Recommendation BT.601-6*, 2007, §2.5.1—2.5.3. Luma/chroma construction of nonlinear components and limited-range quantization. This edition is explicitly used here as the source for the teaching formulas; it is not described as the latest standard.

For specific URLs, consulted sections, and editorial treatment of external sources, see [the source card for this chapter](../editorial/ch03-source-card.md). Classroom and lab answer keys are in the separate [Teacher Preparation Notes](../teacher/ch03-notes.md).
