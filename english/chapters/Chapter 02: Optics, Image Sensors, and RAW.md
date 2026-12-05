# Chapter 02: Optics, Image Sensors, and RAW

This chapter answers an apparently simple question: Why do two low-light images with similar average brightness differ in noise and detail? To answer it, we need to follow the path of light. The lens determines how much light reaches the sensor and with what geometry. The sensor converts photons into electrons and then into digital code values. A RAW file records these values, but they have physical meaning only together with the black level, white level, layout, and exposure metadata. Finally, noise means that the same average brightness can carry different amounts of information. This chapter establishes a simplified mathematical model of this chain, which is the common foundation for Chapter 3 on the ISP, Chapter 5 on automatic exposure, and Chapter 9 on multi-frame denoising.

**Learning objectives**

After completing this chapter, you should be able to:

1. Explain the simplified process from photons to digital code values, distinguishing exposure time, analog gain, digital gain, and display brightness.
2. Correctly normalize RAW code values using the black level, white level, bit depth, Bayer layout, and metadata, and explain the units and applicable conditions of each quantity.
3. Calculate SNR and dynamic range using a Poisson–Gaussian noise model, and determine when the simplified model is insufficient to explain observed phenomena.

**Prerequisites and scope.** Complete Chapter 1 and the array/data diagnostic. Core discussion is estimated at 2 hours, L02 arithmetic at 2 hours and measured transfer at 1–2 hours; student timings remain unobserved. The core uses a linear, unsaturated observation model. Advanced work examines fitting uncertainty, correlation and model rejection.

Reading this chapter requires basic concepts of expectation and variance, as well as trigonometric and logarithmic operations; no background in optics or semiconductors is required. Sections marked “Graduate discussion” are for analyzing model assumptions and estimation bias. The parameters in this chapter (focal length, pixel pitch, full-well capacity, conversion gain, etc.) are teaching assumptions intended to make the calculations reproducible, not specifications for any particular phone or sensor.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_02/`](../companion/chapter_02/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_02)) — core modules [`raw_data.py`](../companion/chapter_02/raw_data.py), [`sensor.py`](../companion/chapter_02/sensor.py); lab runner [`run_lab_l02.py`](../companion/chapter_02/run_lab_l02.py); device capture and analysis [`analyze_ch02.py`](../companion/chapter_02/analyze_ch02.py) and [`capture_ch02.py`](../companion/chapter_02/capture_ch02.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch02_p26/`](../data/captures/ch02_p26/) — lightweight summaries, CSVs, and metadata from the Qualcomm `p26` reference phone; read the [Chapter 2 real-device report](../data/captures/ch02_p26/CH02_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 2 dataset folder (`ch02_p26`)](https://drive.google.com/drive/folders/1YPYGoAM_I2UE_sb-fslUjiK2MhoxOzvN) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 2.1 Focal Length, Aperture, Depth of Field, Diffraction, and Sampling

### 2.1.1 Thin Lenses, Focal Length, and Field of View

Real phone lenses consist of multiple lens elements. To clarify the geometry, we first model an ideal thin lens: the object distance is $`s`$, the image distance is $`s'`$, and the focal length is $`f`$; the three satisfy:

$$
\frac{1}{f}=\frac{1}{s}+\frac{1}{s'}\tag{2-1}
$$

When the object is very far away, $`1/s`$ approaches 0, and the image falls near the focal point; as the object moves closer, the image distance increases, and the lens must move relative to the sensor to focus.

**Worked example 2-1: How much does the lens move to focus?** Take $`f = 5\,\mathrm{mm}`$ and object distance $`s = 1000\,\mathrm{mm}`$. From Equation (2-1), we get $`s' = 1/(1/5 - 1/1000) \approx 5.025\,\mathrm{mm}`$. Compared with focusing at infinity, the image distance increases by only about 0.025 mm, or 25 µm. The magnification of the image is $`s'/s \approx 0.005`$. This shows that the lens displacement required for phone focusing is very small, which is also why actuator position, latency, and calibration require precise handling in Chapter 4.

The range visible to the sensor is described by the field of view (FOV). Let the sensor dimension in a given direction be $`d`$; in that direction (Equation (2-2)):

$$
\mathrm{FOV}=2\arctan\!\left(\frac{d}{2f}\right)\tag{2-2}
$$

Take $`d = 6.4\,\mathrm{mm}`$ (an assumed teaching value for sensor width): when $`f = 5\,\mathrm{mm}`$, the FOV is about 65.2°; when $`f`$ doubles to 10 mm, it is about 35.5°. Conversely, with a larger sensor, a longer focal length is needed to obtain the same field of view; the two change in the same proportion. When comparing the “focal lengths” of different cameras, the sensor size must also be specified, which is why “equivalent focal length” is commonly used to indicate the same field of view.

### 2.1.2 F-number, Light Reaching the Sensor, and Exposure

Let the lens entrance pupil diameter be $`D`$; the F-number is defined as $`N = f / D`$. For distant objects, illuminance on the image plane is approximately proportional to $`1/N^2`$. Therefore, with all other conditions equal, changing the aperture from F/1.8 to F/2.5 makes the light on the image plane $`(1.8/2.5)^2 \approx 0.52`$ of its original amount, about one stop less. To obtain the same signal, exposure time must be multiplied by about 1.93. Here, “about one stop” means $`\log_2(1.93) \approx 0.95`$.

This relationship describes light per unit area only. The number of photons collected by a pixel also depends on pixel area, exposure time, and transmittance; these are discussed further in Section 2.2. The apertures of most main phone cameras are fixed, so exposure is adjusted mainly through exposure time and gain, which Chapter 5 discusses specifically.

### 2.1.3 Depth of Field and Circle of Confusion

When focused on a plane at distance $`s_0`$, points at other distances form circles of confusion of a certain size on the image plane. For a thin lens, the approximate diameter $`b`$ of the circle of confusion is:

$$
b=\frac{f^{2}}{N\,(s_0-f)}\cdot\frac{\lvert s-s_0\rvert}{s}\tag{2-3}
$$

When $`b`$ is less than some acceptable circle-of-confusion diameter $`c`$, we consider the point “sufficiently sharp.” The range of object distances that satisfies this condition is the depth of field. $`c`$ is not a physical constant; it depends on viewing conditions and the task. In engineering, it is often taken as one to two pixel pitches. Introducing the hyperfocal distance $`H = f^2/(N c) + f`$, the near and far limits when focusing at $`s_0 < H`$ are:

$$
D_n=\frac{s_0(H-f)}{H+s_0-2f},\qquad D_f=\frac{s_0(H-f)}{H-s_0}\tag{2-4}
$$

**Worked example 2-2: Close-range depth of field and background blur.** Take $`f = 6\,\mathrm{mm}`$, $`N = 1.8`$, and assume $`c = 5\,\mu\mathrm{m} = 0.005\,\mathrm{mm}`$. Then $`H = 36/(1.8 \times 0.005) + 6 \approx 4006\,\mathrm{mm}`$. When focused at $`s_0 = 1000\,\mathrm{mm}`$, Equation (2-4) gives $`D_n \approx 801\,\mathrm{mm}`$ and $`D_f \approx 1331\,\mathrm{mm}`$, with a depth of field of about 0.53 m. If the background is at 2 m, Equation (2-3) gives a circle-of-confusion diameter of about 10 µm, twice $`c`$; if the pixel pitch is 1 µm, the background point spreads to a width of about 10 pixels. When $`s_0 \ll H`$, the depth of field can be approximated as $`2 N c s_0^2 / f^2`$; in this example, it is about 0.50 m, close to the exact value.

This helps explain the conditions under which “a larger sensor has a shallower depth of field.” Keep the field of view and F-number constant. If the sensor size increases by a factor of $`k`$, the focal length also increases by a factor of $`k`$. If the acceptable circle of confusion is also enlarged by $`k`$ (to keep the same viewing effect), depth of field shrinks approximately by a factor of $`1/k`$. This conclusion depends on the same field of view, F-number, and viewing conditions. It should not be shortened to “the larger the sensor, the better.” Phone bokeh does not depend on optics alone; Chapter 11 discusses bokeh synthesized using depth and segmentation.

### 2.1.4 Diffraction, Pixel Pitch, and Sampling

Light is a wave, and passing through a finite aperture produces an Airy disk. For an ideal aberration-free lens with wavelength $`\lambda`$ and F-number $`N`$, the radius of the first dark ring of the Airy disk is given by Equation (2-5):

$$
r=1.22\,\lambda N\tag{2-5}
$$

Take $`\lambda = 0.55\,\mu\mathrm{m}`$ and $`N = 1.8`$; then $`r \approx 1.21\,\mu\mathrm{m}`$, which is close to the pixel pitch of about 1 µm commonly found in modern phones. This shows that continuing to shrink pixels does not necessarily yield more optical detail.

It is clearer to express this in terms of frequency. The cutoff spatial frequency of an ideal diffraction-limited lens for incoherent light is $`1/(\lambda N)`$; the Nyquist frequency of a pixel sampling grid with pitch $`p`$ is $`1/(2p)`$. Equating the two gives Equation (2-6):

$$
p=\frac{\lambda N}{2}\tag{2-6}
$$

For the example above, $`1/(\lambda N) \approx 1010`$ cycles/mm; when $`p = 1\,\mu\mathrm{m}`$, the Nyquist frequency is 500 cycles/mm, so the frequency transmitted by the lens exceeds what the sampling grid can represent. Only when $`p \approx 0.50\,\mu\mathrm{m}`$ are the two equal. This comparison has two implications. First, the diffraction limit and the Nyquist frequency are different concepts and have the same value only when $`p = \lambda N/2`$. Second, real lenses have aberrations, defocus, and manufacturing errors, and contrast drops well below the cutoff frequency, so the usable resolution is usually lower. The description of how lens contrast declines with frequency (the modulation transfer function, MTF) is used to evaluate sharpness in Chapter 7.

Details above the Nyquist frequency do not simply disappear; they appear at a lower, false frequency, a phenomenon called aliasing.

**Worked example 2-3: An example of aliasing.** Consider the one-dimensional signal $`\cos(2\pi \times 0.75 \times n)`$, where $`n`$ is the pixel index and the frequency is 0.75 cycles/pixel, above the Nyquist frequency 0.5. The sampled values at $`n = 0, 1, 2, 3`$ are $`1, 0, -1, 0`$. The signal $`\cos(2\pi \times 0.25 \times n)`$, with a frequency of 0.25 cycles/pixel, has exactly the same values at these positions. From these samples alone, the two signals cannot be distinguished. This is the same kind of problem as “multiple signals correspond to the same observation” in Worked example 1-4 of Chapter 1.

A point-spread function (PSF) describes how a point contributes to nearby sensor locations. Convolution combines those contributions before sampling; MTF describes the contrast transferred at each spatial frequency. A three-tap PSF [1/4, 1/2, 1/4] preserves a constant signal because its weights sum to one. On a periodic signal [0, 2, 0, 2], it produces [1, 1, 1, 1]: this alternation disappears before subsampling. The observation operator therefore contains blur as well as the sample grid. Chapter 13 adds regularization and multiple observations.

This discrete PSF is illustrative, not an Airy-disk model or measured lens MTF. Pixel integration and color-filter sampling add further filtering. Periodic wrap is used in this example, while the L02 RAW crop is a finite sensor region. A change of boundary policy changes the operator and must be recorded.

**Derivation and transfer for example 2-3.** At integer n, a whole extra cycle changes cosine by a multiple of 2π; the 0.75-cycle signal aliases to −0.25, whose cosine equals +0.25. This ambiguity continues across the integer grid. Transfer: would repeating identical sample locations resolve it, or must filtering/acquisition change?

For a Bayer sensor, red and blue are sampled only every other pixel in each direction, while green is sampled slightly more densely. Thus, different colors have different sampling frequencies and are prone to color moiré, which must be handled through demosaicing and post-processing in Chapter 3.

**Classroom exercise E01: Diffraction and pixels.** Use $`\lambda = 0.55\,\mu\mathrm{m}`$, taking $`N = 1.8`$ and $`N = 2.4`$ in turn, and calculate the Airy disk radius and $`\lambda N/2`$. Compare them with pixel pitches of 0.8 µm and 1.0 µm. State the conditions required for the conclusion to hold, and list the factors ignored in this section.

## 2.2 CMOS, Quantum Efficiency, Full-Well Capacity, and Readout

### 2.2.1 The Path from Light to Code Values

The path from light to digital code values can be divided into several steps, as shown in Figure 2-1. The lens focuses light onto the sensor. Each pixel’s photodiode converts photons into electrons, with a probability described by the quantum efficiency. The charge is read out and converted into a voltage, which is amplified and then converted into integer code values by an analog-to-digital converter.

```mermaid
flowchart LR
    L["Incident photons<br/>Φ·t"] -->|"Quantum efficiency η"| E["Number of photoelectrons n"]
    E -->|"Full-well capacity limit"| V["Charge→voltage<br/>Conversion gain"]
    V -->|"Analog gain"| A["Analog-to-digital converter ADC"]
    A -->|"Digital gain, black-level offset"| C["RAW code values"]
    E -.->|"Shot noise<br/>(Poisson)"| N1["Noise"]
    V -.->|"Read noise"| N1
    A -.->|"Quantization"| N1
```

*Figure 2-1: Simplified path from photons to RAW code values. Solid lines indicate signal; dashed lines indicate noise sources. The actual order and implementation of each stage vary by sensor.*

Equation (1-1) in Chapter 1 gives the mean number of photoelectrons $`\mu_e = \eta \Phi t`$. Quantum efficiency $`\eta`$ depends on wavelength; for a pixel with a filter, it also includes the filter’s transmittance. The relationship between electron count and code values can be written as:

$$
v=b+K\,n,\quad \text{ clipped to }[0,\,v_{\mathrm{white}}]\tag{2-7}
$$

$`v`$ is the code value, in DN (digital numbers); $`b`$ is the black level; $`n`$ is the electron count; $`K`$ is the total gain, in DN/electron, including conversion gain, analog gain, and digital gain. Equation (2-7) ignores quantization rounding and read noise.

### 2.2.2 Full-Well Capacity, Readout, and the Two Limits of Dynamic Range

Full-well capacity (FWC) is the maximum number of electrons a pixel can hold. Read noise is noise added during readout that is largely independent of light intensity; it is commonly expressed as an RMS value in electrons. You can imagine a pixel as a bucket of water: the bucket’s size limits the maximum signal it can record, while ripples at the bottom limit the minimum signal it can distinguish, as shown in Figure 2-2.

```mermaid
flowchart TB
    T["Upper limit: min( full-well capacity FWC, ADC limit / K )"]
    M["Usable signal range<br/>Dynamic range ≈ FWC / read noise"]
    B["Lower limit: read noise σr"]
    T --> M --> B
    G["Increase analog gain → K increases<br/>Electron count corresponding to ADC limit decreases"] -.-> T
```

*Figure 2-2: Pixel “bucket” illustration: the two limits of dynamic range.*

**Worked example 2-4: Gain and saturation point.** Take white level 4095 and black level 64; the available ADC range is then 4031 DN. Let $`\mathrm{FWC} = 10{,}000 \mathrm{e^-}`$ and base gain $`K = 0.4\,\mathrm{DN}/\mathrm{e^-}`$; then the ADC saturates at $`4031/0.4 \approx 10{,}077 \mathrm{e^-}`$, close to the FWC, so the upper limit is about 10,000 e⁻. If analog gain is increased by a factor of 4, $`K = 1.6\,\mathrm{DN}/\mathrm{e^-}`$, and the ADC saturation point falls to $`4031/1.6 \approx 2519 \mathrm{e^-}`$. Therefore, increasing gain makes the image brighter, but the pixel reaches the code-value ceiling with fewer photoelectrons.

CCD and CMOS sensors differ mainly in how they are read out. A CCD moves charge step by step to a shared output node. In CMOS, each pixel or group of pixels has its own amplifier and can be read out in parallel. This makes CMOS more suitable for high-speed, low-power phone sensors, and is related to the rolling shutter in Section 2.6. A back-illuminated sensor places the wiring behind the light-sensitive layer, so less of it blocks light on its way into the photodiode, which usually increases light collection. The size of the benefit depends on the pixel structure and wavelength; there is no universal value. Implementation details of readout and conversion gain are part of sensor design and are not covered in this chapter.

## 2.3 Concepts of Bayer, Binning, and Remosaic

### 2.3.1 Color Filter Array

Most phone sensors place red, green, and blue filters in front of the pixels, and each pixel records only one color. The most common arrangement is the Bayer array, with a period of 2×2, containing 1 red, 2 green, and 1 blue filters. Table 2-1 gives a 4×4 example with RGGB phase.

*Table 2-1: Bayer layout with RGGB phase. Green occupies half the pixels; red and blue each occupy one quarter.*

| Row / Column | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| 1 | R | G | R | G |
| 2 | G | B | G | B |
| 3 | R | G | R | G |
| 4 | G | B | G | B |

Phase—the color order in the upper-left 2×2 block—is part of the RAW data. Camera2 uses values such as RGGB, GRBG, GBRG, and BGGR to indicate the colors in the upper-left 2×2 block, and specifies that the value corresponds to the readout order [3]. Interpreting RGGB data as BGGR swaps the red and blue channels, producing an obviously color-shifted image. The other two missing colors at each location must be estimated from the neighborhood; this is demosaicing, discussed in Chapter 3.

### 2.3.2 Binning: Trading Resolution for SNR

Modern phone sensors have very small pixel pitches, so each individual pixel captures limited light. **Binning** combines adjacent pixels of the same color into one output sample. The output resolution decreases, while the amount of light represented by each sample increases. Combining can happen at different stages: combining in the analog charge domain adds the total signal and requires one readout; combining in the analog voltage or digital domain reads out several pixels and then adds them. The different numbers of readouts also affect how read noise influences the result.

**Worked example 2-5: Binning SNR depends on where the combining occurs.** Consider a uniform region in which each of 4 adjacent same-color pixels has an average of 100 photoelectrons, with read-noise variance 25 e⁻². Assume independent pixel noise, and ignore saturation and quantization.

- Single pixel: variance $`100 + 25 = 125`$, $`\mathrm{SNR} = 100/\sqrt{125} \approx 8.94`$.
- Charge-domain combining (one readout): signal 400, variance $`400 + 25 = 425`$, $`\mathrm{SNR} = 400/\sqrt{425} \approx 19.40`$, approximately 2.17 times that of a single pixel.
- Digital-domain combining (read out 4 times and then added): signal 400, variance $`400 + 4 \times 25 = 500`$, $`\mathrm{SNR} = 400/\sqrt{500} \approx 17.89`$, exactly 2 times that of a single pixel.

Therefore, “combining 4 pixels increases SNR by a factor of 2” holds only when read noise is small or when combining occurs in the digital domain; charge-domain combining can do better when read noise is significant. The tradeoff is that the number of output samples becomes one quarter of the original. This conclusion assumes that the scene is approximately uniform within the combined region. Otherwise, combining mixes different scene content, just as in the averaged-edge problem in Chapter 1.

**Derivation and transfer for example 2-5.** Independent variances add even when signals add coherently. One combined readout contributes 25 e⁻²; four contribute 100 e⁻². This explains the denominators instead of treating SNR gain as a mode-name property. Transfer: use read variance 4 e⁻² and compare the two combined SNRs; what happens as read noise tends to zero?

### 2.3.3 Remosaic: Rearranging the Array Layout

Some high-resolution sensors group 2×2 or more same-color pixels together (often called a four-in-one array), as shown in Table 2-2. This layout is convenient for binning, but at full-resolution output, the sampling positions of different colors differ from those of a standard Bayer array, so subsequent processing must handle them under the standard Bayer assumption. **Remosaic** rearranges the samples from this array into a standard Bayer pattern, requiring neighborhood interpolation to estimate values at some positions. Therefore, the full-resolution rearranged output is not equivalent to that of a native Bayer sensor with the same pixel pitch, and may exhibit artifacts and color errors.

*Table 2-2: Four-in-one same-color grouping layout (each 2×2 group has the same color). Binning combines each group; remosaic rearranges the full-resolution samples into a standard Bayer pattern.*

| Row / Column | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| 1 | R | R | G | G |
| 2 | R | R | G | G |
| 3 | G | G | B | B |
| 4 | G | G | B | B |

Some sources also call “reconstructing RGB for each pixel” remosaic. This book calls that process demosaicing (Chapter 3), and uses remosaic only to mean rearranging the array layout. Table 2-3 compares binning and remosaic.

*Table 2-3: Comparison of binning and remosaic. Their benefits are conditional, not unconditional conclusions.*

| Method | Purpose | Benefit | Cost and conditions |
|---|---|---|---|
| binning | Combine same-color pixels | Usually higher SNR per output sample; fewer pixels to read out, which may enable a higher frame rate | Lower resolution; benefit depends on the combining domain and read noise |
| remosaic | Convert the array to standard Bayer for full-resolution output | Retains more sampling positions | Requires interpolation and may produce artifacts and color errors |

Another layout-related issue is phase-detection autofocus (PDAF). Chapter 4 will discuss its principles; for now, it is sufficient to know that PDAF requires special pixels whose responses differ from those of ordinary pixels. These locations may require special handling in RAW data. We will return to this issue in Chapter 3 when discussing defective-pixel and defect correction.

**Classroom exercise E02: Conditions for binning.** For Worked example 2-5, change the read-noise variance to 4 e⁻², recalculate the SNR for all three cases, and answer: Does the advantage of charge-domain combining over digital-domain combining increase or decrease? State the conditions required for this conclusion.

## 2.4 Black and White Levels, Bit Depth, Layout, and Metadata

### 2.4.1 Code Values, Bit Depth, and Quantization

RAW code values are integers. A $`B`$-bit sensor can output integer values from $`0`$ to $`2^B - 1`$; 12-bit values range from 0–4095. Bit depth limits how finely code values can be represented, but it does not determine dynamic range. Dynamic range is set by the signal ceiling and the noise floor (Section 2.5); bit depth only provides enough numerical room to represent them. At lower bit depths, quantization itself introduces additional error; Section 2.5 provides an estimate.

### 2.4.2 Black Level, White Level, and Normalization

Even without light, the sensor's code value is not 0. Manufacturers typically add an offset so that negative noise fluctuations can also be recorded; this no-light code value is called the black level. The upper limit of the code values is called the white level. It corresponds to the point where the sensor saturates or its response becomes severely nonlinear, and is not necessarily equal to $`2^B - 1`$. Camera2 specifies this explicitly: the white level is “usually determined by the sensor bit depth, or by the point where the response becomes too nonlinear to be usable, ” and its default is the maximum value for 16 bits. The black level also varies with settings such as sensitivity; a fixed black-level pattern is only a rough approximation, and per-frame dynamic black levels or optical-black regions are recommended [3][4].

Convert code values into quantities proportional to the amount of light:

$$
x=\frac{v-b}{w-b}\tag{2-8}
$$

Here, $`v`$ is the code value, $`b`$ is the black level, and $`w`$ is the white level. The denominator is the usable range, not $`2^B`$.

**Worked example 2-6: Normalization.** 12-bit RAW, $`b = 64`$, $`w = 4095`$. The normalized value of code value $`v = 320`$ is $`(320 - 64)/(4095 - 64) = 256/4031 \approx 0.0635`$. If $`v/4095`$ is used incorrectly, the result is 0.0781, an overestimate of about 23%.

When a code value is below the black level, its normalized value is negative; for example, $`v = 50`$ gives $`-14/4031 \approx -0.0035`$. Do not immediately clip negative values to 0. In the absence of light, when the noise mean is 0, retaining negative values yields a mean close to 0. If values are first clipped to 0 and then averaged, the mean will be biased upward. For zero-mean Gaussian noise with standard deviation $`\sigma`$, the mean after clipping is $`\sigma /\sqrt{2\pi } \approx 0.40\sigma`$, which is about 0.80 DN for $`\sigma = 2\,\mathrm{DN}`$. This will cause bias in subsequent noise-parameter estimation and shadow processing. Values near the white level may be clipped and should be flagged rather than treated as reliable linear measurements.

**Derivation and transfer for example 2-6.** Subtracting b sets the zero; w−b scales usable signal. Keeping code 50 yields −14/4031. For the observed BGGR contract, code 320 gives 256/959. Transfer: which quantities must be matched before comparing these normalized values across exposures or sensors?

### 2.4.3 Storage Layout

RAW storage formats in memory or in a file vary, as does the amount of data. For $`4000 \times 3000`$, 12-bit RAW, tightly packed storage uses 12 bits per pixel. One frame is $`12{,}000,000 \times 1.5 = 18{,}000,000\,\mathrm{byte}`$, approximately 18 MB (decimal) or 17.2 MiB; if each pixel is stored in a 16-bit container, it uses 24,000,000 bytes. Row alignment, metadata, and temporary buffers are not included.

There is no single tightly packed format. The following is this book's teaching convention: store two 12-bit pixels, $`P_0`$ and $`P_1`$, in 3 bytes; $`B_0`$ is the upper 8 bits of $`P_0`$, and $`B_1`$ is the upper 8 bits of $`P_1`$. The lower 4 bits of $`B_2`$ are the lower 4 bits of $`P_0`$, and the upper 4 bits are the lower 4 bits of $`P_1`$. For byte `0x14 0x2A 0x8F`:

$$
P_0=\mathrm{0x14}\times16+\mathrm{0xF}=335,\qquad P_1=\mathrm{0x2A}\times16+\mathrm{0x8}=680
$$

For actual devices, the packing order, byte order, and row alignment are determined by the device documentation and must be checked before reading the data.

### 2.4.4 Metadata

Without metadata, RAW code values are just an integer matrix. Table 2-4 lists the information most needed in this chapter and the corresponding Camera2 fields [3][4]. Whether an actual device provides these fields and whether their values are accurate must be verified.

*Table 2-4: Information needed to interpret RAW and the corresponding Camera2 fields.*

| Information | Camera2 field | Consequence if missing |
|---|---|---|
| Array dimensions (may include black-calibration pixels) | `SENSOR_INFO_PIXEL_ARRAY_SIZE` | Cannot determine which pixels in the buffer are valid image data |
| Bayer phase | `SENSOR_INFO_COLOR_FILTER_ARRANGEMENT` | Channel colors are misaligned |
| Black level (fixed/per-frame) | `SENSOR_BLACK_LEVEL_PATTERN`/`SENSOR_DYNAMIC_BLACK_LEVEL` | Shadows are too bright or too dark; color cast |
| White level (fixed/per-frame) | `SENSOR_INFO_WHITE_LEVEL`/`SENSOR_DYNAMIC_WHITE_LEVEL` | Incorrect normalization scale and saturation detection |
| Exposure time (ns) | `SENSOR_EXPOSURE_TIME` | Cannot compare signal levels across frames |
| Sensitivity (ISO) | `SENSOR_SENSITIVITY` | Cannot determine the gain level |
| Noise-model coefficients | `SENSOR_NOISE_PROFILE` | Cannot directly use the device-provided noise estimate |
| Difference in start of exposure from row to row | `SENSOR_ROLLING_SHUTTER_SKEW` (ns) | Cannot estimate rolling-shutter distortion |

Note that ISO is a standardized sensitivity scale [4]; it does not directly specify how many code values correspond to each electron, so ISO cannot be used to infer $`K`$. Also, the requested exposure time and sensitivity may differ from the values actually used; use the values in the capture result instead. This is the same “request versus result” distinction emphasized in Chapter 1.

**Classroom exercise E03: Code-value normalization.** Given the following metadata: 12 bits, $`b = 64`$, $`w = 4095`$, RGGB. (1) Normalize code values 64, 320, 2000, and 4095; (2) explain the error in the normalized value of shadow code value 100 if the actual black level is 70 but the calculation uses 64; (3) list which missing metadata item would cause the “red channel” to be identified incorrectly.

### 2.4.5 A measured RAW contract and crop phase

The RAW crop teaching set describes 101 observed 32×32 center crops from local Vienna/P26 dark/flat captures. Source dimensions are 4096×3072, unsigned 16-bit storage, BGGR, black 64 DN and white 1023 DN. The usable denominator is 959 DN, not 65,535. Code 320 normalizes to 256/959 ≈ 0.26694. The 12-bit RGGB examples elsewhere remain a separate synthetic contract.

Each crop records source hash, requested/returned settings, timestamp and active-array origin. For BGGR, even/even x/y offsets retain BGGR; odd/even gives GBRG, even/odd gives GRBG and odd/odd gives RGGB. Shift the black-level 2×2 pattern too. The actual pack has equal black levels, but an unfamiliar exercise uses unequal values to expose indexing mistakes.

All 101 selected exposure/ISO and filename-timestamp associations agree with the sidecars. Median capture intervals across the four sets are 566–773 ms: sequential layout/noise captures, not a video-rate burst, stereo pair or color reference. The card states local distribution-evidence limitations and grants no publication rights.

## 2.5 Poisson–Gaussian Noise, SNR, and Dynamic Range

### 2.5.1 Two Main Types of Random Noise

In the imaging pipeline in Section 2.2, noise comes from different stages. Photon arrival is a random event. For a fixed mean number of photoelectrons $`\mu`$, the actual number of electrons $`n`$ approximately follows a Poisson distribution, whose variance equals its mean:

$$
\mathrm{Var}(n)=\mu\tag{2-9}
$$

This is shot noise, which comes from the light itself and cannot be eliminated by improving the circuitry. Read noise is independent of light intensity and is approximately zero-mean Gaussian, with variance $`\sigma_r^2`$ (units: e⁻²). When the two are independent, the total variance is $`\mu + \sigma_r^2`$, and the signal-to-noise ratio is:

$$
\mathrm{SNR}=\frac{\mu}{\sqrt{\mu+\sigma_r^{2}}}\tag{2-10}
$$

Here, SNR is the ratio of the signal mean to the total noise standard deviation, is dimensionless, and is commonly expressed in dB as $`20 \log_{10}(\mathrm{SNR})`$. Equation (2-10) has two limits: when $`\mu \ll \sigma_r^2`$, $`\mathrm{SNR} \approx \mu /\sigma_r`$, increasing linearly with the signal; when $`\mu \gg \sigma_r^2`$, $`\mathrm{SNR} \approx \sqrt{\mu }`$, increasing with the square root of the signal. The point where the two are equal is $`\mu = \sigma_r^2`$.

**Worked example 2-7: Why low-light scenes are harder to see.** Take $`\sigma_r^2 = 25`$ ( $`\sigma_r = 5 \mathrm{e^-}`$). Table 2-5 compares the SNR at 100 and 400 mean photoelectrons.

*Table 2-5: Comparison of SNR for 100 and 400 mean photoelectrons.*

| Mean number of electrons μ | Shot-noise-only SNR = √μ | SNR with read noise | Main noise source |
|---|---|---|---|
| 100 | 10.00 | 8.94 | Shot noise dominates, but read noise is also non-negligible |
| 400 | 20.00 | 19.40 | Shot noise dominates |

The signal increases by a factor of 4. Considering only shot noise, the SNR increases by a factor of 2. With read noise included, it increases by $`19.40/8.94 \approx 2.17`$, which is closer to linear, because read noise is a relatively large share of the noise in the shadows.

**Derivation and transfer for example 2-7.** Standard deviation, not variance, forms the denominator. Read variance contributes 25/125=20% of total at 100 electrons and 25/425≈5.9% at 400. Transfer: estimate the mean where shot and read variances are equal, then explain why the SNR ratio is not exactly two.

### 2.5.2 Mean–Variance Relationship in the Code-Value Domain

What is measured is the code value, not the number of electrons. From Equation (2-7), the mean and variance of the code values satisfy:

$$
m=K\mu,\qquad \mathrm{Var}(v)=K^{2}(\mu+\sigma_r^{2})=K\,m+K^{2}\sigma_r^{2}\tag{2-11}
$$

Here, $`m = \mathbb{E}[v] - b`$ is the mean after subtracting the black level. Code-value variance is a linear function of the mean, with slope $`K`$ (DN/e⁻) and intercept $`K^2 \sigma_r^2`$ (DN²). This relationship is the basis of the photon transfer curve and provides the basis for estimating $`K`$ and $`\sigma_r`$ in the experiment in this chapter, L02 [2][5]. This section assumes quantization noise is negligible: with a quantization step of 1 DN, its variance is approximately 1/12 DN². If $`K = 0.4`$, $`\sigma_r = 5 \mathrm{e^-}`$, the read-noise variance is $`0.4^2 \times 25 = 4\,\mathrm{DN}^2`$, and the quantization term is about 2%.

**Worked example 2-8: A mean–variance table.** Take $`K = 0.5\,\mathrm{DN}/\mathrm{e^-}`$, $`\sigma_r = 4 \mathrm{e^-}`$; then the intercept is $`0.25 \times 16 = 4\,\mathrm{DN}^2`$. Table 2-6 tabulates the resulting mean–variance pairs from Equation (2-11).

*Table 2-6: Mean–variance relationship given by Equation (2-11). The points have slope 0.5 and intercept 4.*

| Mean number of electrons μ | Mean after black-level subtraction m (DN) | Variance Var(v) = 0.25 (μ + 16) (DN²) |
|---|---|---|
| 25 | 12.5 | 10.25 |
| 100 | 50 | 29 |
| 400 | 200 | 104 |
| 1600 | 800 | 404 |

Camera2 uses a similar form for its noise model: $`N(x) = \sqrt{S x + O}`$, where $`x`$ is the signal normalized to [0, 1], and $`S`$ and $`O`$ are the coefficients for each color channel [4]. Let $`W = w - b`$. Dividing Equation (2-11) by $`W^2`$ shows that under the model in this chapter:

$$
S=\frac{K}{W},\qquad O=\left(\frac{K\sigma_r}{W}\right)^{2}\tag{2-12}
$$

For Worked example 2-8, when $`W = 4031`$, $`S \approx 1.24 \times 10^{-4}`$, $`O \approx 2.5 \times 10^{-7}`$. This correspondence holds only under the simplified model in this chapter; whether device-reported coefficients are defined this way and whether they vary with gain depends on the specific implementation.

**Derivation and transfer for example 2-8.** Substitute μ=m/K to obtain variance=Km+K²σr². Dividing variance by W² and mean by W gives Sx+O, with S=K/W and O=K²σr²/W². Transfer: if K doubles while read noise in electrons stays fixed, how do slope and intercept change?

### 2.5.3 Does Increasing Gain Add Information?

Increasing the analog gain makes $`K`$ larger, increases the variance slope of the code values, and brightens the image. In Equation (2-10), SNR depends only on the number of electrons $`\mu`$ and $`\sigma_r`$, so in this model, increasing gain alone does not increase SNR. Gain is useful because it raises the signal enough that downstream quantization and processing do not overwhelm it. It does not increase the number of incoming photons, and it cannot recover information clipped at the ADC limit (Worked example 2-4). In actual sensors, read noise expressed in electrons often varies with gain, so real performance cannot be inferred from the ISO value alone.

### 2.5.4 Dynamic range

By the teaching definition, dynamic range is the ratio of full-well capacity to read noise:

$$
\mathrm{DR}=\frac{\mathrm{FWC}}{\sigma_r}\tag{2-13}
$$

When $`\mathrm{FWC} = 10{,}000 \mathrm{e^-}`$ and $`\sigma_r = 5 \mathrm{e^-}`$, $`\mathrm{DR} = 2000`$, i.e., $`20 \log_{10} 2000 \approx 66.0\,\mathrm{dB}`$, or $`\log_2 2000 \approx 11.0`$ stops. Meanwhile, the SNR limited by the maximum shot noise at saturation is $`\sqrt{10000} = 100`$, i.e., 40 dB. EMVA 1288 uses a stricter definition for the lower limit of dynamic range [2], so values from different sources are not necessarily comparable; the definition needs to be stated before use.

### 2.5.5 Fixed-pattern noise and random noise

The noise discussed earlier differs from one capture to the next. Fixed-pattern noise remains essentially unchanged in each capture; examples include pixel-to-pixel gain differences (nonuniform response, proportional to the signal) and differences in dark signal (independent of the signal). One way to tell them apart is to capture the same static scene $`N`$ times. The temporal variance of each pixel reflects random noise. Differences between pixels in the averaged frame persist and reflect fixed-pattern noise, while the standard deviation of the random part falls by a factor of $`1/\sqrt{N}`$.

**Worked example 2-9: Multi-frame averaging cannot remove fixed-pattern noise.** Let the mean pixel value be 400 e⁻, random read noise $`\sigma_r = 5\,\mathrm{e^-}`$, and nonuniform response 2% of the mean, so that the spatial standard deviation in the frame means is $`0.02 \times 400 = 8\,\mathrm{e^-}`$. Considering the read-noise component separately from shot noise, averaging the same region over $`N`$ frames reduces the random read-noise standard deviation to $`5/\sqrt{N}`$. It is 2.5 e⁻ when $`N = 4`$ and 1.25 e⁻ when $`N = 16`$, while the fixed-pattern component stays at 8 e⁻. Thus, the spatial standard deviation of the frame means gradually approaches 8 e⁻ and does not decrease further. Conclusion: averaging can reduce random noise but cannot remove fixed-pattern noise; to determine the contribution of each, separately measure temporal variance and spatial differences using the repeated-capture method in this section.

**Derivation and transfer for example 2-9.** Independent fixed-spatial and residual random components add in variance. For the read-only illustration, after 4/16 averages the spatial standard deviations are √(8² + 2.5²) ≈ 8.382 and √(8² + 1.25²) ≈ 8.097 electrons. Shot noise is deliberately omitted. Transfer: add shot variance 400/N and determine whether the same floor remains.

For two stationary equal-setting captures A=s+n_A and B=s+n_B, subtraction cancels fixed scene texture. Independent equal-variance noise gives Var(A−B)=2σ², so half the difference variance estimates temporal noise. With covariance c it estimates σ²−c instead. Mean drift, changing illumination, unequal noise and clipping can invalidate the estimate.

The measured pack contains 124 phase-specific pair rows. The reference selects equal-setting pairs with absolute mean difference below 2 DN; that is an illustrative declared filter, not calibration certification. Fit R, B and both G offsets separately; retain rejected rows and their reasons. Spatial variance alone mixes noise, scene gradients and fixed response.

### 2.5.6 When the model fails

Equations (2-9) through (2-13) are simplified models; the following conditions make them no longer applicable.

*Table 2-7: Main failure cases of the Poisson–Gaussian model. The phenomena in the table are potential clues and need to be assessed in light of the data.*

| Ignored factor | Effect on the model | Observable phenomenon that can be tested |
|---|---|---|
| Dark current | Mean signal and shot noise increase with exposure time and temperature | The mean of a long exposure with no light increases over time |
| Nonuniform response | A term proportional to $`m^2`$ appears in the variance | The mean–variance curve bends upward at high signal levels |
| Nonlinearity and clipping | Near the white level, the mean is no longer proportional to the amount of light; clipping causes the variance to decrease | The curve deviates from a straight line at the high end, and the variance of points drops sharply |
| Correlated noise (e.g., row noise) | Noise in neighboring pixels is not independent, reducing the benefit of averaging | Dark frames show structure along rows or columns |
| Read noise varies with gain | $`\sigma_r`$ differs at different gains | Intercepts fitted at different ISO settings do not agree |
| Processing before output | RAW has already undergone partial denoising or correction, changing the noise distribution | Spatially correlated or non-Poisson noise |

**Graduate discussion:** For any two items in Table 2-7, design an experiment that changes only one factor, explain how it changes the estimates of the slope and intercept in Equation (2-11), and state what you can and cannot conclude from this.

**Classroom exercise E04: Comparing shot noise.** With shot noise as the only noise source, compare the standard deviation and SNR for mean values of 100 and 400 photoelectrons.
**Classroom exercise E05: Adding read noise.** Add read-noise variance 25 e⁻² to E04 and recalculate the SNR. Then judge whether the explanation “shot noise only” is still sufficient to account for the differences in the shadows.

## 2.6 Exposure, saturation, and rolling shutter

### 2.6.1 Exposure combinations and equivalent brightness

The brightness of an image is jointly determined by the amount of light, exposure time, and gain, but the same brightness can result from different combinations.

**Worked example 2-10: Same brightness, different captures.** Take the baseline value of 0.4 DN/e⁻ for $`K`$, $`\sigma_r = 5 \mathrm{e^-}`$, and assume that the amount of light in the scene produces a mean of 400 photoelectrons at exposure 1/30 s. Table 2-8 compares two capture settings that give the same displayed brightness but differ in signal, noise, blur, and saturation.

*Table 2-8: Two capture combinations produce the same displayed brightness, but differ in signal quantity, noise, blur, and saturation point.*

| Setting | Exposure time | Total gain K | Mean electrons | Mean after black-level subtraction | SNR | Relative motion-blur length | Electron count at code-value saturation |
|---|---|---|---|---|---|---|---|
| A | 1/30 s | 0.4 | 400 | 160 DN | 19.40 | 1 | about 10,000 (FWC) |
| B | 1/120 s | 1.6 (gain 4×) | 100 | 160 DN | 8.94 | 1/4 | about 2519 (ADC) |

The two settings have the same mean code value, but B's SNR is about half that of A; at the same time, its motion-blur length is reduced to one quarter, and highlights are clipped sooner. Which is more suitable depends on the task: A is preferable for static scenes, while B may be needed when motion is significant, or multi-frame compensation can be used (Chapter 9). This comparison also illustrates that “the same displayed brightness does not mean the same information.”

### 2.6.2 Saturation and highlight information

When the electron count exceeds the saturation point (FWC or the ADC limit), the code value is clamped at the white level. After that, all brighter inputs produce the same output value, and their differences have already been lost in that frame. Subsequent processing can darken the display, but cannot recover the original signal from that value; it can only rely on data from other exposures (Chapter 8). The proportion of pixels clipped in a frame is a basic statistic for checking exposure and is also used in L02.

**Worked example 2-11: Clipping proportion.** A uniform highlight region has a mean of 2560 photoelectrons and is captured using setting B from Worked example 2-4 ($`K = 1.6\,\mathrm{DN}/\mathrm{e^-}`$, with the code-value limit corresponding to about 2519 e⁻). The shot-noise standard deviation is $`\sqrt{2560} \approx 50.6\,\mathrm{e^-}`$, and the saturation point is $`(2560 - 2519)/50.6 \approx 0.81`$ standard deviations below the mean; under a normal approximation, about 79% of the samples exceed this below-mean threshold and are clipped. The complementary 21% remain below the threshold. If the same region is captured using setting A from Worked example 2-4 (limit about 10,000 e⁻), clipping is virtually absent. This estimate depends on the two assumptions of a uniform region and a normal approximation, and does not apply to structured highlight boundaries.

### 2.6.3 Rolling shutter

CMOS sensors typically read out row by row, with the exposure start time delayed successively for each row; this is called a rolling shutter. Camera2's `SENSOR_ROLLING_SHUTTER_SKEW` describes the time difference between the start of exposure for the first row and the start for the row after the last row, and for a typical rolling-shutter sensor it is approximately equal to the frame readout time [4]. In modes that use binning or cropped readout, this value may be given for the full array and needs to be scaled according to the number of rows actually used. A global shutter exposes all pixels during the same time window and requires an additional storage structure for each pixel; this book does not discuss it further.

**Worked example 2-12: Time difference between rows.** Suppose a frame has 3000 rows and the exposure start times of adjacent rows are separated by 10 µs. With one-based row numbers, t(r)=(r−1)×10µs. The exact first-to-last interval is 2999×10µs=29.99 ms, rounded here to 30 ms. An interval to the hypothetical row after the last spans 3000 line periods; these definitions differ by one line period. If a vertical object moves horizontally at 1000 pixels per second, it moves 30 pixels in 30 ms. Row 1 sees the object at position $`x_0`$, while the last row sees it at $`x_0 + 30`$, so the vertical line appears tilted.

**Derivation and transfer for example 2-12.** 3000 rows contain 2999 adjacent first-to-last intervals. At 1000 pixels/s the exact displacement is 29.99 pixels. Transfer: if a crop starts at row 1000, which timestamp/origin connects it to a full-array gyro/frame record? Table 2-9 shows how row-by-row exposure start times tilt a moving vertical edge.

*Table 2-9: Tilt caused by row-by-row exposure starts. Values are teaching assumptions.*

| Row | Exposure start time | Object horizontal position (pixels) |
|---|---|---|
| 1 | 0 ms | $`x_0`$ |
| 1000 | about 10 ms | $`x_0 + 10`$ |
| 2000 | about 20 ms | $`x_0 + 20`$ |
| 3000 | about 30 ms | $`x_0 + 30`$ |

Rolling-shutter distortion correction and gyroscope synchronization are discussed in Chapter 12.

### 2.6.4 Concept of sensor-level HDR readout

Chapter 8 addresses multi-frame HDR. Some sensors achieve a similar effect within a single frame, using roughly two approaches: assigning different exposure times to different pixels or rows in the same frame, or switching pixels between high- and low-conversion-gain readout modes. These methods all reduce motion between frames. However, the exposures within one frame may be offset in time, and the merged noise differs from that of an ordinary frame, so the corresponding metadata is needed to interpret it. Specific schemes vary by manufacturer and model, and this book does not compare specific implementations.

**Worked example 2-13: Device example—exposure and gain in a Camera2 RAW scenario.** For a device selected after querying its capabilities, first verify that RAW output and manual sensor control are supported, then select the `RAW_SENSOR` output format and configure a manual capture. `RAW_SENSOR` is a format name, not the manual-control capability. Capture results report the settings used for each frame; `SENSOR_EXPOSURE_TIME` gives the actual exposure time in nanoseconds, and `SENSOR_SENSITIVITY` gives the actual sensitivity [Public documentation]. Suppose one result returns an exposure of 33,333,333 ns (i.e., 1/30 s) and sensitivity 800; another returns 8,333,333 ns (1/120 s) and sensitivity 3200. Using the teaching values from Worked example 2-10, with the scene unchanged, the first has a mean of 400 e⁻ and the second 100 e⁻; taking $`\sigma_r = 5\,\mathrm{e^-}`$, their SNRs are approximately 19.4 and 8.9, respectively [Teaching example values]. The metadata fields themselves have only API semantics; $`\mu`$ and $`\sigma_r`$ in the model in this chapter remain teaching assumptions. The actual noise parameters of R1 need to be measured on the T1/T2 device using the recording methods in Chapters 15–17 and their labs. Classroom question: If the difference in sensitivity between the two captures comes only from digital gain, does the SNR calculation still hold?

### 2.6.5 Real-Device Verification on T1 (`p26`, Qualcomm Platform)

**In plain terms.** Photographing a still target many times at different exposures and ISO settings lets you measure the sensor's noise directly. Four results stand out. Raising ISO from 100 to 400 lowers the read noise but reduces how much light a pixel can hold before it saturates. Saturated pixels must be removed before fitting the noise model, or the fit is badly wrong. The noise values the phone reports about itself do not exactly match the measured ones. Finally, some fixed-pattern noise remains no matter how many frames you average.

To test this chapter's sensor, RAW contract, photon transfer curve (PTC), saturation, and FPN models on real hardware, we captured a 33-frame full-resolution `4096×3072` `RAW_SENSOR` dataset on our T1 Qualcomm `p26` test device (`AEOTS` / `vienna`, Android 16, Back Camera 0: `f = 3.98 mm`, `f/1.7`, 10-bit `BGGR`, `SENSOR_DYNAMIC_BLACK_LEVEL = [64, 64, 64, 64]`, `white = 1023`, usable span $`W = 959\,\mathrm{DN}`$, `SENSOR_ROLLING_SHUTTER_SKEW = 13.06 ms`, or $`4.25\,\mu\mathrm{s/row}`$ across 3072 active rows) aimed at a stationary printed test target. The session recorded three groups of frames: (1) temporal frame pairs (`count = 2` per exposure) from $`0.034\,\mathrm{ms}`$ near-dark through mid-tones to highlight clipping at both **ISO 100** and **ISO 400**, (2) a same-brightness exposure/ISO triad (**ISO 100 @ 40 ms**, **ISO 400 @ 10 ms**, and **ISO 1600 @ 2.5 ms**), and (3) an $`N = 8`$ repeated-capture burst at **ISO 400 @ 10 ms** to separate fixed-pattern noise from random temporal noise. All capture/analysis code lives in [`english/companion/chapter_02/`](../companion/chapter_02/capture_ch02.py), and the complete 33-frame archive is stored on Google Drive (`ch02_p26`). Table 2-10 summarizes the measured sensor characterization results.

*Table 2-10: Real-device Chapter 2 sensor characterization summary captured on T1 (`p26`, Camera 0, 10-bit `BGGR` `RAW_SENSOR`). Temporal pair variance cancels spatial non-uniformity; clean ROIs exclude pixels with ≥0.1% saturation or >2 DN inter-frame drift.*

| Experiment / ISO (Gb Phase) | Clean ROIs / Setting | Measured $`K`$ (DN/e⁻) | Read Noise $`\sigma_r`$ (DN / e⁻) | Measured $`S`$ / $`O`$ (Norm.) | HAL `SENSOR_NOISE_PROFILE` $`S`$ / $`O`$ | Key Observation |
|---|---:|---:|---:|---|---|---|
| PTC Fit — ISO 100 | 33 clean pairs | 0.1797 | 0.93 / 5.17 | $`1.87\times10^{-4}`$ / $`9.37\times10^{-7}`$ | $`5.59\times10^{-5}`$ / `0.0` | Est. FWC ≈ 5,337 e⁻, DR ≈ 60.3 dB; clipped rows bias $`K`$ to 0.077 |
| PTC Fit — ISO 400 | 28 clean pairs | 0.6810 | 2.56 / 3.75 | $`7.10\times10^{-4}`$ / $`7.10\times10^{-6}`$ | $`1.14\times10^{-4}`$ / `0.0` | $`3.79\times`$ slope gain vs. ISO 100; lower input-referred $`\sigma_r`$ (e⁻) |
| Same-Brightness 1 | 40.0 ms, ISO 100 | — | — | Mean = 167.9 DN, $`\sigma_t`$ = 5.36 DN | — | **SNR = 31.3 (29.9 dB)** baseline |
| Same-Brightness 2 | 10.0 ms, ISO 400 | — | — | Mean = 168.9 DN, $`\sigma_t`$ = 10.99 DN | — | **SNR = 15.4 (23.7 dB)** (−6.2 dB vs. ISO 100) |
| Same-Brightness 3 | 2.5 ms, ISO 1600 | — | — | Mean = 163.2 DN, $`\sigma_t`$ = 21.70 DN | — | **SNR = 7.5 (17.5 dB)** (−12.4 dB vs. ISO 100) |
| FPN Burst ($`N=1\to8`$) | 10.0 ms, ISO 400 | — | — | Spatial var: 130.4 → 71.3 → 41.1 → 26.5 DN² | — | Random var decays as $`119.5/N`$; **FPN floor ≈ 11.3 DN²** ($`\sigma_{\mathrm{FPN}}\approx 3.36\,\mathrm{DN}`$) |

Figure 2-3 shows the measured photon transfer curve and noise characterization.

![Real p26 RAW_SENSOR noise characterization (Gb phase)](../figures-en/ch02/ch02_ptc_p26.png)

*Figure 2-3: Real `p26` `RAW_SENSOR` noise characterization (Gb phase). Left: Photon Transfer Curves at ISO 100 ($`K = 0.180\,\mathrm{DN/e^-}`$) and ISO 400 ($`K = 0.681\,\mathrm{DN/e^-}`$) showing clean linear Poisson–Gaussian behavior across uniform patches and the abrupt variance collapse (`×` markers) at the 10-bit white limit ($`W = 959\,\mathrm{DN}`$). Right: averaging $`N = 1, 2, 4, 8`$ identical frames at ISO 400 / 10 ms reduces random temporal variance as $`1/N`$ while detrended spatial variance levels out onto a constant fixed-pattern noise floor ($`\sigma_{\mathrm{FPN}}^2 \approx 11.3\,\mathrm{DN}^2`$, confirming Worked example 2-9).*

Figure 2-4 shows the real-device same-brightness, different-capture experiment.

![Real p26 same-brightness, different-capture experiment (Worked examples 2-10 and 2-13)](../figures-en/ch02/ch02_same_brightness_p26.png)

*Figure 2-4: Real `p26` same-brightness, different-capture experiment (Worked examples 2-10 and 2-13). Top: zoomed linear RAW crops (`Gb` phase) at ISO 100 / 40 ms, ISO 400 / 10 ms, and ISO 1600 / 2.5 ms share virtually identical mean brightness (~168 DN above black) while visible grain doubles with each 4× ISO step. Bottom: corresponding pixel-value histograms and measured SNR dropping by ≈6.2 dB per 4× reduction in exposure time.*

Four empirical findings from T1 directly validate and sharpen this chapter's models:

1. **Analog gain scales $`K`$ and lowers input-referred read noise (Section 2.5.3):** Raising sensitivity 4× from ISO 100 to ISO 400 increases the measured PTC slope by $`3.79\times`$ ($`0.180 \to 0.681\,\mathrm{DN/e^-}`$) while reducing input-referred read noise from $`5.17\,\mathrm{e^-}`$ to $`3.75\,\mathrm{e^-}`$, because higher analog gain before the ADC suppresses later quantization and readout noise. The cost is a smaller usable full-well headroom, from ≈5,337 e⁻ to ≈1,408 e⁻ (an 8.8 dB drop in single-frame dynamic range).
2. **Always exclude clipped samples before fitting (Section 2.5.6):** Including the saturated $`278\,\mathrm{ms}`$ (ISO 100) and $`80/180\,\mathrm{ms}`$ (ISO 400) patches collapses the fitted slope $`K`$ from 0.180 to 0.077 DN/e⁻ (ISO 100) and from 0.681 to 0.097 DN/e⁻ (ISO 400), inflating RMSE by 7–10×.
3. **Verify vendor `SENSOR_NOISE_PROFILE` against temporal pairs (Section 2.4.4):** On `p26`, the HAL-reported `SENSOR_NOISE_PROFILE` lists smaller $`S`$ values and $`O = 0.0`$ across all gains. Real temporal-pair measurements recover both the true shot slope and the nonzero read-noise intercept $`O`$, demonstrating why algorithmic tuning and denoising must audit hardware metadata rather than assuming it is exact for every readout mode.
4. **Temporal pairs separate FPN from random noise cleanly (Section 2.5.5):** Across $`N = 1, 2, 4, 8`$ averaged frames, subtracting $`\sigma_{\mathrm{temporal}}^2 / N`$ from detrended spatial variance yields a constant FPN floor of $`10.8\text{--}11.6\,\mathrm{DN}^2`$ ($`\sigma_{\mathrm{FPN}} \approx 3.36\,\mathrm{DN}`$), proving that multi-frame averaging cannot remove fixed spatial structure.

## Chapter Summary and Comprehension Check

The lens determines the field of view, depth of field, and amount of light reaching the sensor; diffraction and sampling limit detail. The sensor converts photons into electrons and then into code values. RAW has physical meaning only with black and white levels, bit depth, phase, and exposure metadata. The Poisson–Gaussian model separates noise into shot noise, which varies with the signal, and read noise, which is independent of the signal; read noise makes up a larger proportion in the shadows. Exposure time, gain, and aperture jointly determine brightness, but the same brightness does not mean the same information.

After completing this chapter, answer the following without looking at the text:

1. What information is needed to convert a RAW code value back into a physically meaningful quantity?
2. Why can two low-light images with similar mean brightness have different noise?
3. Which assumption of the noise model, if violated, requires the mean–variance relationship to be modified?

## Homework

Undergraduate students complete H01—H06; graduate students complete the basic comprehension check and add H07—H08. Open-ended questions require reasons and a method of verification.

**H01 Calculation: Code-value normalization.** For 12-bit RAW with black level 64 and white level 4095, normalize code value 320 and explain why the denominator is $`w - b`$ rather than 4096 or 4095. Then give a code value whose normalized value is negative and explain the significance of retaining negative values.

**H02 Calculation: Two SNRs.** Under a model with Poisson noise plus read-noise variance 25, calculate the SNR for mean photoelectron counts of 100 and 400. Compare the ratio of the two SNRs with $`\sqrt{400/100}`$, and explain the source of the difference.

**H03 Concept: Gain and exposure.** Distinguish exposure time, analog gain, digital gain, and display brightness. For each, give a scenario in which only that quantity changes, and explain its effects on noise, saturation, and motion.

**H04 Calculation: Dynamic range.** A sensor has a full-well capacity of 12,000 e⁻ and read noise of 4 e⁻. Calculate its dynamic range as a ratio, in dB, and in stops; explain which factor limits visible detail in the shadows and state the definition you used.

**H05 Concept: Two outputs.** A sensor provides both 48 MP full-resolution output and 12 MP binning output. Describe the data characteristics of each output, explain why the latter might be selected in low light and what the tradeoff is, and identify the conditions your conclusion depends on (combining domain, read noise, and scene uniformity).

**H06 Design: Distinguishing two types of noise.** Design a repeated-capture procedure to distinguish random noise from fixed-pattern noise: specify the capture conditions, the statistics to calculate, and the expected behavior of each type of noise. Explain which conditions must remain unchanged.

**H07 Investigation: Fitting and bias.** Table 2-11 contains a set of teaching data (mean $`m`$ after black-level subtraction and code-value variance, in DN and DN²):

*Table 2-11: Teaching mean–variance data for the H07 fitting-and-bias investigation (mean m after black-level subtraction in DN; code-value variance in DN²).*

| m | 20 | 80 | 320 | 1280 | 3200 |
|---|---|---|---|---|---|
| Variance | 7.4 | 22.1 | 82.0 | 322.5 | 640.0 |

Use Equation (2-11) to perform a linear fit and estimate $`K`$ and $`\sigma_r`$. Fit using all 5 points and then the first 4 points; compare the results and explain how the data-point range, clipping, and nonlinearity can bias the estimates.

**H08 Investigation: Testing the model.** For a real RAW dataset, design a set of tests to determine whether its noise conforms to the Poisson–Gaussian model. List two observations that would disprove the model, give an alternative explanation for each, and explain how to distinguish them.

## Lab L02: From Real RAW Code Values to a Photon Transfer Curve

> **Companion code:** All Chapter 2 code lives in `english/companion/chapter_02/`: [`sensor.py`](../companion/chapter_02/sensor.py) (RAW black/white normalization and nonnegative shot/read-noise fitting), [`raw_data.py`](../companion/chapter_02/raw_data.py) (16-bit CFA TIFF/DNG decoding and metadata validation), [`capture_ch02.py`](../companion/chapter_02/capture_ch02.py) (real Android Camera2 capture harness), [`analyze_ch02.py`](../companion/chapter_02/analyze_ch02.py) (PTC, same-brightness triad, and FPN analysis), and [`run_lab_l02.py`](../companion/chapter_02/run_lab_l02.py) (Lab L02 real-data runner). Run: `PYTHONPATH=english python3 -m companion.chapter_02.sensor --output /tmp/ch02-sensor`.

This lab takes approximately 2 hours and uses **real Android Camera2 `RAW_SENSOR` captures** rather than fabricated teaching tables. The purpose of the lab is to practice converting real Bayer RAW code values into signed physical quantities, extracting temporal-pair mean–variance statistics across exposures and gains, fitting the Poisson–Gaussian noise model, and diagnosing clipping bias and fixed-pattern noise on real sensor silicon.

### L02.1 Acquiring the Real RAW Dataset (Two Routes)

Choose **either** live device capture (Route A) **or** the archived reference dataset captured on our Qualcomm `p26` test device (Route B). Both routes produce the exact same directory layout, `capture_ledger.json`, `temporal-pairs.csv`, and `frame-statistics.csv`.

#### Route A: Capture Live Data on an Android Camera2 Device (`adb`)

Mount a Camera2 `LEVEL_3` (or `RAW`-capable) Android phone facing a stationary printed test target with uniform white and black patches under steady lighting, connect via USB (`adb devices`), and run:

```sh
# 1. Build and install the shared Camera2 capture APK (first time only)
bash english/companion/common/build_apk.sh
adb -s <DEVICE_SERIAL> install -r english/companion/common/build/book-camcapture.apk

# 2. Capture 33 full-resolution RAW frames (ISO 100 & 400 PTC pairs, ISO 1600 triad, N=8 FPN burst)
python3 english/companion/chapter_02/capture_ch02.py --serial <DEVICE_SERIAL> --out english/data/captures/ch02_p26

# 3. Extract temporal-pairs.csv, frame-statistics.csv, and verification figures
python3 english/companion/chapter_02/analyze_ch02.py
```

#### Route B: Download the Archived `p26` Dataset from Google Drive

If you do not have a `RAW_SENSOR`-capable Android device attached, download the verified 33-frame `p26` dataset archive (`ch02_p26_dataset.tar.gz`) from the textbook Google Drive folder (`ch02_p26`, inside the textbook archive root):

- **Chapter 2 Drive folder (`ch02_p26`):** <https://drive.google.com/drive/folders/1YPYGoAM_I2UE_sb-fslUjiK2MhoxOzvN>
- **Textbook Drive archive root:** <https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx>

Extract into `english/data/captures/` (or use the lightweight measured `temporal-pairs.csv` and `frame-statistics.csv` already stored in `english/data/captures/ch02_p26/` to run Part B without downloading the 454 MB raw archive):

```sh
tar -xzf ch02_p26_dataset.tar.gz -C english/data/captures/
python3 english/companion/chapter_02/run_lab_l02.py --data-dir english/data/captures/ch02_p26
```

### L02.2 Procedure

**Step 1 — RAW Contract and Normalization (about 30 minutes).** Inspect `capabilities.json` and `capture_ledger.json` and build a RAW metadata contract table recording resolution (`4096×3072`), CFA phase (`BGGR`), bit depth (10-bit), `SENSOR_DYNAMIC_BLACK_LEVEL` (`[64, 64, 64, 64]`), `white = 1023`, usable span $`W = 959\,\mathrm{DN}`$, and `SENSOR_ROLLING_SHUTTER_SKEW` (`13.06 ms`). Implement `normalize(codes, black, white)` in [`sensor.py`](../companion/chapter_02/sensor.py) using Equation (2-8), apply it to an unsaturated frame (e.g. `2B_iso100_40ms_f01.raw16`) and a clipped frame (`2B_iso100_278ms_clip_f01.raw16`), retain signed below-black values, and report per-phase (`B, Gb, Gr, R`) means plus the fraction of saturated and below-black pixels.

**Step 2 — Prediction Before Fitting (about 10 minutes).** Before inspecting the fitted curve, use Equation (2-11) to predict how the mean–variance slope $`K`$ and read-noise intercept change when sensitivity increases 4× from ISO 100 to ISO 400, where read noise versus shot noise dominates, and what happens to temporal variance once pixels hit $`m = W = 959\,\mathrm{DN}`$.

**Step 3 — Nonnegative Photon Transfer Curve Fitting (about 40 minutes).** Implement `fit_noise(mean, variance)` in [`sensor.py`](../companion/chapter_02/sensor.py) and run `run_lab_l02.py` on `temporal-pairs.csv` for both ISO 100 and ISO 400 (filtering clean pairs with saturation `< 0.1%` and inter-frame mean drift `< 2 DN`). Report the slope $`K`$ (`DN/e⁻`), read variance (`DN²`), read noise $`\sigma_r`$ in both DN and e⁻, and normalized parameters $`(S, O)`$ via Equation (2-12) using $`W = 959`$. Compare your measured $`(S, O)`$ against the device's Camera2 `SENSOR_NOISE_PROFILE` logged in `capture_ledger.json`.

**Step 4 — Clipping Bias, Same-Brightness SNR, and FPN Floor (about 25 minutes).** Re-run `fit_noise` **with** the saturated high-exposure ROIs included and quantify how clipping biases $`K`$ and inflates RMSE. Next, compare `2B_iso100_40ms`, `2B_iso400_10ms`, and `2C_iso1600_2p5ms` on the same uniform white patch (verify ≈6 dB SNR loss per 4× ISO step at equal brightness). Finally, compare half the pair-difference variance against detrended spatial variance across the $`N = 1, 2, 4, 8`$ burst (`2B_iso400_10ms` + `2D_fpn_iso400_10ms`) to verify the constant FPN floor.

**Step 5 — Report (about 15 minutes).** Compile your RAW contract card, normalization summary, PTC plots with labeled units (`DN` vs. `DN²`), parameter table, clipping-bias ablation, and model limitations.

### L02.3 Submission and Grading

Submit a 1–2-page Markdown report containing the capture session ID (or Drive archive SHA-256), RAW specifications table, normalization results, mean–variance curves for ISO 100 and ISO 400 with units (`DN` on the horizontal axis, `DN²` on the vertical axis), parameter estimates ($`K`$, $`\sigma_r`$, $`S`$, $`O`$), comparison against HAL `SENSOR_NOISE_PROFILE`, clipping-bias residuals, and FPN findings.

Suggested grading weights are 20% for RAW contract and normalization, 25% for temporal-pair statistics and curves, 25% for parameter estimates and residuals, 20% for clipping-bias/FPN model testing, and 10% for reproducibility.

Graduate students should complete an additional task (automated in `run_lab_l02.py` for cross-checking): run leave-one-out fitting across all clean ROIs to report the variation ranges of $`K`$ and read variance, and compare the unweighted least-squares fit against an inverse-variance weighted fit (`w_i ∝ 1 / Var_i^2`). Explain why high-signal points dominate an unweighted PTC fit.

**Report Template**

```markdown
# L02 Noise Curve Report

## RAW Specifications and Metadata
Device, session ID / SHA-256, resolution, bit depth, CFA phase, black/white levels, rolling shutter skew.

## Part A: Normalization
Per-phase (B, Gb, Gr, R) signed normalized means, saturated fraction, and below-black handling policy.

## Part B: Photon Transfer Curve (ISO 100 & ISO 400)
Prediction, clean fit parameters (K, read variance, σr in DN and e-, S, O), comparison with HAL SENSOR_NOISE_PROFILE, residuals, and PTC plot.

## Model Testing and Limitations
Clipping-bias comparison; same-brightness SNR triad; FPN floor across N=1..8; next validation step.
```

### L02.4 Student Interface Contract and Edge-Case Checks

Verify your implementations of `normalize(codes, black, white)` and `fit_noise(mean, variance)` in [`english/companion/chapter_02/sensor.py`](../companion/chapter_02/sensor.py) against both the real `p26` dataset (`PYTHONPATH=english python3 -m companion.chapter_02.sensor --output /tmp/ch02-sensor`) and strict contract edge cases:

- Constant and unequal 2×2 `black` patterns, `white <= black` rejection (`ValueError`), clipped samples marked invalid (`x >= white`), and negative below-black samples preserved as valid finite numbers.
- Exact recovery of `variance = 0.2 * mean + 4` and nonnegative clamping when unconstrained OLS produces a negative intercept.
- Unfamiliar shifted-origin test: shift a crop by one column with phase-specific black `[63, 65, 64, 66]` and `white = 511`, declaring the new Bayer phase origin before normalizing. L02 validates T03-A/B and T02 RAW data contracts on real device captures; it does not certify full EMVA-1288 dark-room calibration.

## Project Starting Point: A RAW Input Contract Card

In no more than one page of Markdown, write down the RAW input contract your project will use: bit depth, layout and phase, black and white levels (fixed or per-frame), exposure and gain fields and units, saturation criterion, and noise model and its range of applicability. For each item in the contract, identify its source (a parameter of the synthetic generator or a device metadata field) and state which quantities have not yet been measured.

For example, P01 can be used as the data contract for the input layer; P02 can use it to design an exposure sequence and estimate the SNR at each exposure. This chapter does not require implementing an ISP or fusion algorithm; these are covered in Chapter 3 and later chapters.

## Key Terms

Table 2-12 lists the key terms and abbreviations introduced in this chapter.

*Table 2-12: Key terms and abbreviations in Chapter 2.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Focal length, F-number | Focal length, F-number | Geometric scale of the lens; relationship between $`N = f/D`$ and image-plane illuminance |
| Field of view | Field of view | Viewing range determined by sensor size and focal length |
| Circle of confusion, depth of field | Circle of confusion, depth of field | Image-plane blur size for a defocused point; range of object distances within acceptable blur |
| Airy disk | Airy disk | Image spot of a point source for a diffraction-limited lens |
| Aliasing | Aliasing | Fine details above the Nyquist frequency appear at false frequencies |
| Quantum efficiency / QE | Quantum efficiency | Probability that an incident photon is converted into a photoelectron |
| Full-well capacity / FWC | Full-well capacity | Maximum number of electrons a pixel can hold |
| Read noise | Read noise | Noise from the readout process, independent of light intensity, expressed in electrons |
| Shot noise | Shot noise | Randomness of photon arrivals; variance equals the mean |
| Black level, white level | Black level, white level | Code values for zero light and saturation |
| Digital number / DN | Digital number | Unit of RAW code values |
| binning | Binning | Combining adjacent pixels of the same color, reducing resolution to increase the signal of an individual sample |
| remosaic | Remosaic | Rearranging a same-color grouped array into a standard Bayer pattern |
| Dynamic range / DR | Dynamic range | Defined in this chapter as the ratio of FWC to read noise |
| Rolling shutter | Rolling shutter | Sequential exposure, one row at a time |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.

[2] EMVA. *EMVA 1288, Release 4.0 Linear*, 2021. <https://www.emva.org/wp-content/uploads/EMVA1288Linear_4.0Release.pdf>. Standardized definitions and measurement methods for linear signals, noise, and dynamic range; the teaching data in this chapter do not constitute standard measurements.

[3] Android Open Source Project. *CameraCharacteristics.java*. <https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/hardware/camera2/CameraCharacteristics.java>. Definitions of `SENSOR_INFO_WHITE_LEVEL`, `SENSOR_BLACK_LEVEL_PATTERN`, `SENSOR_INFO_COLOR_FILTER_ARRANGEMENT`, and `SENSOR_INFO_PIXEL_ARRAY_SIZE`; actual support should be queried per device.

[4] Android Open Source Project. *CaptureResult.java*. <https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/hardware/camera2/CaptureResult.java>. Definitions of `SENSOR_EXPOSURE_TIME`, `SENSOR_SENSITIVITY`, `SENSOR_NOISE_PROFILE`, `SENSOR_DYNAMIC_BLACK_LEVEL`, `SENSOR_DYNAMIC_WHITE_LEVEL`, and `SENSOR_ROLLING_SHUTTER_SKEW`.

[5] JANESICK J R. *Photon Transfer*. SPIE Press, 2007. A systematic introduction to photon transfer curves, for further reading.

[6] HECHT E. *Optics*, 5th ed. Pearson, 2017. A standard textbook on thin lenses, depth of field, and diffraction, for further reading.
