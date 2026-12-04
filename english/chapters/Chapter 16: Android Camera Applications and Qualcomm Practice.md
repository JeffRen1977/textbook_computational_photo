# Chapter 16: Android Camera Applications and Qualcomm Practice

A capture request specifying 10 ms exposure and a successfully saved image do not establish that the image actually used 10 ms. Requests, complete results, and images are different objects and may arrive in different orders. The foundation of a camera application is a verifiable frame contract: what the device permits, what was requested, what actually returned, which frame an image belongs to, who owns the buffer, and how failures are recovered. This chapter establishes that data flow before discussing 3A, RAW, and inference integration.

**Learning objectives**

1. Query capabilities, formats, sizes, and combinations; select an executable baseline and record gaps.
2. Associate requests, results, and images by frame number/timestamp, saving actual parameters and layout.
3. Manage preview, capture, processing, saving, closing, and recovery, checking release and backpressure.

The six theory sections take 10/15/20/20/15/10 minutes, totaling 90 minutes. L16 takes about 4 hours as guided work and homework in week 14. T1 requires only YUV plus metadata for the baseline; RAW and manual controls are capability-dependent extensions. T0 replays the same field logic. Android reference source is provided, and the host Java core has been compiled and tested; the API34 APK build/signature is verified; device execution remains unverified.

Prerequisites: CH15 ownership/resources, CH12 clocks and CH02/CH03 signal domains. Allow 60–90 minutes reading and four hours core replay/shared Java lab; platform build adds one hour, and device extension requires separate scheduling. Estimates await student trials. Public API34 is the fixed build contract. Host core and APK compilation/signature verification have actual evidence; installation and live camera behavior remain pending.

## 16.1 Android Camera Layers and Camera2

### 16.1.1 Application interfaces and internal implementation

Camera2 lets applications organize devices, output sessions, requests, and results, making settings and metadata observable for this textbook. Qualcomm examples depend on the actual device and runtime; a public interface does not grant arbitrary access to commercial ISP nodes. CH15's framework/HAL/implementation/hardware relationships become concrete objects here.

**Worked example 16-1: Objects and evidence.** A request specifies 10 ms, the complete result reports 8 ms, and the image timestamp matches that result. Save 8 ms as actual exposure and retain the requested 10 ms for diagnosis. Saving only application parameters can wrongly imply that control took effect. Check automatic modes, capabilities, constraints, and association too.

### 16.1.2 Callback time is not exposure time

Callbacks can occur after capture and be delayed by scheduling, copying, and saving. An application monotonic clock records arrival and processing; sensor time identifies exposure-related information. Subtracting them requires known time sources. Storing both in ns does not guarantee a shared timebase.

**Worked example 16-2: An earlier frame arriving later.** Image A has sensor time 1,000,000,000 ns and B has 1,033,333,333 ns, but B's callback arrives first. Callback order cannot redefine capture order. Queues may reorder or discard frames; logs must retain capture and arrival fields instead of one generic “timestamp.”

**Reasoning and transfer.** Sort capture order by sensor timestamps 1,000,000,000 then 1,033,333,333 ns; retain B-first callback order as a separate field. Transfer: declare SENSOR_INFO_TIMESTAMP_SOURCE UNKNOWN and explain why arrival-minus-sensor cannot be called measured latency.

### 16.1.3 Baseline and extensions

The baseline uses one rear camera, preview and YUV saving, automatic controls, and complete results. Lifecycle and association objectives remain achievable without RAW, manual, or multicamera capabilities. RAW algorithms need the corresponding domain and metadata; renaming YUV as RAW is not an alternative.

The new reference project is separate from the existing CamLab capture tool: CamLab serves specific capture plans, while the new project teaches minimal YUV operation. Source availability alone does not establish that either tool runs on the target phone. T2 system extensions additionally require a matching BSP and permissions; the baseline does not depend on private vendor tags.

### 16.1.4 The data contract precedes algorithms

Every saved frame associates at least the camera/session, request tag, complete-result frame number, sensor/image times, actual settings, files, format, dimensions, and layout. Retain missing-image or missing-result states. Deleting failures and showing only successful images changes success rates and the time sequence.

![Figure 16-1: Requests, results, and images](../figures-en/ch16/objects.svg)

*Figure 16-1: Requests, results, and images.*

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

**Reasoning and transfer.** Opening captures a generation token. After onPause advances generation, a callback with the old token must close its own device and return. Transfer: reopen and reuse the same numerical timestamp; the new session key must not match an old image/result.

![Figure 16-2: Lifecycle and recovery](../figures-en/ch16/lifecycle.svg)

*Figure 16-2: Lifecycle and recovery.*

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

**Reasoning and transfer.** Key images by verified sensor/image timestamp and session; frame 102 matches 1,033,333,333 even if its callback precedes 101. Interval 33,333,333 ns corresponds nominally to 30 fps. Transfer: inject an unmatched image and expire by application arrival clock, not subtraction across unknown clocks.

![Figure 16-3: Unordered pairing and missing items](../figures-en/ch16/pairing.svg)

*Figure 16-3: Unordered pairing and missing items.*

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

**Worked example 16-12: Domains are not equivalent.** A Y-plane value of 128 is a luma code under a specified encoding/range, not directly linear response 0.5 to which CH02's noise variance can be applied. Even normalization to 0–1 requires a documented conversion. RAW experiments use explicit RAW contracts, with T0 references when capabilities are unavailable.

### 16.5.3 Offline processing and output

Trustworthy offline processing begins with complete layout and actual results. The replay simply normalizes copied Y values for PNG viewing, without inferring linear color or JPEG quality. The reference app saves three tightly packed plane copies and original stride metadata without converting directly to RGB. cropRect is separate; the full array is not necessarily valid scene content.

Inference integration requires a fixed YUV-to-model conversion and target size. Verify fixed saved frames before live queues, avoiding simultaneous capture/model/display changes that obscure diagnosis. CH17 reuses frames and input hashes, separating numerical results from device timing.

### 16.5.4 Consistency of requests, results, and files

Each saved image's metadata includes request tag, actual frame number, sensor/image timestamps, actual fields, plane dimensions/strides, crop, and files. Save success means the file actually finished writing, not merely that pairing succeeded. Rejected writes and disk failures after pairing still require error records.

Session ledger keys have capacity, timeout, and duplicate history. The Java core bounds duplicate history to 128 entries. Timeouts use application-monotonic arrival time, without subtracting uncertain sensor time across timebases. Saving and recovery must not leak unmatched records from a previous session.

## 16.6 Lifecycle, Failure Recovery, and Experimental Logs

### 16.6.1 Stopping and closing order

When entering the background or closing a task, stop requests, close session/device, clean up ImageReader, Surfaces, and queues, then terminate threads. Capture old resources locally so asynchronous closing cannot close a new session. Generation checks and epochs prevent stale callbacks pairing with new records.

The reference implements basic background/foreground recovery, without claiming verification of every hardware-disconnection path. Configuration failure reports an error; close, reopen, and adjust a verified combination. Device tests should repeat preview–save–background–foreground, recording threads, buffers, and failures.

### 16.6.2 Reviewing injected failures

T0 includes unordered events, duplicates, images without results, results without images, configuration failure, callbacks after closing, and reopening. Retain all failures. Release counts simulate lifecycle rather than real HAL buffers. Host Java checks cover the shared association and stride core; the API34 platform compilation passed; Android device tests remain pending.

![Figure 16-4: Plane copying and work queues](../figures-en/ch16/buffers.svg)

*Figure 16-4: Plane copying and work queues.*

### 16.6.3 Reproducible logs

Logs distinguish event, epoch, request tag, frame number, sensor time, arrival clock, actual settings, image layout, pairing, saving, and error. State units and sources for different timebases, and do not fill missing fields with zeros. Real-time drops require reasons and totals; failed frames stay in denominators.

Fixed input events and program versions make replay deterministic. Compare actual capture statistics only under matching task/device conditions. PC replay speed is not phone end-to-end latency; device support fields come only from real queries and execution records.

### 16.6.4 Moving into application projects

P03 first completes a stable capture–result–file chain, then adds fixed processing or a model. Data flow and numerical checks precede acceleration, and system boundaries precede private extensions. P01/P02 must confirm domains and metadata before using real data; JPEG cannot impersonate linear RAW.

![Figure 16-5: Logs and evidence](../figures-en/ch16/logging.svg)

*Figure 16-5: Logs and evidence.*

**Worked example 16-13: Device example—pairing requested and actual exposure on R1.** R1 is a publicly sold Snapdragon 8 Gen 3 phone. Its application submits a Camera2 CaptureRequest for 10,000,000 ns exposure. [Public documentation] API semantics specify actual exposure from CaptureResult's `SENSOR_EXPOSURE_TIME` in ns, actual sensitivity from `SENSOR_SENSITIVITY`, and association with requests by frame number. Suppose frame 102 returns 8,000,000 ns and sensitivity 200 [Teaching example values], following this chapter's replay. If that frame's `SENSOR_FRAME_DURATION` is 33,333,333 ns, nominal frame rate is approximately 1000/33.333≈30 fps. If the next unchanged request returns 10,000,000 ns, the exposure change alone does not identify its cause. Check AE mode, request association, control latency, and device constraints; requested values cannot substitute for actual results. Measurement boundaries: these combine public semantics with teaching values; real R1 measurements require T1 capture using L16 and CH17. Classroom question: what key associates an Image and CaptureResult for the same frame?

## 16.7 Classroom Exercises and Homework

Activities are interleaved with the 90-minute lecture: predict first, then check small arrays or code.

| Activity | Section | Student activity | Observable artifact |
|---|---|---|---|
| E01 Capability selection | 16.1, 16.2 | Select a baseline and RAW extension from given capabilities | Capability/gap card |
| E02 Request to result | 16.3, 16.5 | Compare requested/returned values and 3A states | Actual-setting record |
| E03 Unordered pairing | 16.3, 16.4 | Associate frames 101/102 and add an event missing its result | Pairing and timeout table |
| E04 Buffers and backlog | 16.4 | Find missing close paths and calculate the 30 fps/45 ms service relation | Lifecycle and backpressure diagram |
| E05 Recovery and evidence | 16.6 | Trace background/configuration failure/reopen and separate captured/replayed fields | State transitions and reproduction log |

H01–H06 are core homework; H07–H08 are research extensions. Graduate students also provide ablations and evidence. Teacher answers remain separate from student text.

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

### Assigned offline core and actual platform build

Implement [the bounded student replay](../companion/chapter_15/replay.py), and use [the minimal Camera2 project](../tools/camera2-l16/README.md) to trace equivalent Java/session logic. L16 replay uses(epoch, timestamp), capacity 4, TTL 100 ms; Java uses a session-owned ledger, capacity 4, TTL 2000 ms. T16's simpler Python companion uses timestamp only and requires external session isolation. Each contract must be named explicitly.

The actual app creates ImageReader maxImages 3, copies each plane using buffer.position, rowStride, pixelStride and limit, and closes Image in finally. It holds copied arrays for result pairing; writer has one worker and two queued tasks. Association bound 4, acquisition bound 3 and writer queue 2 count different objects. Image data is not converted to RGB or RAW. Complete results pair only single YUV capture requests; repeating preview results do not imply save records.

State sequence: permission/surface ready → opening → configured → capturing → closing → closed. Open/configure callbacks carry generation; stale onOpened/onConfigured close their old resource. Background cleanup captures old resource references before globals change. Offline epoch tests validate data logic; live disconnection, UI responsiveness, reader release and queued-write behavior still need device evidence.

Run python book/tools/verify_camera2.py --output /tmp/l16-platform --aosp-root /path/to/local/aosp. The verified route reads public prebuilts/sdk/34/public/android.jar and local host aapt2, zipalign, d8.jar, apksigner.jar, then compiles Java, dex/packages, debug-signs and verifies signatures. The local run used /local/mnt/workspace/LAW.VENDOR.16.0; the SDK wrapper with ANDROID_SDK_ROOT is supported but was not separately executed. API34 is fixed, not asserted latest. The APK/build log hashes are preserved; no installation or capture follows from build success.

Submit Python/Java traces, plane-copy fixtures including nonzero origin/truncated limit, requested/actual record, stale-session reset, bounded timeout/write failure and actual build log. Device extension separately records installation, capability query, configured streams, timestamp sources, three-plane files, preview/save and background recovery. ADB availability alone is not connected-device evidence.

## 16.8 Lab L16: Minimal Camera2 and Replay

**Companion code:** Companion module in [`english/companion/`](../companion/README.md) for Chapter 16: [`replay.py`](../companion/chapter_15/replay.py) (T16 out-of-order `CaptureResult`/Image timestamp association and buffer release), paired with the live Android Camera2 companion app in `english/companion/common/android_app/`. Run: `PYTHONPATH=english python3 -m companion.chapter_15.replay --output /tmp/ch16-replay`.

Approximately 4 hours: 30/55/60/55/40 minutes for capabilities, sessions, pairing, processing resources, and recovery. The [minimal T1 project](../tools/camera2-l16/README.md) provides preview/YUV/complete results/plane saving/lifecycle. The shared core and actual API34 APK have compiled here; device installation/capture await testing. T0's complete logic runs as follows:

```sh
python book/tools/labs/l16_camera_replay.py --output /tmp/ch16-l16-v1
javac -d /tmp/l16-host book/tools/camera2-l16/src/book/camera/FrameLedger.java book/tools/camera2-l16/src/book/camera/PlaneCopy.java book/tools/camera2-l16/src/book/camera/LedgerCheck.java
java -ea -cp /tmp/l16-host book.camera.LedgerCheck
```

*Table 16-1: The frozen baseline contract.*

| Item | T0/reference specification |
|---|---|
| Source | Explicitly synthetic replay; T1 device/system/capability queries filled separately |
| Association | Same epoch and timing semantics; exact timestamp key; separate frame numbers/request tags |
| Ledger | Replay capacity 4, timeout 100 ms; Android capacity 4, timeout 2000 ms; sources explicit |
| Planes | Copy using original row/pixel strides; Java supports buffer.position origin and limit checks |
| Resources | Prompt simulated Image release; Android finally close, copies only afterward; bounded write queue 2 |
| Controls | Replay requested 10 ms/actual 8 ms; Android baseline AUTO, no claim of effective manual control |
| Recovery | Epoch/generation isolation, stale-callback rejection, closing cleanup |

Pair unordered 101/102 first, then explain missing-image/result timeouts and inject failure/reopening. The same numerical timestamp forms a new epoch-2 record and cannot pair with epoch 1. Replay produces three paired frames, five errors, and five simulated Image releases, retaining reasons. Compare unlimited backlog and capacity-2 drop-new queues with identical 45 ms service and 30 fps input.

Outputs are inputs, config, ledger, metrics, queues, and Y-view PNGs. Metrics describe data-contract results, not image ground truth or device quality; Y values use direct eight-bit viewing only. The real app saves binary planes and complete-result JSON under application external files. Copy them to a PC and verify against metadata.

Submit 2–3 report pages, source/build instructions, capabilities/gaps, state diagram, frame/result manifest, requested/actual settings, and closing/recovery/queue evidence. Grading: problem 15%, method 25%, reproduction 20%, evaluation 25%, limitations 15%. Passing T0 does not populate real phone capabilities. T1 additionally requires installation, execution, and lifecycle-test records.

## 16.9 Project Transfer and Reading

Deliver a “camera frame and lifecycle card” covering capabilities, formats, domains, actual parameters, time sources, association, queues, closing, and recovery. P03 reuses it for inference; P01/P02 reuse qualified captured inputs. Official APIs, source scope, tested core, and untested Android boundaries are in the [source card](../editorial/ch16-source-card.md).
