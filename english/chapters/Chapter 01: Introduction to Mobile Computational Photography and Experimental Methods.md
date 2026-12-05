# Chapter 01: Introduction to Mobile Computational Photography and Experimental Methods

A portrait by a bright window creates three competing demands: a visible face, unclipped outdoor detail and a sharp moving hand. Increasing exposure can help the face while losing highlights and smearing motion. This chapter turns that conflict into a testable imaging question. We will trace what the camera observes, identify what processing can estimate, and design a comparison whose conclusion follows from its evidence.

**Learning objectives**

By the end of this chapter, you should be able to:

1. Explain a computational photography task using a concrete scene, describing its input, objective, available information, and limitations.
2. Draw a conceptual data flow from sensor to RAW, ISP, image processing, and output, and mark 3A control feedback separately.
3. Formulate a hypothesis for an imaging problem, choose a baseline, fix the comparison conditions, and distinguish observations, explanations, and evidence.

**Prerequisites and scope.** Use arithmetic, means, basic arrays, and Python (NumPy/Pillow). Core reading and discussion are estimated at 90 minutes, Lab L01 at 60–90 minutes, and independent reading/exercises at 1–2 hours. These are planning estimates, not observed student timings. Lab L01 uses **real Android Camera2 RAW/JPEG data**—either captured directly from your own Android device via `adb` or downloaded from the book's Google Drive real-device dataset archive (`ch01_p26_dataset.tar.gz`). Graduate extensions examine identifiability, correlated errors, and unsupported reconstruction detail.

Reading this chapter requires only basic knowledge of arrays and arithmetic. Passages marked “Graduate discussion” provide further analysis of assumptions and evaluation boundaries. Small arithmetic examples inside Sections 1.1–1.5 illustrate concepts analytically, while Section 1.6.5 and Lab L01 use measured T1 captures from a Qualcomm `p26` (`AEOTS` / `vienna`) device.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_01/`](../companion/chapter_01/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_01)) — core modules [`foundations.py`](../companion/chapter_01/foundations.py); lab runner [`run_lab_l01.py`](../companion/chapter_01/run_lab_l01.py); device capture and analysis [`analyze_ch01.py`](../companion/chapter_01/analyze_ch01.py) and [`capture_ch01.py`](../companion/chapter_01/capture_ch01.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch01_p26/`](../data/captures/ch01_p26/) — lightweight summaries, CSVs, and metadata from the Qualcomm `p26` reference phone; read the [Chapter 1 real-device report](../data/captures/ch01_p26/CH01_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 1 dataset folder (`ch01_p26`)](https://drive.google.com/drive/folders/1gYwpctOUONuYf9PrxxoJPai1jmPfJm4a) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 1.1 Physical Constraints of Mobile Imaging

### 1.1.1 Raising Questions from Photographic Phenomena

Imagine you are indoors, photographing a classmate by a window. The sky outside is bright, the person’s face is in a dimmer interior, and your classmate is raising a hand. You want the face to be clear, the sky outside to retain tonal detail, and the edge of the hand to show no motion smear. But in the first shot, the face is dark and the sky is nearly all white. Increasing the exposure makes the face brighter, but may blur the edge of the hand, and does not bring back the details outside.

This is not simply a problem of “insufficient brightness.” Different regions impose different requirements on exposure and processing. Dark regions need sufficient signal, bright regions need to avoid clipping, and motion regions limit the acceptable exposure time. Figure 1-1 brings these requirements together in one scene.

```mermaid
flowchart LR
    S["Portrait by a window: dim interior, bright outdoors, moving hand"]
    S --> F["Face region<br/>Needs discernible brightness, color, and detail"]
    S --> W["Outdoor region<br/>Needs highlight gradation preserved"]
    S --> M["Moving edge<br/>Needs reduced motion smear and ghosting"]
    F --> Q["Common question: How should capture and processing methods be chosen?"]
    W --> Q
    M --> Q
```

*Figure 1-1: Three imaging objectives in a portrait by a window. This diagram shows the relationships among the problems; it is not a comparison of actual photographs.*

When analyzing a photograph, first state clearly what you observe, then propose a cause. “The edge of the hand extends along the direction of motion” is an observation; “a long exposure caused motion blur” is an explanation. The explanation needs further verification, because defocus, misalignment across multiple frames, or subsequent processing could also make the edge unclear.

**Worked example 1-1: Exposure time and motion smear.** Suppose that, in a teaching scenario, the projected edge of the hand moves at 200 pixels per second. With an exposure of 5 ms, the contribution of a point object is distributed over $`200\times0.005=1`$ pixels, producing a smear of about 1 pixel; with an exposure of 50 ms, the smear is about 10 pixels. Increasing the exposure by a factor of 10 also increases the motion spread by a factor of 10. Thus, “collect more light” and “reduce motion smear” compete under the same setting; when validating, observe brightness and edge width separately.

**Reasoning and transfer.** Convert milliseconds to seconds before multiplying: 5 ms is 0.005 s, so pixels/s × s gives pixels. This assumes constant projected motion during exposure and ignores defocus and rolling shutter. With a two-pixel smear budget, the same speed limits exposure to 2/200 = 0.01 s, or 10 ms. Doubling electronic gain may brighten that capture but does not change its one-exposure motion spread. Transfer question: if the subject speed doubles, what exposure preserves the budget?

### 1.1.2 Light, Sampling, Exposure, and Motion

An image sensor converts received light into electrical signals, which are read out and digitized to form sampled values. In a simplified model with a fixed spectrum, stable illumination, approximately linear response, and no saturation, the mean number of photoelectrons at a single pixel can be written as:

$$
\mu_e=\eta\Phi t \tag{1-1}
$$

Here, $`\Phi`$ is the photon rate reaching the pixel, in photons per second; $`t`$ is the exposure time, in seconds; $`\eta`$ is the average efficiency with which each incident photon produces a photoelectron; and $`\mu_e`$ is the mean number of photoelectrons. Factors such as dark current are not considered here. The sensor’s full signal and noise model will be discussed in Chapter 2; see also reference [4].

Equation (1-1) shows that, all else being equal, a longer exposure can increase the collected signal. But exposure is also an accumulation over a period of time. If an object’s projected position changes during that period, the contribution of the same point on the object may be spread across multiple pixels. Therefore, more signal and less motion blur cannot always be achieved simultaneously with the same exposure setting.

In dim conditions, random fluctuations in the signal and errors such as readout noise may be more pronounced relative to the useful signal. Increasing gain can change the output code values, but does not increase the number of incident photons. In the simplified case where only the front-end signal and noise are both multiplied by the same gain, both are amplified. Real devices also involve read noise, conversion gain, and quantization, so the entire noise performance cannot be inferred from the ISO value alone.

Highlights also have limits. When the capture or output stage clips different high-brightness inputs to the same maximum value, the differences between those inputs have already been lost in that representation. Dimming the display later may make the region less glaring, but may not restore the texture that was lost. Chapter 8 will distinguish capture dynamic range, fusion results, and display mapping.

Spatial detail is also subject to constraints. Pixel count describes the sampling grid, but the amount of detail that can be resolved also depends on optical blur, sampling method, noise, and processing. With common Bayer sampling, each location typically has a measurement corresponding to only one color filter, so complete RGB information must be reconstructed using neighboring locations. Increasing the output size does not automatically mean that actual detail has increased.

When comparing different cameras, specify the field of view, exposure, output size, and evaluation region. Sensor area or a single product specification cannot explain results in every scene. Whether a person’s background can be naturally blurred also needs to be analyzed in light of composition, focal length, aperture, distance, and the acceptable degree of blur, rather than judged solely by the labels “phone” or “large camera.”

**Worked example 1-2: Photoelectron counts and relative fluctuations.** In the simplified model of Equation (1-1), suppose a pixel collects an average of $`\mu_e=100`$ photoelectrons. The scale of the random fluctuation in this count is about $`\sqrt{100}=10`$, and the relative fluctuation is about 10%. When a longer exposure increases the mean count to 10000, the relative fluctuation falls to about $`100/10000=1\%`$. The signal grows linearly with exposure, while the relative fluctuation decreases with its square root. This is one reason low-light photography requires longer exposures or multiple frames; see Chapter 2 for the full noise model.

**Reasoning and transfer.** For a Poisson count N, variance equals its mean μ, so standard deviation is √μ and relative standard deviation is 1/√μ. Moving from 100 to 10000 electrons requires 100 times the signal under the assumed linear capture conditions, not ten times. This arithmetic omits read noise, clipping and motion. Transfer question: what is the relative fluctuation at 400 electrons, and which omitted effect could invalidate a longer-exposure strategy?

### 1.1.3 Trade-offs Between Image Quality and Capture Experience

An imaging system must also complete its task within limited time and resources. Users want to see the result soon after pressing the shutter, the preview to remain smooth, and the device not to become noticeably hot during extended operation. Buffering more frames or using a more complex algorithm may increase processing time, memory requirements, and power consumption. Therefore, a method’s suitability depends on the constraints of the capture task as well as image quality.

The requirements for the portrait by a window can be stated as a task: “With slight motion from the person, preserve discernible detail in the face and outdoors, and produce the output within an acceptable wait time.” This is easier to test than “make the photo better” because it specifies the scene, evaluation targets, and system conditions.

**Classroom exercise E01: Observation—hypothesis—validation.** Write one observation each for grain in dark regions, textureless highlights, and unclear motion edges; propose at least two candidate explanations; and suggest a check that can distinguish between them. Do not equate one appearance directly with a single cause.

## 1.2 Computational Photography and Information Reconstruction

### 1.2.1 Joint Design of Capture and Computation

In this book, computational photography is understood as the joint design of data capture, models, and computational processing around a target image or photographic function, so that the system can make more effective use of observed information. It can change the capture method or improve the processing of existing data; not every method needs to use a neural network. Light-field research is a representative example of generating new images through designed capture and reconstruction [2].

Returning to the portrait by a window, the same RAW image can undergo different color or tone processing; the same processing method can also be applied to inputs captured at different exposures. These two kinds of change have different implications. The former changes how already acquired information is used; the latter changes what information the system acquires in the first place. When comparing results, state whether the change occurred in the capture or processing stage. Figure 1-2 shows how capture and computation are designed jointly.

```mermaid
flowchart LR
    G["Task and constraints"] --> C["Capture design<br/>Exposure, frame count, viewpoint, timing"]
    C --> Y["Captured data and metadata"]
    Y --> R["Model and processing method"]
    P["Parameters or learned prior"] --> R
    G --> R
    R --> O["Target image or photographic function"]
    O --> E["Evaluation: benefits, failures, and costs"]
    E -.-> C
    E -.-> R
```

*Figure 1-2: Joint design of capture and computation. Dashed lines indicate that the design is adjusted based on evaluation results; they do not represent a real-time control interface on the device.*

**Worked example 1-3: Two ways to use an exposure budget.** Suppose the scene requires a total exposure equivalent to 1 s to reach the target signal-to-noise level. Method A uses one long exposure of 1 s; Method B uses four frames of 0.25 s each and then fuses them. If the subject moves at 100 pixels per second, the smear for Method A is about $`100\times1=100`$ pixels, while each frame in Method B has about 25 pixels of smear. The two methods collect the same total amount of light, but trade “single-frame smear” for “multi-frame alignment and buffering.” Joint design means choosing a capture method among constraints of this kind.

### 1.2.2 Observations, Hypotheses, and Reconstruction

To discuss algorithms, we often distinguish observations from the signal we hope to recover. In a simplified signal domain, we can write:

$$
y_j=H_{q_j}(x)+n_j \tag{1-2}
$$

$`x`$ denotes the scene signal to be estimated; $`y_j`$ is the $`j`$-th observation; $`q_j`$ is the capture condition for that observation; $`H_{q_j}(x)`$ describes the effects of optics, sampling, exposure, and other factors; and $`n_j`$ is the error represented in this model. Whether the error can be approximated as an additive term depends on the data domain and task. Equation (1-2) is a teaching abstraction, not an exact equation for every camera.

For a small linear example, x is a vector of unknown amplitudes, H is a matrix and y is a vector of samples. Matrix multiplication describes which unknown values contribute to each observation. A row [1/2, 1/2, 0, 0] averages the first pair; it carries no information about the last pair. For an image, we write x[y, x] for row y and column x; the repeated letter x must not be confused with the unknown vector in this paragraph. Array access is zero-based in Python, while numbered positions in hand calculations below are one-based. Chapter 2 develops convolution and sampling; Chapter 13 develops inversion and regularization.

If two different signals give the same observation, an exact inverse cannot choose between them from that observation alone. Smoothness can select a candidate, but that is a prior decision. Conditioning is a related question: even when a solution is identifiable, how much can a small sample error change the estimate? Keeping both questions visible prevents a sharper output from being mistaken for stronger input evidence.

The final output can be written further as in Equation (1-3):

$$
I_{\mathrm{out}}=F\bigl(\{y_j\},\{m_j\};\theta\bigr) \tag{1-3}
$$

$`m_j`$ is metadata corresponding to the observations, such as exposure time and timestamp; $`\theta`$ denotes algorithm parameters or learned parameters; and $`F`$ is the overall processing mapping. The output may be a displayable image, or it may include information such as depth. Naming $`F`$ alone is not enough to describe its performance; it is necessary to specify how it uses the inputs and what conditions it depends on.

For example, averaging multiple observations depends on whether they describe the same signal; multi-exposure fusion needs to account for exposure relationships and clipping; stereo depth requires geometry and correspondence; and learning models include priors obtained from training data. A **prior** is additional knowledge or a constraint we have about an unknown signal, such as the assumption that neighboring regions usually have some degree of continuity. A prior can help with estimation, but it may also be inconsistent with a particular scene.

**Worked example 1-4: The same observation does not necessarily correspond to a unique original signal.** Suppose a teaching sampler averages each pair of adjacent numbers. Both signal $`x_a=[0,2,0,2]`$ and signal $`x_b=[1,1,1,1]`$ produce observation $`y=[1,1]`$. From this observation alone, it is impossible to determine whether the original signal has an alternating texture. If a reconstruction algorithm outputs one of these results, it needs support from additional observations or a prior.

**Reasoning and transfer.** Write H with rows [0.5, 0.5, 0, 0] and [0, 0, 0.5, 0.5]. The candidate difference x_a−x_b=[−1, 1, −1, 1] maps to zero. This unobserved difference is why both candidates fit exactly. A smoothness preference selects x_b, but cannot prove that the scene was flat. Transfer question: would repeating these two rows remove the ambiguity? Which extra sample could reveal the alternation?

This also explains why “looking clearer” and “restoring the original detail” are not the same evaluation. A small area of text may be processed to have sharp strokes, but whether the strokes are correct requires a reference or additional evidence that supports that judgment. Perceptual quality and error relative to a reference may also involve trade-offs; graduate students may consult the literature [9].

**Worked example 1-5: Can additional observations distinguish between candidates?** Continuing the teaching sampler from Worked example 1-4, consider two candidate signals: $`x_a=[0,2,0,2]`$ and $`x_c=[0,2,2,2]`$. If we observe only the average of the first two numbers, both produce $`y=[1]`$, so they cannot be distinguished. If we also observe the average of the last two numbers, $`x_a`$ produces $`[1,1]`$, while $`x_c`$ produces $`[1,2]`$, allowing them to be distinguished. Identifiability depends on whether the observations cover locations where the candidates differ, not on the number of observations itself.

### 1.2.3 From Digital Processing to Multi-Frame and Learning-Based Methods

To understand technological evolution, we can examine how acquisition and processing relate to one another, rather than first memorizing a list of product releases. Digital imaging turns sampled values into data that can be stored and processed; algorithms can perform color reconstruction, correction, and display conversion. Further computational methods incorporate time, exposure, or viewpoint into acquisition design, so that multiple observations jointly support the output.

A light-field review from 2006 discussed methods for acquiring light fields and computing new images [2]; research on mobile burst photography from 2016 connected continuous-frame acquisition, alignment, and fusion to address low-light and high-dynamic-range problems [3]. This work shows that computational photography concerns not only adjustments at the output stage, but also how data is generated and how different observations complement one another.

Learning-based methods also embed some priors in parameters learned from data. A learning-based method can serve as a module or be combined with traditional processing. When choosing a method, we still need to check its inputs, assumptions, outputs, and failure conditions. A newer algorithm name, a larger network, or a more striking result cannot replace these checks.

**Graduate discussion:** For Worked example 1-4, under what conditions can adding a sample from a different location distinguish the two candidate signals? If we retain only the original observation, which result would a prior favoring signal smoothness favor? Clearly distinguish “excluding a candidate based on observations” from “selecting a candidate based on a prior.”

## 1.3 Single-Frame, Multi-Frame, Multi-Camera, and Learning-Based Methods

### 1.3.1 Single-Frame Processing

Single-frame methods use an image and its metadata from a single acquisition. Demosaicing, color correction, denoising, sharpening, and tone processing can all operate on a single frame. They change the data representation or the estimation method, and the goals of these steps are not all the same.

Consider local averaging: if the true signal is approximately constant within a neighborhood, averaging can reduce some fluctuations; if the neighborhood crosses a prominent edge, averaging also mixes the signals on either side. Thus, “smoother” may mean both less grain and a broadened boundary. Chapter 3 introduces processing pipelines, and Chapter 7 discusses how to evaluate these changes separately. In this chapter, Lab L01 examines this trade-off directly on real Android Camera2 linear RAW scanlines.

**Worked example 1-6: One-dimensional sharpening and overshoot.** Let the one-dimensional teaching signal be [10, 10, 14, 10], with out-of-bounds values copied from the endpoints. Apply rule $`o_i=2a_i-(a_{i-1}+a_{i+1})/2`$ at interior positions: position 2 gives $`2\times10-(10+14)/2=8`$, and position 3 gives $`2\times14-(10+10)/2=18`$. The values on either side of the step are lowered and raised, respectively, producing overshoot: contrast appears stronger, but neither 8 nor 18 remains an original sample value. Sharpening changes how contrast is represented and should be evaluated separately from “restoring true detail.”

### 1.3.2 Complementarity Across Time and Exposure

Multi-frame methods use several acquisitions. Frames may have different noise, exposure, or sampling positions, and therefore provide information beyond that in a single frame. To use this information, we first need to determine whether the observations correspond to the same location and the same target signal. Establishing relationships between corresponding locations in different images is called registration.

**Worked example 1-7: Averaging and signal consistency.** Suppose four teaching readings at the same static location are 98, 102, 101, and 99. Their mean is given by Equation (1-4):

$$
\bar{y}=\frac{98+102+101+99}{4}=100 \tag{1-4}
$$

If they fluctuate around the same signal, averaging is meaningful. If a moving edge passes through that location, two readings may be 30 and 90, and their mean, 60, may mix two different scene states. It is the correct arithmetic mean, but it may not be the edge value that should occur at any particular target time.

Chapter 9 derives the noise reduction from averaging under conditions such as a shared signal, correct alignment, and independent zero-mean noise; it also discusses what to do when these conditions fail. The work on alignment and fusion in mobile burst photography is a starting point for further reading [3].

Multi-frame imaging does not necessarily mean using different exposures. Repeated short exposures can be used for denoising, while complementary exposures can be used for high dynamic range; the two approaches can be combined, but each requires its own model. Short exposures help limit motion blur within each frame, but cannot guarantee that there is no motion between frames. As the number of buffered frames increases, acquisition span, alignment cost, and memory should also be analyzed.

**Reasoning and transfer.** The static mean is (98+102+101+99)/4 = 100. Averaging independent, zero-mean errors reduces the variance of a same-signal estimate by a factor of four. It cannot repair a mismatch in what is being estimated. At a moving edge, (30+90)/2 = 60 may represent neither target-time edge value. Transfer question: if every reading includes the same +5 calibration bias, what does the average retain?

### 1.3.3 Multi-View and Multi-Camera Information

Multi-camera methods use multiple viewpoints or lens conditions. When two cameras observe the same point, its projected positions may differ; when the geometric parameters and correspondences are known, this difference can support depth estimation. Lenses with different fields of view can also serve different composition or zoom tasks.

Before fusion, we need to answer: Which parts of the two images correspond to the same object? Were they captured at the same time? Are brightness and color comparable on both sides? Can a region occluded on one side be seen on the other? Directly averaging images from two cameras does not automatically produce a reasonable geometric or color result. Chapter 10 expands on calibration and fusion, and Chapter 11 connects depth with bokeh.

**Worked example 1-8: Disparity and depth.** Suppose a teaching stereo system has a focal length of $`f=500`$ pixels, a distance between the two cameras (baseline) of $`B=10`$ cm, and a horizontal-coordinate difference of $`d=25`$ pixels for a point in the scene between the two images. From similar triangles, its depth is $`Z=fB/d=500\times10/25=200`$ cm, or 2 m. If the correspondence is off by one pixel, $`d=24`$, and the depth becomes approximately 208 cm. This shows that the depth result is sensitive to registration error; the farther away the point, the smaller the disparity, and the greater the depth error caused by the same one-pixel error.

### 1.3.4 Learning Priors and Hybrid Methods

Learning-based methods obtain model parameters from training data to perform tasks such as denoising, super-resolution, or RAW-to-RGB conversion. During deployment, the parameters are used to map observations to outputs. To judge whether a model is effective, the signal domains, scenes, and degradation conditions used for training and testing must be specified.

A model that works under particular noise or blur conditions may produce different errors when applied under other conditions. Mismatches in input dimensions, color encoding, or numerical range may also cause abnormal outputs. Therefore, using a learning model still requires a data contract and comparative experiments.

**Worked example 1-9: Priors and out-of-domain inputs.** Suppose a teaching prior learns from training data that “the signal increases linearly” and predicts 4 as the next value given observation $`[1,2,3]`$. If the test signal comes from the slowly curving sequence $`[1,2,3,4.5]`$, the prior error is $`4.5-4=0.5`$; if it comes from the sequence $`[1,2,3,3.2]`$, which saturates early, the error is $`3.2-4=-0.8`$—not only larger, but also in the opposite direction. A prior is helpful within the training domain but may fail systematically outside it. This is why the training and test signal domains of a learning model need to be specified, as Chapters 13 and 14 will discuss in detail.

Single-frame, multi-frame, and multi-camera primarily describe how observations are acquired, while learning-based methods primarily describe how models and priors are obtained. These are not mutually exclusive categories: a multi-frame algorithm can use a learning module, and a traditional ISP can also be combined with a neural model. Table 1-1 summarizes them using the examples in this chapter.

*Table 1-1: Information use and conditions of applicability. The failure types in the table are possibilities to be tested, not results that necessarily occur with all methods.*

| Method | Information used | Conditions to check | Representative failure | Later chapters |
|---|---|---|---|---|
| Single-frame | A single sample and neighborhood structure | Whether noise can be distinguished from detail | Smoothing removes texture | 3, 7 |
| Multi-frame | Complementarity in time, exposure, or sampling | Corresponding locations, exposure, and motion | Ghosting, misalignment, and latency | 8, 9, 12 |
| Multi-camera | Complementary viewpoints, fields of view, and lenses | Calibration, synchronization, occlusion, and color | Depth errors, seams | 10, 11 |
| Learning-based | Observations and priors learned from training | Data domain, degradation, and generalization | Incorrect detail, failure across scenes | 13, 14 |

**Classroom exercise E02: Find conditions for methods.** Choose a candidate method for each of the following: a static book page in dim light and a portrait by a window with a moving subject. Explain what information it adds or uses, then describe a scene in which it might fail. You may propose a combination of methods, but each module must have a clearly defined role.

## 1.4 Sensor, ISP, 3A, and Applications

### 1.4.1 Tracing a Frame

Taking a photograph involves multiple stages. The optical system forms a distribution of light from the scene on the sensor; the sensor accumulates and reads out the signal; an image signal processor (ISP) or software processing performs steps such as correction, reconstruction, and color processing; the result then goes to display, encoding, or storage. Some tasks also add multi-frame fusion or other algorithms in between.

**RAW** describes a representation close to the sensor samples, but it should not be understood simply as “having undergone no processing at all.” Its meaning must be determined in conjunction with the format and metadata. In the teaching Bayer RAW used in this book, each sample location corresponds to a color filter; the data also needs specifications such as black and white levels and the Bayer pattern.

**RGB** represents color using three components: red, green, and blue. It may be a linear signal domain, or it may have undergone output encoding. Two arrays both called RGB cannot be compared directly if their color spaces, encodings, or ranges differ.

**YUV** is commonly used in engineering as a collective term for representations that separate luminance and chrominance information. The specific representation commonly used in digital images and video is Y′CbCr. Its chroma sampling method, matrix, numeric range, and layout all need to be specified separately. This chapter establishes only the concepts; Chapter 3 discusses specific representations.

These names describe different meanings of data, not simple “quality levels.” For example, to compare the size of an RGB output with that of a RAW file, you must know the number of channels, bit depth, packing, compression, and row alignment. Different file sizes do not directly show which contains more correct detail.

**Worked example 1-10: Representations and data size.** A teaching image of size 2×2 has 4 sample locations. If it uses uncompressed RGB with three 8-bit channels per location, it requires $`4\times3\times8=96\ \text{bit}`$, or 12 bytes. If it uses tightly packed Bayer RAW with one 12-bit sample per location, it requires $`4\times12=48\ \text{bit}`$, or 6 bytes. Metadata, row alignment, and container overhead are ignored here. Their different sizes primarily reflect their different representations.

**Reasoning and transfer.** The four RGB locations store twelve channel values, while Bayer stores four filtered samples. Their locations have different meanings despite the shared 2×2 dimensions. If RAW samples instead occupy 16-bit containers, the payload becomes 4×2 = 8 bytes; the valid sample range need not become 16 bits. Transfer question: with row padding, which additional contract is needed to calculate the allocated buffer size? Table 1-2 summarizes the data layouts and conditions to record across pipeline stages.

*Table 1-2: Pipeline stages, data layouts, and conditions to record.*

| Stage | Data and layout | Condition to record |
|---|---|---|
| Sensor samples | H×W Bayer codes | CFA origin, black/white levels and effective exposure |
| Teaching ISP | H×W×3 linear RGB | Gain/matrix order, masks and value range |
| Display/output | Encoded RGB or declared Y′CbCr planes | Transfer function, color range, stride and sampling |
| Control metadata | Per-frame statistics, requests and results | Frame association, capture timestamp and time of effect |

In software systems, images are often passed through buffers. A buffer involves not only pixels, but also dimensions, format, stride, lifetime, and timing information. Chapter 15 analyzes buffers and resources; Chapter 16 examines how images correspond to capture results.

### 1.4.2 Image Data and Control Feedback

Autofocus (AF), auto exposure (AE), and auto white balance (AWB) are collectively called 3A. AF selects or adjusts the focus state; AE selects exposure-related settings based on the scene and constraints; AWB estimates the illumination and provides adjustments for color processing. They use statistics and state to make decisions, but their specific points of operation are not entirely the same.

Focusing changes the lens state and affects subsequent capture; exposure time and gain also affect the acquired data; white-balance-related parameters participate in the corresponding color processing. Control actions may also have delays. Seeing statistics from frame $`k`$ does not mean that all adjustments made based on them have already taken effect on frame $`k`$. When evaluating control behavior, check the actual frame and actual settings.

```mermaid
flowchart LR
    S["Optics and sensor"] -->|"RAW and capture metadata"| I["ISP / teaching image processing"]
    I -->|"Image"| B["Image buffer"]
    B --> O["Display, encode, or save"]
    B --> P["Optional multi-frame or learning-based processing"]
    P --> O
    I -.->|"Statistics and state"| A["AF / AE / AWB decisions"]
    A -.->|"Focus / exposure for subsequent capture"| S
    A -.->|"Relevant color-processing parameters"| I
```

*Figure 1-3: Teaching illustration of the image data flow and 3A feedback. Solid lines represent image flow; dashed lines represent statistics and control. The module order and the timing at which control takes effect must be verified for the actual system.*

From the application perspective, observing a camera also requires distinguishing **requests** from **results**. Camera2 models a camera as a pipeline that processes capture requests and outputs result metadata and image buffers; multiple requests can be in process simultaneously [5]. A request record indicates the settings the application intends to use, while a result record is used to verify the state corresponding to the actual output. Request parameters alone cannot fully establish the actual conditions under which a frame was captured.

**Worked example 1-11: AE feedback and time of effect.** Suppose a frame’s mean brightness is 100, and the target value is 128. A teaching AE rule adjusts the exposure time proportionally. The required multiplier is $`128/100=1.28`$, meaning that exposure is extended by 28%. If the statistics come from frame $`k`$ and the adjustment takes effect starting with frame $`k+1`$, the image remains underexposed before then. When evaluating 3A behavior, separate three things: the statistics observed, the adjustment issued, and the frame on which it actually takes effect. This is consistent with the request/result distinction in the previous paragraph.

**Reasoning and transfer.** The multiplier assumes unsaturated linear brightness, fixed gain and unchanged illumination. If effective exposure is delayed by two frames, a second decision based on a still-dark frame may increase exposure again before the first command becomes visible. Record statistics frame, requested settings and result frame separately. Transfer question: could a changing light source make the 1.28 multiplier inappropriate even without delay?

**Classroom exercise E03: Track a frame.** On Figure 1-3, mark where “samples are acquired, ” “color is changed, ” “subsequent exposure is determined, ” and “file is saved.” Then answer: if an application issues an exposure adjustment request, what additional information is needed at minimum to confirm which frame it corresponds to?

### 1.4.3 The System Role of a Mobile Platform

This book uses Qualcomm platforms as the main thread for engineering practice, while establishing explainable teaching methods on ordinary computers. Platform resources help us understand how algorithms enter a system; the correctness of an algorithm still needs to be verified through its inputs, assumptions, and outputs.

Qualcomm’s Spectra materials provide examples of ISP processing and imaging capabilities; some product documents also explicitly distinguish hardware capabilities from actual end-to-end software support [7]. Therefore, the presence of a feature in chip documentation does not mean that ordinary applications can directly access all of its configurations. Chapter 15 further explains system layers and capability boundaries.

A CPU can handle control, general-purpose computation, and application logic. A GPU can serve computation or image tasks suited to its execution model. Public-source information on Qualcomm AI Engine Direct lists accelerator interfaces such as the Kryo CPU, Adreno GPU, and Hexagon NPU; the QNN toolchain involves model conversion, quantization, optimization, and deployment [8]. These describe platform roles and tool entry points; whether a specific model can run on a given backend also depends on the target device, runtime, and operator support.

When learning about a platform, we first create an offline reference, then check device capabilities, and finally compare actual outputs and runtime resources. Camera2 provides camera feature queries and request/result interfaces [5]; RAW and other outputs, as well as manual control capabilities, have corresponding capability declarations that must be queried for the actual camera [6]. There is no need to install an SDK for this chapter; for now, it is enough to be able to clearly diagram the data flow and access layers.

## 1.5 Fair Comparisons, Data Sources, and Reproducibility

### 1.5.1 Specify Comparison Conditions First

Evaluation methods should start from the question. If the question is “How does changing denoising strength affect flat regions and fine text edges?”, use fixed inputs, keep other processing and display conditions consistent, and then observe these two regions separately. If the camera, exposure, crop, and display size are all changed at the same time, the results may still be useful as a reference, but the effect of denoising strength cannot be explained in isolation.

Fair comparison does not require that all tasks be exactly the same. When comparing two complete camera systems, each may use its own processing, but the capture task, scene conditions, and output evaluation method should be specified consistently. When comparing algorithm modules, inputs and other modules should be held as constant as possible. First clarify the level of comparison, then decide which factors need to remain consistent. Figure 1-4 illustrates a controlled design in which only one factor changes.

```mermaid
flowchart LR
    X["Same input, same evaluation regions"] --> A["Baseline: setting A"]
    X --> B["Change: vary only the target factor"]
    A --> D["Standardize crop, display, and evaluation"]
    B --> D
    D --> E["Report benefits, degradations, and limitations by region"]
    U["If input, exposure, or scaling also changes"] -.-> C["Confounding variables arise<br/>Differences cannot all be attributed to the target factor"]
```

*Figure 1-4: Controlled design for a single change. A confounding variable is another change that may jointly explain the result with the target factor.*

Writing down the evaluation criteria before looking at the results helps avoid selecting only favorable regions. For a portrait by a window, one could specify in advance that the face, sky texture, and hand edges will be examined. For a teaching smoothing experiment, one could specify that flat regions and step edges will be evaluated separately. If outputs have different brightness or scaling, explain how they will be standardized and whether the standardization operation changes the phenomenon being observed.

**Worked example 1-12: Region-by-region comparison under fixed conditions.** Use A=[100, 104, 150, 148, 100, 98], one-based positions and endpoint replication. At every position, B is the mean of the current value and its right neighbor; C is the centered three-position mean. Their outputs are B=[102, 127, 149, 124, 99, 98] and C=[101.333, 118, 134, 132.667, 115.333, 98.667]. For example, C(3)=(104+150+148)/3=134. This common-grid comparison makes each method's effective support explicit. A sharper central plateau can coexist with stronger perturbation in flat regions; the full output and region protocol are needed before choosing a method.

**Reasoning and transfer.** All six output positions now use the same coordinate grid, reference and boundary policy. For the known teaching reference X=[100, 100, 150, 150, 100, 100], report positions 3–4 as the central plateau, positions 2–5 as the transition support and the entire signal separately. These sets overlap deliberately and must not be averaged as independent groups. Transfer question: if the reference is unknown, which claims about smoothness remain possible and which claims about true error must be withheld?

### 1.5.2 Baselines, Single Changes, and Failure Cases

A **baseline**is a reference method or setting for comparison. It need not represent the most advanced approach, but it must be clearly defined and verifiable. A**single change** modifies the approach around one factor to be tested; more complex studies can also use ablation to examine the contribution of each module individually.

When observing results, record them in three steps: first, describe where and how the change occurs; second, propose possible causes; third, identify which evidence supports the explanation and which checks remain incomplete. For example, “fluctuations in flat regions decrease, while the edge transition becomes wider” is more specific than “the image looks cleaner.” Only by combining this with the known smoothing rule can we further explain which neighborhood signals were mixed by the processing.

Failure cases help test assumptions. Does an averaging method that works in static regions remain effective in the presence of motion? Does a color estimate made on a gray scene remain reasonable when faced with a colored wall? Showing only successful images can obscure changes in conditions; reporting counterexamples helps define the limits of a conclusion.

Evaluation should also distinguish error relative to a reference, visual impression, and system cost. Without a ground-truth reference, one can report verifiable appearance changes and proxy metrics, but cannot directly call them errors in the true signal. More comprehensive metrics and statistical analysis are covered in Chapter 7.

### 1.5.3 Data, Configuration, and Evidence Records

Reproducibility first requires recording enough information for others to know what you processed, how you processed it, and how you compared it. For algorithm tasks, save at least the input identifier, parameters, version, and evaluation regions; for device tasks, also record the camera, system, interface capabilities, and actual capture conditions. Table 1-3 gives a minimum template for experiment records.

*Table 1-3: Minimum template for experiment records. More complex experiments require additional records relevant to the task, such as environment, random seed, and time.*

| Record item | Minimum requirement in this chapter | Question it helps answer |
|---|---|---|
| Data ID and source | Identifier and acquisition method for the file or teaching array | Was the same input processed? |
| Data representation | Dimensions, signal domain, range, and necessary metadata | What do the values represent? |
| Baseline and change | Method name, parameters, boundary rule | What was changed? |
| Evaluation conditions | Regions, crop, scaling, and calculation method | How were the results obtained? |
| Results and failures | Images or values, observations, and limitations | What conclusion does the evidence support? |
| Runtime conditions | Hand calculation / tool; for device experiments, add version, etc. | How can others verify it? |

If a performance metric has not been measured, write “not measured”; caches estimated from resolution should be labeled as estimates. Algorithm execution time, camera wait time, and application end-to-end time should also be reported separately. Recording the actual boundaries is more valuable than filling in a number that cannot be independently checked.

**Classroom exercise E04: Check the fairness of a comparison.** Two photos were taken using different exposures and different denoising parameters, and the second was also displayed at a smaller size. Someone concludes from this that “stronger denoising preserves more detail.” List the confounding variables, then design one comparison of algorithm modules and one comparison of complete camera systems.

## 1.6 Learning Path Through the Book and Qualcomm Practice Levels

### 1.6.1 From Fundamentals to Reconstruction and Systems

The book proceeds from “understanding data” to “control and evaluation, ” then to “making use of complementary information” and “entering the system.” Chapters 2 and 3 introduce optics, sensors, RAW, and the ISP; Chapters 4–7 discuss focus, exposure, color, and evaluation; Chapters 8–14 apply these fundamentals to HDR, low light, multi-camera imaging, bokeh, video, super-resolution, and learning-based ISPs; Chapters 15–18 connect these topics to Qualcomm systems, camera applications, on-device AI, and integrated design. Figure 1-5 shows the learning path through the book.

```mermaid
flowchart LR
    F["Part One: Chapters 1–3<br/>Problems, sensors, RAW, ISP"] --> C["Part Two: Chapters 4–7<br/>3A, color, evaluation, and tuning"]
    C --> R["Part Three: Chapters 8–14<br/>Multi-frame, geometry, video, and learning"]
    R --> S["Part Four: Chapters 15–18<br/>Qualcomm, applications, deployment, and projects"]
    F -.-> A["Learning throughout: assumptions, controls, failures, and resources"]
    C -.-> A
    R -.-> A
    S -.-> A
```

*Figure 1-5: Learning path through the book. The four parts build on one another (solid arrows), while assumptions, controls, failures, and resources are practiced throughout (dashed arrows).*

The core course selects six integrated submissions instead of requiring eighteen full labs. Each bundle combines the relevant chapter reading with one bounded implementation and an individual explanation, as summarized in Table 1-4.

*Table 1-4: Core six-bundle course structure and assessed deliverables.*

| Bundle | Prerequisite reading | Assessed work |
|---|---|---|
| B01 | Chapter 1; mathematics/data bridge | Protocol, input contract and evidence classification |
| B02 | Chapters 2–3; sampling bridge | RAW normalization/noise and ISP stages |
| B03 | Chapter 5; Chapter 7 comparison contract | Delayed constrained AE |
| B04 | Chapters 7–8 | Evaluation, registration and HDR validity |
| B05 | Chapter 9 after RAW/registration | Burst noise, motion and fallback |
| B06 | Chapters 15–16 | Replay, bounded resources and recovery |

Chapter 4 and Chapter 6 add focus and color-control interpretation. Chapters 10–14 supply geometry/video/learning substitutions within the course workload, rather than additional mandatory submissions. Chapter 17 extends CPU deployment; Chapter 18 organizes the capstone. The proposed 16-week course has 128–160 total hours, including 48 instruction and 32 guided hours; these remain estimates until student observations are available.

When studying, there is no need to treat each chapter as an isolated function. A portrait by a window involves sensor response, exposure, HDR, motion, and evaluation all at once; video bokeh involves depth, boundaries, timing, and resources. When a result is unexpected, look for the cause by tracing the relevant data and assumptions rather than repeatedly tuning only the final module.

### 1.6.2 Three Levels of Practice

This book uses three levels of practice. **T0 Offline algorithms** use interpretable inputs on an ordinary computer to help check the mathematics and data domains. **T1 Applications and inference** examine capture, processing, and output on Android devices whose capabilities have been verified (in this book, a Qualcomm Snapdragon reference phone and a Google Pixel), and validate on-device results. **T2 System extensions** involve low-level observation or extension when the BSP, source code, device, and permissions are all available and compatible; details depend on the platform.

Each level provides different evidence. An offline experiment can show that an implementation processed the input according to the specified rules; it cannot directly establish performance on a phone. A device experiment can record behavior under specific conditions; it cannot be used to infer behavior across all products in the same series. When reporting results, state which level they belong to.

**Classroom exercise E05: Attribution by level.** The same algorithm performs well in an offline experiment on an ordinary computer, but its results on a device are unexpected. Give two checks that could distinguish an “algorithm implementation error” from “platform condition differences, ” and explain what each of the three levels—T0, T1, and T2—can and cannot establish.

The undergraduate path emphasizes core concepts and foundational experiments, while the graduate path adds derivations, ablation studies, cross-scene evaluation, and resource analysis. When hardware is limited, first complete the offline problem, then clearly identify the parts of the platform that have not been validated.

### 1.6.3 Devices and Datasets Used in This Book

All real-device (T1) experiments in this book use two Android phones through the public Camera2 API, driven by the shared capture app in [`companion/common/android_app/`](../companion/common/android_app/). The **Qualcomm `p26` reference phone** (Snapdragon `vienna` platform, Android 16, Camera 0 `LEVEL_3`, 10-bit `BGGR` RAW at 4096 × 3072) is used where the Qualcomm camera stack and AI accelerators matter. The **Google Pixel 11 Pro XL (`kodiak`)** (Android 17, Camera 0 `FULL`, 12-bit `GBRG` RAW at 4080 × 3064, plus Wide/Tele cameras and hardware OIS/EIS) is used for color, multi-frame, multi-camera, video, and learning chapters. Table 1-5 maps each chapter to its device and dataset. Each dataset has lightweight summaries in `english/data/captures/<dataset>/` and full RAW/JPEG/video files in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

*Table 1-5: Devices and datasets used in each chapter.*

| Chapter | Device | Dataset | What was captured |
|---|---|---|---|
| 1 | Qualcomm `p26` | `ch01_p26` | 12 frames of a gray-and-color test chart: requested versus returned exposure, clamping, and gain |
| 2 | Qualcomm `p26` | `ch02_p26` | 33 full-resolution RAW frames: dark and flat pairs for the noise model at ISO 100 and 400 |
| 3 | Qualcomm `p26` | `ch03_p26` | 7 multi-stream captures (RAW, DNG, JPEG, YUV) for the stage-by-stage ISP |
| 4 | Qualcomm `p26` | `ch04_p26` | 37-frame focus sweep, dual-depth ROIs, weak texture, and lens-actuator timing |
| 5 | Qualcomm `p26` | `ch05_p26` | 28 frames: AE lock, exposure sweep, time/gain allocation, flicker, and a step response |
| 6 | Pixel 11 Pro XL | `ch06_kodiak` | 17 RAW + JPEG pairs: white balance, black-level offset, and CCM comparison with `p26` |
| 7 | Pixel 11 Pro XL | `ch07_kodiak` | 21 frames of a controlled scene for image-quality metrics and ISP tuning |
| 8 | Pixel 11 Pro XL | `ch08_kodiak` | 14-frame manual exposure bracket for HDR fusion and tone mapping |
| 9 | Pixel 11 Pro XL | `ch09_kodiak` | 23-frame locked low-light burst for multi-frame averaging |
| 10 | Pixel 11 Pro XL | `ch10_kodiak` | Simultaneous physical-camera streams for calibration, stereo depth, and zoom fusion |
| 11 | Pixel 11 Pro XL | `ch11_kodiak` | Optical depth-of-field series at f/1.68 and synthetic bokeh inputs |
| 12 | Pixel 11 Pro XL | `ch12_kodiak` | Four 30 fps handheld clips with 396 Hz gyroscope data, OIS/EIS off and on |
| 13 | Pixel 11 Pro XL | `ch13_kodiak` | Linear-RAW crops and a handheld burst for single- and multi-frame super-resolution |
| 14 | Pixel 11 Pro XL | `ch14_kodiak` | 12-frame exposure ladder for training and testing a learned ISP |
| 15 | — | — | No capture; Lab L15 is an offline buffer and queue simulation |
| 16 | Qualcomm `p26` | `ch16_p26` | Camera2 stream combinations, callback timing, buffers, and capture bursts |
| 17 | Qualcomm `p26` | `ch17_p26` | On-device model deployment with ONNX Runtime and QNN: latency, accuracy, and temperature |
| 18 | — | — | No new capture; the chapter reuses the datasets above |

Results from one phone describe that phone under the recorded conditions. When you repeat a lab on your own device, record its model, Android version, camera ID, and hardware level the same way, and expect different numbers.

### 1.6.4 From Chapter Experiments to Integrated Projects

Integrated projects select relevant chapters around a verifiable question. P01 builds an interpretable teaching camera; P02 studies HDR or multi-frame night photography; P03 connects a camera data stream to an on-device model; P04 reproduces a study and tests a single improvement. Detailed requirements for each project are provided in [Appendix A: Integrated Project Briefs](../projects/P01%3A%20Explainable%20Teaching%20Camera.md) (briefs P01–P04).

Begin this chapter by creating a “problem card”: What is the scene? What is the observed phenomenon? What are the candidate causes? Which baseline will be used? How will it be evaluated? Under what conditions might the method fail? What resources are needed? The problem card may be revised, but when revising it, explain how the new evidence changed the initial assessment.

An undergraduate project might ask, “How does smoothing strength affect flat regions and edges in the same input?” A graduate student could go further and ask, “Under what signal and error conditions is one neighborhood rule preferable to another?” The clearer the question, the easier it is for the subsequent model, data, and experiments to form a coherent body of evidence.

**Worked example 1-13: Device example—requested exposure and returned exposure are two different values.** In a Camera2 teaching scenario based on public API semantics, the request sent by the app and the returned result are paired asynchronously: results are matched to requests by frame number, and the exposure that actually took effect is read from `SENSOR_EXPOSURE_TIME` (nanoseconds) [Public documentation]. Suppose that, in the teaching scenario, the app requests an exposure of 10 ms [Teaching example values], while the result returns `SENSOR_EXPOSURE_TIME = 8000000` ns, or 8 ms [teaching values based on the semantics of public-source information]. Students can calculate immediately: the actual exposure is only $`8/10=0.8`$ times the requested value; to recover the same expected output level under a linear, unclipped gain model, gain would need to increase by a factor of $`10/8=1.25`$. This scales the recorded signal; it does not restore the photons lost to the shorter exposure or its signal-to-noise ratio. This difference illustrates the principle of fair comparison in Section 1.5: when reporting conditions, state the “actual value in effect, ” not “what I requested.” It also corresponds to the layered perspective in Section 1.6: in the T0 teaching simulation, the request takes effect according to the model, whereas on a T1 device, the returned capture metadata must be checked. This number is a teaching example, not a measurement from any device; measurements must be taken on T1/T2 devices. See Chapters 15–17 and their labs for the recording procedure. Class discussion question: If requests and results are not paired correctly, at which stage will a multi-frame algorithm first go wrong?

### 1.6.5 T1 Real-Device Evidence: Measuring Exposure, Clamping, and Gain on Qualcomm `p26`

**In plain terms.** Twelve photos of a test chart, taken with exposure time and ISO set by hand, show three things. The phone silently changes settings it cannot honor, so record what the camera reports it actually used, not what you asked for. RAW values double when exposure doubles, until pixels saturate and highlight detail is lost. Raising ISO brightens the image without collecting more light.

To connect the T0 models in this chapter directly to T1 hardware behavior, we captured a controlled 12-frame dataset of a printed neutral-gray and color test chart on a Qualcomm `vienna` device (`AEOTS` / `p26`, Android 16, API 36) using the Android Camera2 API (`LEVEL_3`, rear Camera 0). Querying `CameraCharacteristics` establishes the exact input contract before processing: active array 4096 × 3072, Bayer `BGGR`, black level 64, white level 1023 (10-bit RAW), hardware exposure range 0.0340 ms (34,016 ns) to 278.53 ms (278,527,260 ns), and sensitivity range ISO 50–3100.

Every shot recorded simultaneous `RAW_SENSOR` (`.raw16` and `.dng`) and `JPEG` frames together with its paired `CaptureRequest` and returned `TotalCaptureResult`. Focus (3.268 diopters) and white balance were locked to the auto-3A baseline across all manual shots so that only exposure time or ISO varied. Table 1-6 compares requested and actual Camera2 metadata, together with linear RAW statistics, for every shot.

*Table 1-6: Measured Camera2 request-versus-result metadata and linear RAW statistics from the Chapter 1 T1 capture on Qualcomm `p26` (`AEOTS`, Android 16). Linear RAW mean is computed as (DN − 64) / 959 across the full 4096 × 3072 sensor array; RAW Sat (%) reports the fraction of pixels at white level 1023.*

| # | Shot (AE Mode) | Req Exp (ms) | Act Exp (ms) | Δ Exp (%) | Act ISO | RAW Mean | RAW Sat (%) | JPEG Luma |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1A Auto baseline (AUTO) | AUTO | 10.000 | — | 50 | 0.0104 | 0.00% | 44.9 |
| 2 | 1B Clamp low (OFF) | 0.010 | 0.034 | +240.08% | 200 | 0.0003 | 0.00% | 5.0 |
| 3 | 1B 1 ms sweep (OFF) | 1.000 | 1.000 | +0.00% | 200 | 0.0040 | 0.00% | 30.3 |
| 4 | 1B 5 ms sweep (OFF) | 5.000 | 5.000 | +0.00% | 200 | 0.0203 | 0.00% | 56.8 |
| 5 | 1B 10 ms sweep (OFF) | 10.000 | 10.000 | +0.00% | 200 | 0.0407 | 0.00% | 79.6 |
| 6 | 1B 20 ms sweep (OFF) | 20.000 | 20.000 | +0.00% | 200 | 0.0820 | 0.00% | 114.1 |
| 7 | 1B 50 ms sweep (OFF) | 50.000 | 50.000 | +0.00% | 200 | 0.2059 | 0.00% | 164.7 |
| 8 | 1B Clamp high (OFF) | 500.000 | 278.508 | −44.30% | 200 | 0.7006 | 49.75% | 237.3 |
| 9 | 1C 0.5× exp, 1× ISO (OFF) | 5.000 | 5.000 | +0.00% | 50 | 0.0052 | 0.00% | 34.5 |
| 10 | 1C 1.0× exp, 1× ISO (OFF) | 10.000 | 10.000 | +0.00% | 50 | 0.0104 | 0.00% | 45.0 |
| 11 | 1C 2.0× exp, 1× ISO (OFF) | 20.000 | 20.000 | +0.00% | 50 | 0.0207 | 0.00% | 57.3 |
| 12 | 1C 0.5× exp, 2× ISO (OFF) | 5.000 | 5.000 | +0.00% | 100 | 0.0102 | 0.00% | 44.4 |

Figure 1-6 compares the real-device test-chart captures.

![Real-device test-chart comparison captured on Qualcomm p26 (AEOTS / vienna)](../figures-en/ch01/p26-ch01-comparison.png)

*Figure 1-6: Real-device test-chart comparison captured on Qualcomm `p26` (`AEOTS` / `vienna`). Top and middle rows show the Auto-3A baseline (1A) and manual exposure sweep at fixed ISO 200 (1B), illustrating how the neutral step wedge and color patches brighten smoothly from 1 ms to 50 ms before 49.75% highlight clipping washes out bright patches at 278.51 ms. Bottom row (1C) compares single-factor exposure scaling (5 / 10 / 20 ms at ISO 50) against an iso-brightness exposure/gain trade-off (5 ms at ISO 100).*

Figure 1-7 plots the quantitative verification of requested versus actual settings.

![Quantitative T1 verification on p26](../figures-en/ch01/p26-ch01-exp-verification.png)

*Figure 1-7: Quantitative T1 verification on `p26`. Left: requested versus returned `SENSOR_EXPOSURE_TIME` (Worked Example 1-13), confirming hardware clamping at 0.034 ms (+240.1%) and 278.51 ms (−44.3%). Right: normalized linear RAW mean versus actual exposure time at ISO 200, verifying the linear proportionality of Equation (1-1) across unsaturated captures (slope ≈ 0.0041 / ms) and sublinear rollover once nearly half of the pixels saturate.*

Three textbook principles become directly observable in this real capture:

1. **Always log returned metadata, not requested settings (Worked Example 1-13):** Requesting 0.010 ms or 500.0 ms does not fail the capture; instead, the HAL silently clamps exposure to 0.034 ms and 278.508 ms. Reporting only requested values would misstate the true light integration by −44.3% to +240.1%.
2. **Linearity holds until clipping destroys highlight differences (Equation (1-1) and Section 1.1.2):** Between 1 ms and 50 ms at fixed ISO 200, doubling exposure doubles the normalized linear RAW mean (0.0040 → 0.0203 → 0.0407 → 0.0820 → 0.2059). Once exposure reaches 278.51 ms, 49.75% of sensor pixels clip at 1023, collapsing bright grayscale steps and yellow/orange patches into flat white.
3. **Electronic gain matches output brightness without adding photons (Section 1.1.2):** Comparing Shot 10 (10 ms, ISO 50, RAW mean 0.0104, JPEG luma 45.0) with Shot 12 (5 ms, ISO 100, RAW mean 0.0102, JPEG luma 44.4) produces nearly identical brightness while halving motion-smear integration time—at the cost of collecting half as many incident photons. These T1 measurements characterize this specific `p26` device and lighting setup; Chapter 2 extends this protocol with dark frames and flat-field pairs to measure read noise and conversion gain quantitatively.

## Chapter Summary and Comprehension Check

Computational photography connects capture, models, and processing. It can make use of time, exposure, viewpoint, and learned priors, but each benefit comes with corresponding conditions. Image representation describes what the data means; 3A feedback determines or adjusts the corresponding capture and processing, while platform resources affect how methods are executed. Evaluation should be built around a clearly specified task, hold necessary conditions constant, and report failures and costs.

After completing this chapter, answer the following without looking at the main text:

1. What information in the input does a method use, and what assumptions does it add?
2. How does an image data flow differ from control feedback, and why should requests be checked against actual results?
3. Which conclusions are supported by the current evidence, and which conditions would require revalidation if they changed?

## Homework

Undergraduates complete H01–H06; graduate students complete the basic comprehension check and add H07–H08. Open-ended questions require reasons and a method of verification.

**H01 Concept: Define an imaging task.** Use a portrait by a window to describe a computational photography task. Specify the input, goal, information that can be used, and one limitation. Explain how your goal turns “make the image better” into a requirement that can be checked.

**H02 Concept: Draw the imaging and control flow.** Draw the process of taking a photo, marking RAW, ISP, image buffers, and output, and separately draw the AF, AE, and AWB feedback. Explain which arrows carry images, which carry statistics or control signals, and which actions affect subsequent capture.

**H03 Calculation: Representation and data volume.** Assume a resolution of 4000×3000, with three 8-bit RGB channels per position; the teaching Bayer RAW has one 12-bit sample per position, tightly packed. Ignore row alignment, metadata, compression, and container overhead. Calculate the bits, bytes, and decimal MB required for one frame in each case, where $`1\ \text{MB}=10^6\ \text{byte}`$. Explain why this does not allow you to determine actual detail, dynamic range, or final image quality.

**H04 Calculation: Does averaging make sense?** Four teaching readings at the same static location are 98, 102, 101, and 99. Calculate the mean and list the conditions needed to treat it as an estimate of the same signal. A second location lies on a moving edge, and its two readings are 30 and 90; calculate their mean, then explain why it may not represent the true edge at the target time. Propose one way to improve correspondence and one condition under which it might still fail.

**H05 Diagnosis: A phenomenon does not imply a unique cause.** For each of the following—“large dark-area grain, ” “bluish skin tone, ” and “ghosting on moving objects”—propose at least one candidate cause and one check. Choose one phenomenon, propose a second cause, and explain how a controlled comparison could distinguish the two.

**H06 Design: A controlled experiment for a portrait by a window.** Choose one factor, such as exposure time, number of fused frames, or a processing parameter. Specify the input, baseline, fixed conditions, evaluation regions, success criteria, and failure scenarios. If suitable real captures cannot be obtained, you may submit an experiment plan using synthetic data or existing data with appropriate permission, but state the limits of its conclusions.

**H07 Research: Examine a capability claim.** Select a computational-photography capability claim from this chapter or an accessible primary source listed below; if the local original EN01 is available, it is another permitted source. Record the section title or paragraph location. List its implicit conditions, design a way to verify it, and give a possible counterexample. If the original claim lacks measurement conditions, rewrite it as a testable statement.

**H08 Research: Input evidence and learned priors.** Design an evaluation plan for recovering small text or repetitive textures that distinguishes details supported by the input, results chosen by the prior, and erroneous details. Explain how reference data would be obtained and what limited conclusions can be made in the absence of a true reference. You may refer to Worked example 1-4 and reference [9], but training a network is not required for this chapter.

## Lab L01: Prepare an Interpretable Comparison Report from Real Android Camera2 Data

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 1: [`foundations.py`](../companion/chapter_01/foundations.py) (explicit linear operators, contract validation, convolution, and DFT), paired with the real-device capture harness in `english/companion/chapter_01/` (`capture_ch01.py`, `run_lab_l01.py`). Run: `PYTHONPATH=english python3 -m companion.chapter_01.foundations --output /tmp/ch01-foundations`.

This lab takes about 60–90 minutes and operates entirely on **real Android Camera2 RAW and JPEG captures**—no synthetic toy arrays are required. You can complete it using **either** live captures from a connected Android device via `adb` (Route A) **or** the verified Qualcomm `p26` test-chart dataset archived on Google Drive (Route B). The goal is to practice freezing the input contract, auditing requested versus actual hardware metadata, and comparing local averaging and exposure/gain trade-offs region by region on real sensor data.

### L01.1 Obtaining the Real-Device Dataset (Android `adb` or Google Drive)

#### Route A: Capture Live Data from an Android Device (`adb`)

Use any Android device that supports Camera2 `RAW_SENSOR` and `MANUAL_SENSOR` (such as Qualcomm `p26` / `AEOTS`, Android 16, `LEVEL_3`). Place a printed neutral-gray and color test chart (or a well-lit static textured scene with sharp dark-to-light boundaries) at a fixed distance in front of the rear camera.

**Step 1 — Verify `adb` connection and Camera2 capabilities:**

```sh
adb devices -l
adb -s <DEVICE_SERIAL> shell dumpsys media.camera | grep -E "supportedHardwareLevel|availableCapabilities|exposureTimeRange|sensitivityRange"
```

**Step 2 — Build and install the lightweight Camera2 capture companion (`com.book.camcapture`):**

```sh
bash english/companion/common/build_apk.sh
adb -s <DEVICE_SERIAL> install -r -g english/companion/common/build/book-camcapture.apk
```

**Step 3 — Capture the 12-frame Chapter 1 suite and generate the summary report:**

```sh
python3 english/companion/chapter_01/capture_ch01.py --serial <DEVICE_SERIAL>
python3 english/companion/chapter_01/analyze_ch01.py
```

The capture script records 12 simultaneous `RAW_SENSOR` (`.raw16` + `.dng`) and `JPEG` frames across Experiments 1A (Auto-3A baseline), 1B (requested vs. actual exposure sweep including low/high clamp tests), and 1C (single-factor exposure vs. ISO trade-offs), together with `capabilities.json`, `capture_ledger.json`, `dumpsys_media_camera.txt`, and `manifest_sha256.json` under `english/data/captures/ch01_p26/`.

#### Route B: Use the Archived Real-Device Dataset from Google Drive

If you do not have an Android `LEVEL_3` device connected locally, download the verified Qualcomm `p26` Chapter 1 dataset (`CH01-P26-20261203`, 12 frames, `4096 × 3072` `BGGR` 10-bit RAW + DNG + JPEG + full Camera2 ledgers) from Google Drive:

- **Chapter 1 Drive Folder:** <https://drive.google.com/drive/folders/1gYwpctOUONuYf9PrxxoJPai1jmPfJm4a>
- **Dataset Archive (`ch01_p26_dataset.tar.gz`, 229.6 MB):** <https://drive.google.com/file/d/1EWYvWOjnkaofZybSf9al066Nq15R-pqL/view>
- **Expected SHA-256:** `000c13954079e95f437753ad1c8108b2e4621399e0d93545509416b20635392e`

Verify the checksum and extract locally before running your analysis:

```sh
shasum -a 256 ch01_p26_dataset.tar.gz
tar -xzf ch01_p26_dataset.tar.gz -C english/data/captures/
```

*(To save local disk space after completing the lab, you may remove the extracted `.raw16`, `.dng`, `.jpg`, and `.tar.gz` files while keeping the lightweight reports, JSON ledgers, and `DRIVE_BACKUP.json` index in `english/data/captures/ch01_p26/`.)*

### L01.2 Fixed Processing Rules on Real Linear RAW Profiles

Rather than operating on fabricated numbers, extract real linear sensor samples from the unpacked 16-bit `RAW_SENSOR` captures using the exact hardware contract recorded in `capabilities.json` (on `p26`: `4096 × 3072`, `BGGR`, black level `b = 64`, white level `w = 1023`):

1. **Linearize one Bayer green sub-channel:** Select the `G1` channel (even rows, odd columns for `BGGR`) and normalize to linear dimensionless units `x = (v - b) / (w - b)` without intermediate clipping.
2. **Freeze a real flat-and-edge 1D profile:** Choose a fixed horizontal scanline segment of length `N = 128` green pixels crossing a crisp dark-to-light neutral patch boundary on the test chart. Take the noisier short-exposure capture (`003_1B_req_1ms_iso200.raw16`, actual exposure `1.000 ms`, ISO 200) as input $`A`$, and take the **exact same pixel coordinates** from the well-exposed unsaturated capture (`007_1B_req_50ms_iso200.raw16`, actual exposure `50.000 ms`, ISO 200), scaled by the actual returned exposure ratio $`t_A / t_{\mathrm{ref}}`$ read from `capture_ledger.json`, as the high-SNR reference $`X`$.
3. **Apply fixed local averaging filters:** Using endpoint replication for out-of-bounds indices (when $`i < 1`$, set $`A(i) = A(1)`$; when $`i > N`$, set $`A(i) = A(N)`$), compute the three-position average $`B`$ (Equation (1-5)) and five-position average $`C`$ (Equation (1-6)) directly on $`A`$:

$$
B(i)=\frac{A(i-1)+A(i)+A(i+1)}{3},\quad i=1,\dots,N \tag{1-5}
$$

$$
C(i)=\frac{A(i-2)+A(i-1)+A(i)+A(i+1)+A(i+2)}{5},\quad i=1,\dots,N \tag{1-6}
$$

Both averages act directly on the original linear input $`A`$. Do not filter $`B`$ a second time to produce $`C`$; that would become a cascaded triangular filter rather than a 5-sample box average.

### L01.3 Unified Region-by-Region Evaluation and Metadata Audit

Before computing any filter outputs, freeze two disjoint index sets along the `N = 128` scanline:

- **Flat interior set $`\Omega_f`$:** indices safely inside the uniform dark and bright neutral patch interiors (at least 4 samples away from any boundary).
- **Boundary edge set $`\Omega_e`$:** indices spanning the dark-to-light step transition where 3-sample and 5-sample windows cross the boundary.

For any output $`Z \in \{A, B, C\}`$, compute the mean absolute error relative to the exposure-scaled high-SNR reference $`X`$ over each fixed set (Equation (1-7)):

$$
\mathrm{MAE}_{\Omega}(Z)=\frac{1}{\lvert\Omega\rvert}\sum_{i\in\Omega}\lvert Z(i)-X(i)\rvert \tag{1-7}
$$

Here $`\lvert\Omega\rvert`$ is the number of samples in the set, and error is measured in normalized linear RAW units. Because $`X`$ is a real high-SNR measurement (not a noiseless oracle), explicitly record its actual exposure time, ISO, and saturation fraction alongside the error summary in Table 1-7:

*Table 1-7: Lab L01 spatial-filtering MAE and flat-patch noise comparison across flat and edge regions.*

| Method | Flat-set MAE ($`\Omega_f`$) | Edge-set MAE ($`\Omega_e`$) | Full-scanline MAE | Flat-patch noise std | Main observation |
|---|---|---|---|---|---|
| Unfiltered RAW input $`A`$ | Measured from `p26` | Measured from `p26` | Measured from `p26` | Measured from `p26` | Baseline short-exposure noise |
| Three-sample average $`B`$ | Measured from `p26` | Measured from `p26` | Measured from `p26` | Measured from `p26` | Compare flat gain vs. edge blur |
| Five-sample average $`C`$ | Measured from `p26` | Measured from `p26` | Measured from `p26` | Measured from `p26` | Larger smoothing vs. wider edge smear |

In addition to the filtering comparison, complete two real-device audits directly from `capture_ledger.json`:

1. **Request-vs-result audit (Exp 1B):** Tabulate requested versus actual `SENSOR_EXPOSURE_TIME` and `SENSOR_SENSITIVITY` for all 12 frames, identify where the HAL clamped requests (`0.034 ms` low clamp and `278.508 ms` high clamp on `p26`), and report `RAW Sat (%)` for every shot.
2. **Single-factor exposure vs. gain audit (Exp 1C):** Compare `009_1C_exp_0p5x_iso_1x`, `010_1C_exp_1p0x_iso_1x`, `011_1C_exp_2p0x_iso_1x`, and `012_1C_exp_0p5x_iso_2x` under identical crop and display scale, contrasting the matched brightness of `10 ms / ISO 50` and `5 ms / ISO 100` against their flat-patch noise standard deviations.

### L01.4 Procedure, Report Template, and Research Extension

Suggested sequence: 15 minutes to capture via `adb` or download and verify the Google Drive archive; 15 minutes to inspect `capabilities.json` and `capture_ledger.json` and write down predictions; 25 minutes to run the linear RAW filtering and exposure/gain comparisons; 20 minutes to interpret flat-versus-edge trade-offs and clipping; and 10 minutes to verify all file hashes and figure labels.

Submit a 1–2-page Markdown report containing the device/archive provenance (`manifest_sha256.json`), Camera2 contract, scanline coordinates and evaluation sets, numerical tables, plots using a shared axis scale, observations, explanations, and limitations. Answer three questions:

1. Does a reduction in flat-patch noise and $`\mathrm{MAE}_{\Omega_f}`$ prove that local averaging improved the entire scanline?
2. Why does a 5-sample window hurt $`\mathrm{MAE}_{\Omega_e}`$ near the patch boundary even when it improves $`\Omega_f`$?
3. Why is the exposure-scaled `50 ms` real capture a *high-SNR empirical reference* rather than an exact noiseless ground truth, and what errors remain if the camera shifts slightly or if highlights saturate?

**Graduate extension:** Repeat the filtering test on the **high-SNR `50 ms` frame itself** (`A = X`, zero exposure scaling) to isolate pure spatial edge-blur bias from shot/read noise, and separately compare the `10 ms / ISO 50` versus `5 ms / ISO 100` frames across all four Bayer color planes (`B, G1, G2, R`) to check whether gain scaling behaves identically across channels.

Suggested grading: provenance and Camera2 contract 20%; procedure and frozen conditions 20%; request-vs-result and region-by-region calculations 25%; visual/quantitative evidence 20%; failures and limitations 15%.

**Report template**

```markdown
# L01 Real-Device Image Comparison Report

## Question and prediction
Describe the capture/filtering factor tested and your pre-measurement predictions.

## Device contract and data provenance
Source: Android adb capture (device serial) OR Google Drive archive ch01_p26_dataset.tar.gz
Archive SHA-256: 000c13954079e95f437753ad1c8108b2e4621399e0d93545509416b20635392e
Camera contract: 4096x3072 BGGR, black=64, white=1023, focus & WB locked
Scanline row & columns, flat set Omega_f, edge set Omega_e, boundary rule: endpoint replication

## Outputs and evaluation
1. Request-vs-actual exposure & saturation table (Exp 1B)
2. Flat vs. edge MAE and noise std table for A, B, and C (Equations 1-5 to 1-7)
3. Exposure vs. ISO comparison table (Exp 1C: 10 ms/ISO 50 vs. 5 ms/ISO 100)

## Observations and explanation
Separate direct observations from physical/algorithmic causes and supporting evidence.

## Failures, limitations, and follow-up validation
Document clamping, highlight clipping, reference-noise limits, and next controlled test.
```

### L01.5 Implementation Check and Unfamiliar Scene Transfer

Implement `mean_filter` (endpoint replication, validating nonnegative radius) and `mae` (zero-based index sets, validating equal lengths and nonempty sets) in Python, or extend the companion lab harness `english/companion/chapter_01/run_lab_l01.py` against your extracted `ch01_p26` directory:

```sh
python3 english/companion/chapter_01/run_lab_l01.py --data-dir english/data/captures/ch01_p26
```

Verify three sanity checks before trusting your numbers: (1) a constant array stays constant, (2) radius `0` returns the input unchanged, and (3) moving the evaluation window across a different color patch boundary (for example, red-to-orange or white-to-background) changes $`\Omega_e`$ error predictably without silently altering $`\Omega_f`$. Submit your code, exact CLI commands, fixed-region tables, plots, and an individual explanation of how real sensor noise and clamping compare with the idealized equations in Sections 1.1–1.2.

## Project Starting Point: Submit a Problem Card

Choose a question from a case in this chapter or a scenario that interests you. In no more than one page of Markdown, specify the scenario, phenomenon, possible causes, baseline, evaluation regions, possible failures, and resource constraints. This chapter requires only a problem card, not implementation of a complete camera application.

For example, P01 could start with “the effect of local averaging on edges under fixed input”; P02 could pose the question “does frame averaging provide the same benefit under static and motion conditions”; P03 could prepare an investigation of “how camera requests correspond to output results”; P04 could design a counterexample to a hypothesis in an original study. Subsequent chapters will gradually add methods, data, and system evidence.

## Key Terms

Table 1-8 lists the key terms and abbreviations introduced in this chapter.

*Table 1-8: Key terms and abbreviations in Chapter 1.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Computational photography | Computational photography | Jointly designing capture, models, and processing around a task |
| Observation and reconstruction | Observation and reconstruction | The data acquired and the process of estimating a target signal from it |
| Prior | Prior | Additional knowledge or constraints concerning an unknown signal |
| Image signal processor / ISP | Image signal processor | A resource that performs corresponding corrections, reconstruction, color processing, and other operations |
| Autofocus / AF | Autofocus | Selection and adjustment of focus state |
| Auto exposure / AE | Auto exposure | Automatic selection of exposure-related settings |
| Auto white balance / AWB | Auto white balance | Illumination estimation and related color adjustments |
| Registration | Registration | Establishing correspondences between different observations |
| Baseline and ablation | Baseline and ablation | A comparison against a clearly defined reference that tests the contribution of individual factors |
| Metadata | Metadata | Information describing observation conditions, format, time, or state |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.

[2] LEVOY M. Light Fields and Computational Imaging. *IEEE Computer*, 2006. Author page: <https://www-graphics.stanford.edu/papers/lfphoto/>. For understanding the connection between capture design and computational reconstruction.

[3] HASINOFF S W, et al. Burst photography for high dynamic range and low-light imaging on mobile cameras. *ACM Transactions on Graphics*, 2016. DOI: 10.1145/2980179.2980254. Authors’ publicly available paper: <https://people.csail.mit.edu/hasinoff/pubs/HasinoffEtAl16-hdrplus.pdf>. Further reading for Chapters 8 and 9.

[4] EMVA. *EMVA 1288, Release 4.0 Linear*, 2021. <https://www.emva.org/wp-content/uploads/EMVA1288Linear_4.0Release.pdf>. For reference on linear signal models, noise, and conditions of applicability; this chapter’s teaching experiment does not constitute an EMVA standard measurement.

[5] Android Developers. *android.hardware.camera2*; *Camera capture sessions and requests*. <https://developer.android.com/reference/android/hardware/camera2/package-summary>; <https://developer.android.com/media/camera/camera2/capture-sessions-requests>. References for camera requests, results, buffers, and capability queries.

[6] Android Open Source Project. *CameraMetadata.java*. <https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/hardware/camera2/CameraMetadata.java>. Public definitions of camera capabilities and control metadata; query device-specific support in practice.

[7] Qualcomm. *Qualcomm Spectra 480*. <https://docs.qualcomm.com/doc/80-88500-4/topic/124_Qualcomm_Spectra_480.html>. ISP information for a specific platform, used to illustrate system roles and the boundaries of hardware/software capabilities; it is not a specification for all Snapdragon models.

[8] Qualcomm. *Qualcomm AI Engine Direct SDK*; *QNN SDK overview*. <https://www.qualcomm.com/developer/software/qualcomm-ai-engine-direct-sdk>; <https://docs.qualcomm.com/doc/80-70015-15B/topic/qnn.html>. Entry points for on-device computing resources and deployment tools; verify the specific version and backend in platform experiments.

[9] BLAU Y, MICHAELI T. The Perception-Distortion Tradeoff. *CVPR*, 2018: 6228–6237. <https://openaccess.thecvf.com/content_cvpr_2018/html/Blau_The_Perception-Distortion_Tradeoff_CVPR_2018_paper.html>. Recommended graduate reading; discusses the relationship between perceptual quality and distortion evaluation.
