# Chapter 16: Android Camera Applications and Qualcomm Practice

A capture request specifying 10 ms exposure and a successfully saved image do not establish that the image actually used 10 ms. Requests, complete results, and images are different objects and may arrive in different orders. The foundation of a camera application is a verifiable frame contract: what the device permits, what was requested, what actually returned, which frame an image belongs to, who owns the buffer, and how failures are recovered. This chapter establishes that data flow before discussing 3A, RAW, and inference integration.

**Learning objectives**

1. Query capabilities, formats, sizes, and combinations; select an executable baseline and record gaps.
2. Associate requests, results, and images by frame number/timestamp, saving actual parameters and layout.
3. Manage preview, capture, processing, saving, closing, and recovery, checking release and backpressure.

The six theory sections take 10/15/20/20/15/10 minutes, totaling 90 minutes. L16 takes about 4 hours as guided work and homework in week 14. T1 captures live Camera2 telemetry on a Qualcomm Android device (`p26`, Snapdragon `VIENNA`, Android 16 API 36, `LEVEL_3` Camera2) using 100% public `android.hardware.camera2.*` APIs; T0 replays the same bounded frame-contract logic offline without a phone. Both the host Python replay (`english/companion/chapter_16/`) and the signed Android Camera2 harness (`english/companion/common/android_app/`) have been compiled, installed, and verified end to end on real Qualcomm hardware.

Prerequisites: Chapter 15 ownership/resources, Chapter 12 clocks and Chapter 2/Chapter 3 signal domains. Allow 60–90 minutes reading and four hours for the combined replay and live Camera2 lab. Public Android Camera2 APIs (`compileSdk` / `targetSdk` 36, `minSdk` 30) define the build contract with zero private vendor SDK dependencies.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_16/`](../companion/chapter_16/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_16)) — lab runner [`run_lab_l16.py`](../companion/chapter_16/run_lab_l16.py); device capture and analysis [`analyze_ch16.py`](../companion/chapter_16/analyze_ch16.py) and [`capture_ch16.py`](../companion/chapter_16/capture_ch16.py). Device captures use the shared Android app in [`companion/common/android_app/`](../companion/common/android_app/).
- **Captured data (in this repository):** [`english/data/captures/ch16_p26/`](../data/captures/ch16_p26/) — lightweight summaries, CSVs, and metadata from the Qualcomm `p26` reference phone; read the [Chapter 16 real-device report](../data/captures/ch16_p26/CH16_REPORT.md) first.
- **Captured data (Google Drive):** [Chapter 16 dataset folder (`ch16_p26`)](https://drive.google.com/drive/folders/1MJvAMTRP0GW2FLhNCkP-CoUdqmlmYprc) holds the full RAW/JPEG/video archive; all chapters are in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 16.1 Android Camera Layers and Camera2

### 16.1.1 Application interfaces and internal implementation

Camera2 lets applications organize devices, output sessions, requests, and results, making settings and metadata observable for this textbook. Qualcomm examples depend on the actual device and runtime; a public interface does not grant arbitrary access to commercial ISP nodes. Chapter 15's framework/HAL/implementation/hardware relationships become concrete objects here.

**Worked example 16-1: Objects and evidence.** A request specifies 10 ms, the complete result reports 8 ms, and the image timestamp matches that result. Save 8 ms as actual exposure and retain the requested 10 ms for diagnosis. Saving only application parameters can wrongly imply that control took effect. Check automatic modes, capabilities, constraints, and association too.

### 16.1.2 Callback time is not exposure time

Callbacks can occur after capture and be delayed by scheduling, copying, and saving. An application monotonic clock records arrival and processing; sensor time identifies exposure-related information. Subtracting them requires known time sources. Storing both in ns does not guarantee a shared timebase.

**Worked example 16-2: An earlier frame arriving later.** Image A has sensor time 1,000,000,000 ns and B has 1,033,333,333 ns, but B's callback arrives first. Callback order cannot redefine capture order. Queues may reorder or discard frames; logs must retain capture and arrival fields instead of one generic “timestamp.”

**Reasoning and transfer.** Sort capture order by sensor timestamps 1,000,000,000 then 1,033,333,333 ns; retain B-first callback order as a separate field. Transfer: declare SENSOR_INFO_TIMESTAMP_SOURCE UNKNOWN and explain why arrival-minus-sensor cannot be called measured latency.

### 16.1.3 Baseline and extensions

The baseline uses one rear camera, preview and YUV saving, automatic controls, and complete results. Lifecycle and association objectives remain achievable without RAW, manual, or multicamera capabilities. RAW algorithms need the corresponding domain and metadata; renaming YUV as RAW is not an alternative.

The Chapter 16 companion suite combines the offline bounded replay (`english/companion/chapter_15/replay.py`, re-exported via `english/companion/chapter_16/`) with the shared `BookCamCapture` Android Camera2 app (`english/companion/common/android_app/`, including `Ch16BenchRunner.java`). All live device measurements use public Camera2 APIs without private vendor tags; T2 system-level CamX/CHI extensions additionally require a matching BSP and platform permissions.

### 16.1.4 The data contract precedes algorithms

Every saved frame associates at least the camera/session, request tag, complete-result frame number, sensor/image times, actual settings, files, format, dimensions, and layout. Retain missing-image or missing-result states. Deleting failures and showing only successful images changes success rates and the time sequence. Figure 16-1 shows how requests, results, and images relate to one another.

![Camera2 objects](../figures-en/ch16/objects.svg)

*Figure 16-1: Camera2 objects. A CameraDevice opens a capture session with target Surfaces; each CaptureRequest yields a CaptureResult (metadata) and an Image (from an ImageReader), which the app pairs by sensor timestamp or frame number.*

## 16.2 Capabilities, Formats, Sizes, and Camera Selection

### 16.2.1 Query instead of guessing

Save device, system/API, camera ID, lens facing, hardware level, capabilities, output formats, and sizes. Camera IDs are interface identifiers; 0 cannot arbitrarily mean rear and 1 front. The reference queries facing to select a rear camera and explicitly errors if none matches.

**Worked example 16-3: No RAW capability.** If the supported output formats include only YUV and JPEG, the baseline can still capture metadata and process the Y plane. Reading DNG black/white levels cannot be mandatory. Mark the RAW extension unavailable, use offline teaching RAW to learn the signal domain, and retain the gap in real capabilities.

### 16.2.2 Sizes and stream combinations

A format's presence does not establish that arbitrary combinations can create a session simultaneously. Sizes, formats, hardware level, and platform restrictions jointly determine configurations. The reference selects YUV and preview sizes near 640×480 from public lists, but actual combination support requires successful configuration. Failure logs cannot be relabeled as support.

**Worked example 16-4: Two meanings of support.** A query listing full-resolution YUV and a JPEG size establishes only their individual lists. Preview + full-resolution YUV + JPEG may fail. Verify a small baseline combination, then add one stream, retaining configuration differences and errors rather than inferring combinations from format lists.

### 16.2.3 Capability and actual behavior

Manual capability still requires the correct mode, target, and result checks. Queried ranges do not mean every requested value applies unchanged in every frame; 3A, frame duration, and session configuration may constrain it. Separate requests and results. Leave missing fields empty with reasons rather than fabricating zeros.

The reference application's baseline is AUTO and has no manual-exposure interface. It saves actual 3A results for observation. A manual extension must verify capabilities, disable or adjust the relevant automatic controls, and record requested ranges and actual returns. The baseline does not establish that manual control was tested.

### 16.2.4 Equivalent objectives without a device

T0 supplies capability templates, image planes, and unordered events for association, stride reading, queues, and recovery. The equivalence concerns assessable data-contract logic, not camera quality or device performance. Replay source is explicitly synthetic; model and actual capability fields are empty.

The device route uses the same field templates with real queries and interface semantics. Without a phone, students can still explain frame identity, backlog, and the need for close. Replay times are not phone response times. Grade evidence and objectives, not hardware class.

## 16.3 Sessions, Surfaces, Requests, and Results

### 16.3.1 Lifecycle states

Obtain permission and a usable Surface before opening and configuring the device. Submit preview and capture only after configuration succeeds. Recreate resources after closing; do not reuse old Surfaces or closed sessions. The state machine distinguishes opening, configured, capturing, closing, and closed, with explicit failure destinations.

**Worked example 16-5: A stale asynchronous open callback.** If an old onOpened arrives after the app enters the background, close that old device rather than restarting preview. The reference uses session generation and active checks to prevent old callbacks affecting new sessions. Replay epochs similarly prevent cross-session timestamp association.

**Reasoning and transfer.** Opening captures a generation token. After onPause advances generation, a callback with the old token must close its own device and return. Transfer: reopen and reuse the same numerical timestamp; the new session key must not match an old image/result. Figure 16-2 shows the camera lifecycle and its recovery paths.

![Camera lifecycle and recovery](../figures-en/ch16/lifecycle.svg)

*Figure 16-2: Camera lifecycle and recovery. The normal path runs from querying capabilities to closing and releasing the device; an error, disconnection, or lost Surface leads to draining queues, closing Images, and a clean reopen (dashed arrows).*

### 16.3.2 Repeating and single captures

Repeating requests continuously provide preview; a single capture inserts a specific save task. Each request specifies target Surfaces, template, controls, and application tag. Tags help associate requests, while frame numbers come from results. Images do not necessarily carry application request tags; numbering images alone does not replace result association.

The reference preview targets only TextureView, while single YUV captures target ImageReader with incrementing tags and recorded AUTO settings. Result callbacks process only these single-capture complete results; other preview results cannot directly pair with saved images. Multistream extensions must define the outputs belonging to each frame.

### 16.3.3 Partial and complete results

Partial metadata may arrive in batches; a complete result provides the complete record of a capture. Implementations can use TotalCaptureResult or an explicit merging rule, but the first partial result cannot imply that all fields exist. Specify fields, frame numbers, and missing values. Count unique frame numbers rather than callbacks; several metadata callbacks can belong to one frame.

**Worked example 16-6: Multiple callbacks are not multiple frames.** Two partial results followed by a complete result for one frame should produce one final frame record. Incrementing saved-image numbers on every callback invents frames and mismatches. The reference uses complete results; partial results do not participate in pairing.

**Reasoning and transfer.** Partial callbacks enrich one frame; TotalCaptureResult completes that capture. Count frame number once, not callbacks. Transfer: remove a normally available result key and retain a missing value/reason rather than substituting zero.

### 16.3.4 Failures belong to the sequence

Record request failure, configuration failure, disconnection, missing image, and missing result separately. Clean up unmatched images after timeout, but release acquired Images regardless. Waiting indefinitely for metadata can exhaust resources. The association ledger has total capacity and timeout, and duplicate timestamps become errors instead of overwriting trusted records.

Keep actual frame numbers and request tags separate from application sequence numbers, and record unfinished counts when closing. T0 generates failures and callbacks after closing, then opens a new session and pairs identical numerical timestamps under a new epoch. This checks recovery logic, not hardware faults.

## 16.4 Image Buffers, Timestamps, and Threads

### 16.4.1 Association and clocks

The baseline limits association to verified image/result timestamp semantics for the same camera and session. Replay keys are (epoch, sensor timestamp), with equal declared timebases. Cross-camera, repackaged multimedia, and other output paths cannot automatically use exact equality; check their APIs.

**Worked example 16-7: Unordered association.** Results 101/102 have times 1,000,000,000/1,033,333,333 ns. The later image arrives first, then the earlier, so pairing order is 102, 101. The sensor interval is 33,333,333 ns, nominally about 30 fps; callback intervals are not substitutes. An UNKNOWN time source cannot directly support precise differences against other subsystems.

**Reasoning and transfer.** Key images by verified sensor/image timestamp and session; frame 102 matches 1,033,333,333 even if its callback precedes 101. Interval 33,333,333 ns corresponds nominally to 30 fps. Transfer: inject an unmatched image and expire by application arrival clock, not subtraction across unknown clocks. Figure 16-3 illustrates unordered pairing and missing items.

![Pairing results and images that arrive out of order](../figures-en/ch16/pairing.svg)

*Figure 16-3: Pairing results and images that arrive out of order. A ledger keyed by (session, SENSOR_TIMESTAMP) matches result #101 with Image A and result #102 with Image B, and expires orphans that never find a partner.*

### 16.4.2 YUV planes and strides

Read YUV_420_888 planes using the Image's rowStride and pixelStride; do not assume contiguous NV12 or I420. Save each plane's dimensions and addressing rules, with cropRect identifying the valid region. Color conversion needs range and color information. Y values are not directly linear RGB radiance.

**Worked example 16-8: Plane addressing.** A 2×2 plane with rowStride 4, pixelStride 2, and bytes [32, 0, 64, 0, 96, 0, 128, 0] contains valid values [[32, 64], [96, 128]]. Copying the first four bytes contiguously reads padding zeros. Addressing is origin + y×rowStride + x×pixelStride; the last valid location must lie within buffer.limit.

**Reasoning and transfer.** Offsets 0, 2, 4, 6 read 32, 64, 96, 128. With nonzero ByteBuffer.position, add that origin before checking the last byte against limit. Transfer: origin 1 gives offsets 1, 3, 5, 7; a limit 7 excludes the last sample and must be rejected.

### 16.4.3 Closing and copying lifetimes

After acquiring an Image, copy required data while it remains valid and close it in finally on every success/failure path. Workers cannot read Plane buffers after the Image closes, and waiting for results must not retain many Images indefinitely. The reference saves copied plane arrays and immediately releases Images; subsequent pairing and file writing hold no Image.

```java
Image image = reader.acquireNextImage();
try {
    // Copy using strides while the current Image is valid; record timestamp and layout.
} finally {
    if (image != null) image.close();
}
```

**Worked example 16-9: Buffer exhaustion.** With maxImages=3, acquiring another Image while holding three unclosed Images may fail. Increasing maxImages raises memory use without solving persistent leaks. Acquiring the latest image also needs sufficient headroom to discard old images; the API name does not automatically eliminate all backpressure.

**Reasoning and transfer.** Holding three acquired Images with maxImages 3 exhausts acquisition capacity. Latest-image discard needs two spare acquired slots: maxImages−held≥2. Transfer: with max 3/held 2, latest acquisition has only one slot and cannot discard as intended; closing is still necessary.

### 16.4.4 Bounded work queues and dropped frames

Do not accumulate heavy processing and large file writes without bounds in capture callbacks. Copying still requires timing and copied arrays occupy memory. Queues need limits and rejection/fallback. Retaining every frame suits recording, while taking the latest suits some low-latency tasks. Choose according to the objective.

**Worked example 16-10: Service slower than input.** At 30 fps input and 45 ms single-thread service per frame, service capacity is about 22.22 fps, a deficit of 7.78 fps. A continuous approximation gives 23.33 frames of net backlog in three seconds. Finite sequences also depend on the first frame and draining; L15's events can simulate this exactly. A larger queue increases delay, not stability.

**Reasoning and transfer.** Capacity 1000/45=22.222 fps, deficit 30−22.222=7.778 fps; continuous three-second backlog 23.333 frames. Transfer: run finite events with a chosen capacity/drop policy; do not round this approximation into an exact drop count.

## 16.5 3A Behavior, RAW/YUV, and Offline Processing

### 16.5.1 Save actual 3A behavior

Separate requested exposure, ISO, frame duration, control modes, and triggers from actual result values/states. AUTO requests may omit manual exposure while returned exposure and AE state remain observable. AF/AWB fields may be missing by device. Disabling automatic control requires capability checks and correct state transitions, not guesses.

**Worked example 16-11: Locking and actual values.** The application intends fixed exposure but AE remains automatic, producing 8, 10, 12 ms results. Check modes, lock support, and request sequence before association and frame duration. Slider values alone do not establish faulty device control. The baseline is AUTO; manual extensions are separate.

### 16.5.2 RAW needs interpretive metadata

RAW extensions require black/white levels, Bayer arrangement, active area, layout, exposure, gain, and color-related fields. DNG packages this information, but domain, range, and phase still need checking after reading. YUV has already undergone imaging processing; it cannot recover unprocessed RAW noise or black levels.

**Worked example 16-12: Domains are not equivalent.** A Y-plane value of 128 is a luma code under a specified encoding/range, not directly linear response 0.5 to which Chapter 2's noise variance can be applied. Even normalization to 0–1 requires a documented conversion. RAW experiments use explicit RAW contracts, with T0 references when capabilities are unavailable.

### 16.5.3 Offline processing and output

Trustworthy offline processing begins with complete layout and actual results. The replay simply normalizes copied Y values for PNG viewing, without inferring linear color or JPEG quality. The reference app saves three tightly packed plane copies and original stride metadata without converting directly to RGB. cropRect is separate; the full array is not necessarily valid scene content.

Inference integration requires a fixed YUV-to-model conversion and target size. Verify fixed saved frames before live queues, avoiding simultaneous capture/model/display changes that obscure diagnosis. Chapter 17 reuses frames and input hashes, separating numerical results from device timing.

### 16.5.4 Consistency of requests, results, and files

Each saved image's metadata includes request tag, actual frame number, sensor/image timestamps, actual fields, plane dimensions/strides, crop, and files. Save success means the file actually finished writing, not merely that pairing succeeded. Rejected writes and disk failures after pairing still require error records.

Session ledger keys have capacity, timeout, and duplicate history. The Java core bounds duplicate history to 128 entries. Timeouts use application-monotonic arrival time, without subtracting uncertain sensor time across timebases. Saving and recovery must not leak unmatched records from a previous session.

## 16.6 Lifecycle, Failure Recovery, and Experimental Logs

### 16.6.1 Stopping and closing order

When entering the background or closing a task, stop requests, close session/device, clean up ImageReader, Surfaces, and queues, then terminate threads. Capture old resources locally so asynchronous closing cannot close a new session. Generation checks and epochs prevent stale callbacks pairing with new records.

The reference implements basic background/foreground recovery, without claiming verification of every hardware-disconnection path. Configuration failure reports an error; close, reopen, and adjust a verified combination. Device tests should repeat preview–save–background–foreground, recording threads, buffers, and failures.

### 16.6.2 Reviewing injected failures

T0 includes unordered events, duplicates, images without results, results without images, configuration failure, callbacks after closing, and reopening. Retain all failures. Release counts simulate lifecycle rather than real HAL buffers, while Section 16.6.5 and Lab L16 verify live `onConfigureFailed`, `maxImages = 3` `IllegalStateException`, and `CAMERA_DISCONNECTED` lifecycle guards directly on Qualcomm `p26` hardware. Figure 16-4 shows plane copying and work queues.

![Safe buffer handling](../figures-en/ch16/buffers.svg)

*Figure 16-4: Safe buffer handling. Copy the Y, U, and V planes using rowStride and pixelStride, close the Image immediately so the ImageReader (maxImages = 3) never runs out, and hand the copy to a bounded worker queue with a drop policy.*

### 16.6.3 Reproducible logs

Logs distinguish event, epoch, request tag, frame number, sensor time, arrival clock, actual settings, image layout, pairing, saving, and error. State units and sources for different timebases, and do not fill missing fields with zeros. Real-time drops require reasons and totals; failed frames stay in denominators.

Fixed input events and program versions make replay deterministic. Compare actual capture statistics only under matching task/device conditions. PC replay speed is not phone end-to-end latency; device support fields come only from real queries and execution records.

### 16.6.4 Moving into application projects

P03 first completes a stable capture–result–file chain, then adds fixed processing or a model. Data flow and numerical checks precede acceleration, and system boundaries precede private extensions. P01/P02 must confirm domains and metadata before using real data; JPEG cannot impersonate linear RAW. Figure 16-5 shows which logs serve as evidence.

![Fields of a reproducible capture log, grouped as identity, requested settings, actual result values, clocks, and pipeline health](../figures-en/ch16/logging.svg)

*Figure 16-5: Fields of a reproducible capture log, grouped as identity, requested settings, actual result values, clocks, and pipeline health.*

### 16.6.5 Live Qualcomm `p26` Camera2 Telemetry, Zero-Copy `HardwareBuffer`, and Computational Photography Bursts

**In plain terms.** These measurements check this chapter's rules on a real Qualcomm phone. Five results matter most. (1) A format being supported does not mean that every combination of streams works: the phone accepted up to four simultaneous streams but rejected five. (2) Callbacks for the same frame arrive in an unpredictable order, so results and images must be paired by sensor timestamp, not by arrival order. (3) Copying a full-resolution RAW frame on the callback thread takes longer than one 30 fps frame interval (38.7 ms versus 33.3 ms), whereas handing over a `HardwareBuffer` is almost free. (4) Holding more Images than `maxImages` throws an exception, which closing each Image in a `finally` block prevents. (5) A single `captureBurst()` delivers exactly the requested exposures, which HDR (Chapter 8) and multi-frame denoising (Chapter 9) depend on. The remaining numbers, such as device identifiers, per-stream latencies, and temperatures, are recorded so that you can compare your own device with them; read Table 16-1 with these five points in mind.

To ground Sections 16.1–16.6 in real Qualcomm hardware, the companion harness [`capture_ch16.py`](../companion/chapter_16/capture_ch16.py) and `Ch16BenchRunner.java` were executed on the attached Qualcomm `p26` device (Snapdragon `VIENNA`, `soc_id = 669`, `Adreno 622 v1`, Android 16 API 36, Camera 0 `LEVEL_3`, `SENSOR_INFO_TIMESTAMP_SOURCE = REALTIME`). On this platform, the vendor HAL exposes `android.hardware.camera.provider.ICameraProvider/vendor_qti/0` (Qualcomm CamX/CHI) alongside public compute libraries (`libOpenCL.so`, `libcdsprpc.so`, `libfastcvopt.so`). Four live experiments (`16A–16D`) test every contract in this chapter:

1. **Multi-stream session matrix (`16A`, 10 combinations):** Nine configurations (`S1–S9`, up to four concurrent streams `YUV 640×480 + YUV 1920×1080 + RAW 4096×3072 + JPEG 3840×2160` and dual `RAW_SENSOR`) configured cleanly (median `open = 22.5 ms`, `config = 55.7 ms`, `close = 959.3 ms`). The long close time shows how slow CamX session teardown is when an app moves to the background. Adding a fifth simultaneous stream (`S10`: `3× YUV + RAW + JPEG`) failed with a real `onConfigureFailed` callback. Moreover, configuring a single non-max `YUV_420_888`-only session (`640×480`, `1920×1080`, or `1280×720`) triggered `CAMERA_ERROR (3)` on request submission unless the session also contained a still/JPEG stream. So both `onConfigured` and live frame delivery must be checked on hardware.
2. **Multi-stream asynchronous arrival skew (`16B`, 15 frames of `RAW 4096×3072 + YUV 1280×720 + JPEG 3840×2160`):** Because `SENSOR_INFO_TIMESTAMP_SOURCE = REALTIME` shares the `SystemClock.elapsedRealtimeNanos()` clock base, arrival times relative to sensor start-of-frame (`SOF`, `t = 0 ms`) can be measured directly (Figure 16-6a). Median arrival offsets were: `PARTIAL_1 = −59.5 ms` (CamX dispatches early request/3A partial metadata *before* exposure begins), `onCaptureStarted = +27.6 ms`, `YUV 720p = +60.5 ms`, `RAW 12.6 MP = +97.9 ms`, `JPEG 4K = +155.4 ms`, and `TotalCaptureResult = +161.0 ms`. Crucially, `TotalCaptureResult` arrived **before** `JPEG` on Frame 0 (`+188.6 ms` vs. `+192.2 ms`) and **after** `JPEG` on Frames 1–14 — confirming that callback arrival order is non-deterministic and pairing must key on `SENSOR_TIMESTAMP`. Copying the 25.17 MB RAW buffer on the callback thread took **38.7 ms median (49.8 ms P90)**, exceeding the 33.3 ms 30 fps frame period (Figure 16-6b).
3. **Qualcomm `YUV_420_888` layout, zero-copy `HardwareBuffer`, and `maxImages = 3` exhaustion (`16C`):** Across `640×480`, `1920×1080`, and `3840×2160`, Qualcomm CamX returned semi-planar interleaved chroma (`Y pixelStride = 1`, `U/V pixelStride = 2`, `rowStride = W`, chroma plane size `W·H/2 − 1`). Acquiring a zero-copy `Image.getHardwareBuffer()` handle (suitable for direct handoff to Adreno Vulkan/OpenCL or Hexagon QNN SharedBuffer in Chapter 17) took only **0.039 ms at 4K**. By comparison, a bulk `ByteBuffer` copy took **9.57 ms** (`248×` slower), and a stride-packed Java copy took **17.62 ms** (**`457×` slower**, Figure 16-7a). Holding three unclosed images with `maxImages = 3` caused the fourth frame to throw the real `IllegalStateException: maxImages (3) has already been acquired, call #close before acquiring more.`. The app caught it and recovered cleanly by closing all three images in `finally`.
4. **Computational photography `captureBurst()` and Spectra ISP latency (`16D`):**
   - **3-frame HDR exposure bracket (Chapter 8):** A single `session.captureBurst()` requesting `2.5 / 10.0 / 40.0 ms` at `ISO 100` (`−2 / 0 / +2 EV`) returned exactly those exposures (`2.50 / 10.00 / 40.00 ms`) with adapted `SENSOR_FRAME_DURATION` (`33.33 / 33.33 / 40.13 ms`). The three SOF timestamps spanned only **35.93 ms**.
   - **8-frame low-light MFNR RAW burst (Chapter 9):** A single 8-frame `RAW_SENSOR` (`4096×3072`, `15 ms`, `ISO 800`) `captureBurst()` delivered all 8 frames with zero drops, an exact **33.320 ms** (`30.01 fps`) inter-frame cadence, total burst span **233.24 ms**, and median SOF-to-RAW latency **62.58 ms** (Figure 16-7c).
   - **Spectra ISP `NR × Edge` latency (Chapter 3):** Switching `(NR, Edge)` from `OFF` to `FAST` to `HIGH_QUALITY` changed median SOF-to-YUV latency by only `1.5 ms` (`57.9 → 57.7 → 59.5 ms`) and SOF-to-JPEG by `5.6 ms` (`145.0 → 150.6 → 150.6 ms`). Qualcomm's streaming hardware ISP has nearly fixed latency. Across the full benchmark suite, on-chip thermal sensors rose modestly (`camera: 25.2 → 26.7 °C`, `cpu-max-virtual: 25.9 → 27.9 °C`, `nsp-max-virtual: 24.4 → 26.3 °C`).

Table 16-1 summarizes the measured hardware contract.

*Table 16-1: Live Qualcomm `p26` (`Snapdragon VIENNA`, Camera2 `LEVEL_3`, API 36) measured hardware contract summary.*

| Experiment | Metric / Test Case | Measured Result on `p26` | Chapter 16 Contract Verified |
|---|---|---|---|
| **16A** Stream matrix | 10 stream combinations (`1–5` streams) | `9/10` configured (`open 22.5 ms`, `cfg 55.7 ms`, `close 959.3 ms`); `S10` (5 streams) → `onConfigureFailed` | Format support ≠ arbitrary stream combinations (16.2.2) |
| **16B** Async skew | `RAW 12.6 MP + YUV 720p + JPEG 4K` (15 frames) | `PARTIAL_1 −59.5`, `YUV +60.5`, `RAW +97.9`, `JPEG +155.4`, `TotalResult +161.0 ms`; order flips on Frame 0 | Pair by `SENSOR_TIMESTAMP`, never callback order (16.3.3, 16.4.1) |
| **16B** Callback copy | CPU `ByteBuffer` copy before `close()` | `RAW 38.7 ms` (P90 `49.8 ms` > `33.3 ms`), `YUV 5.8 ms`, `JPEG 2.4 ms` | Unbounded callback copying breaks 30 fps stability (16.4.4) |
| **16C** Zero-copy | `3840×2160` `YUV_420_888` (`NV12/NV21` stride) | `HardwareBuffer 0.039 ms` vs. bulk `9.57 ms` vs. stride-packed `17.62 ms` (**`457×`**) | Zero-copy handoff for GPU/NPU imaging pipelines (16.4.2–16.4.3) |
| **16C** Backpressure | `maxImages = 3`, 5 frames submitted | Caught `IllegalStateException` after 3 held images; all 3 closed in `finally` | Explicit `finally { image.close(); }` discipline (16.4.3) |
| **16D** HDR / MFNR | 3-frame HDR bracket & 8-frame RAW `captureBurst()` | HDR: exact `2.5/10/40 ms` (`35.9 ms` span); MFNR: 8/8 RAW @ `33.32 ms` cadence (`233.2 ms` span) | Atomic burst control for Ch 08 HDR & Ch 09 MFNR (16.5.1–16.5.2) |
| **16D** Spectra ISP | `NR × Edge`: `OFF` / `FAST` / `HIGH_QUALITY` | YUV `57.9 / 57.7 / 59.5 ms`; JPEG `145.0 / 150.6 / 150.6 ms` | Fixed-latency hardware ISP vs. software post-processing (16.5.2) |

![Live Qualcomm p26 (Snapdragon VIENNA, Camera2 LEVEL_3) multi-stream timing (RAW 4096×3072 + YUV 1280×720 + JPEG 3840×2160)](../figures-en/ch16/ch16_async_timeline_p26.png)

*Figure 16-6: Live Qualcomm `p26` (`Snapdragon VIENNA`, Camera2 `LEVEL_3`) multi-stream timing (`RAW 4096×3072 + YUV 1280×720 + JPEG 3840×2160`). (a) Arrival times relative to sensor SOF on the shared `REALTIME` clock showing early `PARTIAL_1` metadata, `YUV` ahead of `RAW` and `JPEG`, and `TotalCaptureResult` swapping order with `JPEG` on Frame 0. (b) Callback CPU copy duration showing full-resolution RAW copying (`38.7 ms` median) exceeding the `33.3 ms` 30 fps frame budget.*

![Qualcomm p26 Camera2 hardware contracts](../figures-en/ch16/ch16_qualcomm_pipeline_p26.png)

*Figure 16-7: Qualcomm `p26` Camera2 hardware contracts. (a) `YUV_420_888` zero-copy `HardwareBuffer` acquisition (`0.039 ms` at 4K) versus bulk (`9.57 ms`) and stride-packed (`17.62 ms`, `457×` slower) CPU copies. (b) Ten-case CamX session configuration matrix showing `S1–S9` succeeding and 5-stream `S10` hitting `onConfigureFailed`. (c) Eight-frame 12.6 MP `RAW_SENSOR` MFNR `captureBurst()` locked to `33.32 ms` inter-frame spacing with zero dropped frames.*

**Worked example 16-13: Device example—pairing requested and actual exposure across an atomic HDR burst on Qualcomm `p26`.** On the real Qualcomm `p26` (`Snapdragon VIENNA`, `LEVEL_3`, `REALTIME` clock), `Ch16BenchRunner` submits an atomic 3-frame `captureBurst()` requesting `SENSOR_EXPOSURE_TIME` = `2.5 ms`, `10.0 ms`, and `40.0 ms` at `ISO 100` (`CONTROL_AE_MODE = OFF`). Each frame's `TotalCaptureResult` confirms exact actual exposures of `2.50 ms`, `10.00 ms`, and `40.00 ms` with `SENSOR_FRAME_DURATION` = `33.33 ms`, `33.33 ms`, and `40.13 ms` (matching Chapter 5's 30 fps floor for `t ≤ 33.3 ms` and expanding to `40.13 ms` when `t = 40.0 ms`). Pairing each `Image` to its `TotalCaptureResult` by `SENSOR_TIMESTAMP` (`38594958016590`, `38594983836590`, `38594993948101 ns`) verifies a total burst SOF span of `35.93 ms` and SOF-to-YUV arrival latencies of `79.8`, `57.2`, and `97.9 ms`. Classroom question: why can `sof_to_yuv_ms` be subtracted directly from `SystemClock.elapsedRealtimeNanos()` on `p26`, whereas that subtraction would be invalid on a device reporting `SENSOR_INFO_TIMESTAMP_SOURCE = UNKNOWN`?

## Chapter Summary and Comprehension Check

Camera2 exposes the camera as capabilities, sessions, requests, results, and images. Query capabilities and supported stream combinations instead of assuming them. Each capture produces a result (metadata) and one or more images that may arrive out of order, so pair them by frame number and sensor timestamp; callback time is not exposure time. Read YUV planes using their row and pixel strides, copy what you need and close each Image promptly, and keep processing queues bounded so that buffers are never exhausted. Save both the requested and the actual 3A values, together with the RAW metadata needed to interpret pixels. Finally, handle the lifecycle and failures explicitly (closing order, disconnection, missing results) and log everything needed to reproduce a session.

After completing this chapter, answer the following without looking at the text:

1. Why can the result for an earlier frame arrive after a later image, and how do you pair them correctly?
2. What happens if an application holds more Image objects than maxImages allows, and how does a bounded queue prevent it?
3. Which fields must be saved so that an offline tool can reinterpret a RAW or YUV frame without the phone?

## 16.7 Classroom Exercises and Homework

Activities are interleaved with the 90-minute lecture: predict first, then check small arrays or code. Table 16-2 lists the classroom activities.

*Table 16-2: Chapter 16 classroom activities interleaved with the 90-minute lecture (predict first, then check).*

| Activity | Section | Student activity | Observable artifact |
|---|---|---|---|
| E01 Capability selection | 16.1, 16.2 | Select a baseline and RAW extension from given capabilities | Capability/gap card |
| E02 Request to result | 16.3, 16.5 | Compare requested/returned values and 3A states | Actual-setting record |
| E03 Unordered pairing | 16.3, 16.4 | Associate frames 101/102 and add an event missing its result | Pairing and timeout table |
| E04 Buffers and backlog | 16.4 | Find missing close paths and calculate the 30 fps/45 ms service relation | Lifecycle and backpressure diagram |
| E05 Recovery and evidence | 16.6 | Trace background/configuration failure/reopen and separate captured/replayed fields | State transitions and reproduction log |

H01–H06 are core homework; H07–H08 are research extensions. Graduate students also provide ablations and evidence. Answer keys are provided to instructors separately. Table 16-3 lists the homework problems.

*Table 16-3: Chapter 16 homework problems (H01–H06 core; H07–H08 research extensions).*

| Question/type | Task | Assessment focus |
|---|---|---|
| H01/Concept | Distinguish requests, partial/complete results, images, and callback instants; explain association roles of frame numbers and timestamps. | API objects and timing semantics |
| H02/Calculation | Pair unordered images for frames 101/102, calculate sensor interval and nominal fps, and design timeout markers for images without results. | Pairing, units, and missing fields |
| H03/Calculation | For 30 fps and 45 ms single-thread service, calculate service capacity and arrival-rate deficit. Under an infinite-queue continuous approximation, calculate three-second backlog, then explain finite-queue policies. | Stability, approximation, and backpressure |
| H04/Concept | Explain offline tasks supported by RAW, YUV, and JPEG, and why format presence does not establish all stream combinations. | Domains and capability evidence |
| H05/Diagnosis | For mismatched images, frozen preview, and ineffective exposure requests, give candidate causes, log fields, and distinguishing checks. | Time, release, and actual results |
| H06/Design | Draw a minimal preview–capture–save state diagram and specify capabilities, outputs, queues, association, timeout, closing, and reopening. | Implementable lifecycle |
| H07/Research | With fixed input and frame rate, compare retain-every-frame versus latest-frame policies; record processing, queues, drops, and response distributions while keeping processing unchanged. | Policies and complete timing |
| H08/Research | Review RAW or multistream capabilities, verify metadata/timebases, and design a same-domain offline comparison. Without devices, submit replay and a pending device-measurement protocol. | Actual capabilities and evidence boundaries |

### Assigned offline core and live Qualcomm Camera2 build

Implement [the bounded student replay](../companion/chapter_15/replay.py) (re-exported in [`english/companion/chapter_16/`](../companion/chapter_16/__init__.py)), and inspect the live Android Camera2 harness in [`english/companion/common/android_app/`](../companion/common/android_app/src/com/book/camcapture/Ch16BenchRunner.java). The offline replay bounds pending images/results (`capacity = 2`, `ttl = 5`), verifies exact single release (`close_count == 1`), and checks stride-aware plane bounds. `Ch16BenchRunner.java` implements the equivalent live Android Camera2 contracts on hardware (`maxImages = 3..10`, `try { ... } finally { image.close(); }`, `SENSOR_TIMESTAMP` pairing across `RAW_SENSOR`, `YUV_420_888`, `JPEG`, and `TotalCaptureResult`, and `Image.getHardwareBuffer()` zero-copy handoff).

State sequence: permission/surface ready → opening → configured → capturing → closing → closed. In [`AndroidManifest.xml`](../companion/common/android_app/AndroidManifest.xml) and [`CaptureActivity.java`](../companion/common/android_app/src/com/book/camcapture/CaptureActivity.java), `android:launchMode="singleTop"`, `android:configChanges`, and an `AtomicBoolean` single-flight guard prevent duplicate Activity creation during screen wake from evicting an active Camera2 session with `CAMERA_DISCONNECTED (2)`.

Build and sign the public-API APK locally via `bash english/companion/common/build_apk.sh` (using `javac`, `d8`, `aapt2`, `zipalign`, and `apksigner` against the standard Android SDK with zero vendor SDK dependencies), then run live telemetry capture on an attached Qualcomm Android phone with `PYTHONPATH=english python3 -m companion.chapter_16.capture_ch16 --install-apk --out english/data/captures/ch16_p26`.

Submit Python replay traces, stride-copy and `HardwareBuffer` zero-copy benchmarks, requested/actual burst records, `maxImages = 3` exhaustion/recovery logs, and the CamX multi-stream configuration matrix.

## 16.8 Lab L16: Live Qualcomm Camera2 Telemetry and Bounded Replay

**Companion code:** Companion package in [`english/companion/chapter_16/`](../companion/chapter_16/__init__.py): [`capture_ch16.py`](../companion/chapter_16/capture_ch16.py) (live Android Camera2 telemetry across Experiments `16A–16D`), [`analyze_ch16.py`](../companion/chapter_16/analyze_ch16.py) (CSVs, summary JSON, and Figures 16-6 & 16-7), [`run_lab_l16.py`](../companion/chapter_16/run_lab_l16.py) (offline replay + Qualcomm `p26` verification), backed by [`Ch16BenchRunner.java`](../companion/common/android_app/src/com/book/camcapture/Ch16BenchRunner.java) and [`replay.py`](../companion/chapter_15/replay.py).

**Live capture or archived dataset:** Connect an Android Camera2 `LEVEL_3` phone over `adb` and run:

```sh
bash english/companion/common/build_apk.sh
PYTHONPATH=english python3 -m companion.chapter_16.capture_ch16 --install-apk --out english/data/captures/ch16_p26
PYTHONPATH=english python3 -m companion.chapter_16.run_lab_l16 --data english/data/captures/ch16_p26 --output /tmp/ch16-l16
```

Without a physical phone, download the complete verified Qualcomm `p26` Chapter 16 dataset (`ch16_p26_dataset.tar.gz`, `2.8 MB`, including `ch16_bench.json`, `qualcomm_hw_profile.json`, `capabilities.json`, and reference YUV/JPEG frames) from the textbook Google Drive archive ([`ch16_p26`](https://drive.google.com/drive/folders/1MJvAMTRP0GW2FLhNCkP-CoUdqmlmYprc)) or use the committed lightweight telemetry in `english/data/captures/ch16_p26/` and run `run_lab_l16.py` directly. Table 16-4 summarizes the verified lab baseline and device contract.

*Table 16-4: The verified Lab L16 baseline and Qualcomm `p26` contract.*

| Item | Verified T0 Replay & Live Qualcomm `p26` Specification |
|---|---|
| Source | T0: deterministic bounded replay (`replay.py`); T1: live Qualcomm `p26` (`Snapdragon VIENNA`, API 36, `LEVEL_3`) via public Camera2 |
| Association | Exact `SENSOR_TIMESTAMP` key (`REALTIME` clock shared with `SystemClock.elapsedRealtimeNanos()`); frame numbers and tags separate |
| Stream Matrix | 10 live CamX combinations (`1–5` streams); `S1–S9` configured, `S10` (5 streams) rejected with `onConfigureFailed` |
| Planes & Zero-Copy | `YUV_420_888` semi-planar (`Y stride=1`, `U/V stride=2`); 4K `HardwareBuffer` (`0.039 ms`) vs. stride-packed copy (`17.62 ms`) |
| Resources | `finally { image.close(); }` enforced; real `maxImages = 3` `IllegalStateException` caught and all 3 images released |
| Bursts & ISP | Atomic 3-frame HDR bracket (`2.5/10/40 ms`), 8-frame RAW MFNR (`33.32 ms` cadence), Spectra ISP `NR×Edge` (`OFF/FAST/HQ`) |
| Recovery | `singleTop` + `configChanges` + `AtomicBoolean` single-flight guard against `CAMERA_DISCONNECTED (2)` |

First run `run_lab_l16.py` to confirm all 8 simulated buffers close exactly once (`close_count == 1`) under out-of-order arrival, overflow, timeout, and processing exceptions. Next, inspect `stream-matrix.csv`, `async-timeline.csv`, `yuv-copy-bench.csv`, and `burst-bench.csv` from `p26` (or your own Android phone). Use them to verify three things: (1) why `PARTIAL_1` precedes SOF while `TotalCaptureResult` can arrive before or after `JPEG`; (2) why full-resolution RAW CPU copying (`38.7 ms`) violates a 30 fps frame budget while `HardwareBuffer` zero-copy (`0.039 ms`) preserves headroom for Chapter 17 GPU/NPU inference; and (3) how atomic `captureBurst()` locks exposure brackets and 8-frame RAW bursts without frame drops.

Submit 2–3 report pages, capability & stream-matrix table, state diagram, asynchronous arrival plot, requested/actual burst table, and `maxImages`/recovery evidence. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%.

## 16.9 Project Transfer and Reading

Deliver a "camera frame and lifecycle card" covering capabilities, stream-combination limits, formats/strides, actual burst parameters, `REALTIME` time sources, asynchronous pairing, zero-copy `HardwareBuffer` handoff, and closing/recovery. Chapter 17 feeds `p26`'s real Camera2 frames directly into on-device Qualcomm CPU, Adreno GPU, and Hexagon NPU inference pipelines.

## Key Terms

Table 16-5 lists the key terms and abbreviations introduced in this chapter.

*Table 16-5: Key terms and abbreviations in Chapter 16.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| Camera2 | — | Android's camera API for devices, sessions, requests, and results |
| Capture session | CameraCaptureSession | Configured set of output Surfaces that requests can target |
| CaptureRequest / CaptureResult | — | Settings sent for a capture, and the metadata actually applied |
| Repeating request | — | Request reissued continuously, typically for preview |
| Surface / ImageReader | — | Output target, and the object that delivers Image buffers to the app |
| maxImages | — | Maximum number of Images an ImageReader can hand out at once |
| YUV_420_888 | — | Flexible YUV format; planes must be read with their row and pixel strides |
| Row stride / pixel stride | — | Bytes between rows, and between adjacent samples in a row |
| Frame number | — | Identifier that ties a CaptureResult to its capture |
| Sensor timestamp | SENSOR_TIMESTAMP | Start-of-exposure time on the sensor clock; not the callback time |
| HardwareBuffer | — | Shared graphics buffer that allows zero-copy hand-off between components |
| Hardware level | LEGACY / LIMITED / FULL / LEVEL_3 | Camera2 capability tier reported by the device |

## References and Further Reading

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*.
[2] Android Developers. *Camera2 API Reference (`android.hardware.camera2`, `ImageReader`, `HardwareBuffer`)*. https://developer.android.com/reference/android/hardware/camera2/package-summary
[3] Qualcomm Technologies, Inc. *Snapdragon Camera Architecture (Spectra ISP, CamX, and CHI Overview)*. Public developer documentation.
