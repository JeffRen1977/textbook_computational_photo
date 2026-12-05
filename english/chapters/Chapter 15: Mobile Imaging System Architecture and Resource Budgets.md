# Chapter 15: Mobile Imaging System Architecture and Resource Budgets

Changing a single-frame algorithm to eight-frame fusion increases the capture span, buffering, alignment, and output processing all at once. Model inference may be fast, yet the application can still stutter because images are waiting for an available buffer, format conversion, or display. A resource budget lists these steps as quantifiable items. This chapter first diagrams system responsibilities, then uses bytes and discrete events to distinguish serial execution, pipelines, queues, and shared resources. Vendor names (for example, Qualcomm CamX/CHI and Hexagon on the `p26` reference phone) are used only to describe public-facing roles; specific device capabilities must be supported by version information and measurements.

**Learning objectives**

1. Distinguish applications, frameworks, HAL/CamX/CHI, and compute resources; diagram image and control flows.
2. Calculate formats, stride, live buffers, and copy traffic; distinguish latency, throughput, and queues.
3. Establish quality/responsiveness/memory constraints, and separately record models, official facts, and measurements.

Theory: 15/10/25/20/10/10 minutes, for 90 minutes total; L15 takes about 2 hours and can be completed at T0. This material is scheduled for week 13; T2 requires a matching BSP, source code, device, and permissions, without presupposing any particular chip. All stage durations are teaching inputs, not real-device measurements.

Prerequisites: Chapter 2 formats, Chapter 7 resource measurement, Chapter 12 timing and Chapter 14 model contracts. Allow 60–90 minutes reading and two hours core event/buffer lab plus one hour ownership replay. Core work is bounded lifecycle/resource logic; CamX/CHI system modification and power calibration need external platform evidence.

**Chapter resources**

- **Companion code:** [`english/companion/chapter_15/`](../companion/chapter_15/) ([view on GitHub](https://github.com/JeffRen1977/textbook_computational_photo/tree/main/english/companion/chapter_15)) — core modules [`replay.py`](../companion/chapter_15/replay.py).
- **Captured data:** none required — Lab L15 replays a frozen system model on the host computer. Real-device data for the related Chapters 16–17 is in the [textbook data archive](https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx).

## 15.1 Camera System Layers and Data/Control

### 15.1.1 Responsibilities of the Application and Framework

The application creates preview, capture, and save tasks; the framework manages camera devices, sessions, requests, and output interfaces. The vendor implementation realizes these tasks as an internal pipeline. The application can query public capabilities and observe results, but this does not give it control over every internal ISP node. Chapter 16 puts this distinction into practice using request and actual-result logs.

**Worked example 15-1: Different information for the same request.** The application requests a 10 ms exposure, the result reports 8 ms, and the saved image corresponds to that result. The budget uses the actual frame duration and actual image dimensions; inferring exposure or throughput from the requested 10 ms would confuse intent with implementation. The difference can be interpreted only after checking the query scope and automatic controls, and pairing the result with the image.

### 15.1.2 The Position of HAL, CamX, and CHI

HAL is the interface-layer concept between the framework and the camera implementation [1]; CamX/CHI are part of related Qualcomm implementation and extension paths. Official CHI materials describe the relationship between HAL3-to-CHI calls and use cases/topologies; this does not mean that any ordinary phone application can modify all nodes. What can be done depends respectively on public documentation, matching source code, and the actual device.

Application experiments use public Camera2; system extensions require resources such as a device and BSP. Even without source code, data volume, queuing, and event experiments can still be completed. Do not diagram unknown internal steps as a confirmed commercial topology. The teaching diagram shows relationships among roles; actual nodes, buffers, and timing require separate evidence. Figure 15-1 shows the system layers and how data and control flow between them.

![Camera system layers](../figures-en/ch15/layers.svg)

*Figure 15-1: Camera system layers. Requests and buffers flow down from the Camera2 application through the framework/HAL and the vendor pipeline (CamX/CHI) to the hardware blocks (solid arrows), while results and metadata flow back up (dashed arrows).*

### 15.1.3 Images, Metadata, and Ownership

Label image-flow arrows with format, domain, dimensions, valid region, stride, and buffer lifetime; label request/feedback arrows with settings and status. Images and results arrive asynchronously, so arrow order should not be treated as callback order. Buffer ownership and synchronization determine when a buffer can be read, reused, or released.

**Worked example 15-2: Control flow does not transfer an entire frame.** An exposure request contains only a few parameters, while one RAW12 frame may be 18 MB. The two are passed through different objects; drawing one line for each in a diagram does not mean they carry the same traffic. The budget must distinguish metadata, pixel payload, and runtime management objects; 3A feedback may affect a subsequent frame rather than the current one.

### 15.1.4 Evidence Boundaries of System Diagrams

A diagram can show a conceptual path through the sensor, ISP, buffers, algorithms, and display, while also retaining the possibility of bypasses or fallback paths. Not every task passes through the CPU, GPU, and NPU in sequence; whether a particular format passes through a given processing step must be queried or observed. Labeling arrows with vendor names is no substitute for execution logs.

The current workspace contains no measurements from the target device for this chapter, so L15 does not fill in a model name, internal nodes, or power consumption. P03 will later associate camera events with backend logs; P02 first uses a resource model to select the number of frames. Completing a small, verifiable budget is more valuable for teaching than assuming a complete private pipeline exists.

## 15.2 Roles of Spectra ISP, CPU, GPU, and Hexagon

### 15.2.1 ISP and General-Purpose Processing

The ISP has a role in relevant image processing, the CPU handles control and general-purpose computation, and the GPU is suited to certain kinds of parallel work. The allocation of specific processing tasks depends on the chip, software, format, and task. This chapter does not list unverified peak core counts or performance per pixel. Keep the four columns of role, interface, support conditions, and actual execution separate.

**Worked example 15-3: Model payload does not determine where it runs.** A file is named “HTP model, ” but after initialization fails, the application uses the CPU. The model source can still be recorded; the performance entry must report actual CPU execution. SDK documentation about supported backends describes candidate capabilities and does not prove that the current device has executed the operators.

### 15.2.2 Data Movement and Available Accelerators

The official Qualcomm AI Engine Direct documentation [2] describes interfaces to AI acceleration resources such as the CPU, Adreno GPU, and Hexagon NPU. Layouts for reads and writes, conversion, synchronization, and backend support still need to be checked against the matching environment. Looking only at operator execution time can miss time spent in copying, format conversion, and queuing in the complete application.

If the camera outputs YUV and the model requires RGB, define and verify the conversion. A model that requires sensor RAW needs a supported RAW capture path; converting processed YUV to another array format does not recover RAW measurements. Conversion may run on the CPU or another resource; the allocation changes sharing relationships and traffic. This chapter budgets candidate resources only. Chapter 17 verifies the actual backend and values for the same input, rather than treating a tool name as a general guarantee of acceleration.

### 15.2.3 Resource Sharing and Conditions for Parallelism

Two stages can overlap if they use different resources, or resources that permit concurrent execution, and if buffers are available and synchronization is correct. If both use the same serial CPU, the simple “maximum stage time” formula is no longer sufficient. Shared bandwidth, temperature, locks, and the runtime can also invalidate the assumption of independent resources.

L15 explicitly names the resources: independent A/B/C, and a plan in which stages 1 and 3 share a CPU. The simulation uses a FIFO for each resource, non-preemptive execution, and scheduling as soon as a resource is free; it records the actual simulated start/end times. Resource names are teaching labels and do not map to the performance of any specific real hardware.

### 15.2.4 How to Verify Resource Allocation

At minimum, the version card records the device, system, SDK, model, requested backend, and actual backend; the performance card also marks the point at which synchronous work completes. If a tool reports only submission time, that must not be treated as the end of execution. If device logs are missing, write “unknown”; application-level behavior can be observed without speculating about every internal hardware step.

T1 first completes the public application and matching runtime; T2 then observes system nodes and topology with explicitly identified resources. The GStreamer structure in IMSDK applies to the environments it supports; it is not the default entry point on ordinary Android phones. Comparisons across environments must state each environment’s APIs and boundaries; commands and measurement criteria must not be mixed.

## 15.3 Buffers, Formats, Bandwidth, and Data Copies

### 15.3.1 Start with the Payload

The tightly packed row payload is calculated from the pixel count and bit depth; the actual allocation is based on the row stride (Equation (15-1)):

$$
B_{\rm row}=\left\lceil\frac{Wb}{8}\right\rceil,\qquad B_{\rm frame}=S H,\quad S\geq B_{\rm row}.\tag{15-1}
$$

W/H are the pixel width and height, b is the total number of bits per pixel, S is the row stride in bytes, and B is in bytes. For multi-plane formats, sum the planes individually; do not apply the single-plane formula and then ignore the UV stride. Keep bytes, decimal MB, and MiB separate; one MiB is 2²⁰ bytes.

**Worked example 15-4: RAW12 and a 16-bit container.** At 4000×3000, tightly packed 12-bit storage is 18,000,000 bytes=17.1661 MiB; a 16-bit container is 24,000,000 bytes=22.8882 MiB. The same effective sensor bit depth does not mean the same allocated space, and the container’s high bits cannot be directly interpreted as new signal precision.

**Reasoning and transfer.** RAW12 stores 12 bits/pixel: 12,000,000 × 12/8 = 18,000,000 bytes. A 16-bit container stores 24,000,000 bytes regardless of effective signal precision. Transfer: use the actual 4096×3072 uint16 RAW-v1 frame and avoid claiming packed RAW12 storage.

### 15.3.2 Row Alignment and Multiple Planes

The row stride may exceed the valid row payload, and cropping does not necessarily reallocate memory. The number of rows, pixel stride, and sampling layout of the UV plane also affect addressing. A format name alone is insufficient to determine the number of contiguous bytes that can be copied per row; Chapter 16 reads the metadata for each plane.

**Worked example 15-5: Stride increases storage.** A RAW12 row has 6000 valid bytes; the teaching example specifies a stride of 6144. For 3000 rows, this is 18,432,000 bytes, 432,000 bytes more than the tightly packed representation. This is only a task-card value and does not infer the stride of a real phone. A row of 3 pixels × 12 bits requires rounding up to 5 bytes; 4.5 bytes cannot be treated as the allocated amount.

**Reasoning and transfer.** Stride overhead is (6144 − 6000) × 3000 = 432,000 bytes. For a multi-plane buffer, sum each plane with its row count/stride; the readable last byte can be less than stride×height. Transfer: compute last offset of a 3×2 byte plane with row stride 8 / pixel stride 2: offset 12, requiring 13 readable bytes. Figure 15-2 illustrates packed layouts, containers, and row stride.

![Three ways to store the same 4000 × 3000 12-bit frame: tightly packed RAW12 (18.00 MB), a 16-bit container that pads every pixel by 4 bits (24.00 MB), and…](../figures-en/ch15/layout.svg)

*Figure 15-2: Three ways to store the same 4000 × 3000 12-bit frame: tightly packed RAW12 (18.00 MB), a 16-bit container that pads every pixel by 4 bits (24.00 MB), and RAW12 with a padded row stride of 6144 bytes (18.432 MB).*

### 15.3.3 Simultaneously Live Objects and Peak Memory

The peak is the sum of objects live at the same moment, not the sum of every allocation made over the entire program history. Input queues, workspaces, outputs, model features, and display objects may overlap; reclamation and synchronization change the peak. Reusing a buffer also requires confirming that its users have finished; it must not be released early merely to reduce the apparent memory usage.

**Worked example 15-6: Eight frames and RGB.** Eight tightly packed RAW12 frames occupy 144,000,000 bytes=137.3291 MiB; eight 16-bit RAW frames occupy 192,000,000 bytes=183.1055 MiB. One 4000×3000 RGB float32 frame also occupies 144,000,000 bytes. If eight RAW frames and one RGB frame are live at the same time, the payload alone is at least 288 MB, plus temporary storage; reporting only the RAW buffer is insufficient.

**Reasoning and transfer.** Peak depends on simultaneous ownership. Eight RAW12 payloads plus RGB float32 require 144 MB + 144 MB = 288 MB before temporaries. Transfer: draw acquisition→owned→copied/processed→released and place each object on that lifetime timeline.

### 15.3.4 Copies and Traffic

A single copy reads the input and writes the output; the model’s ledger typically records the read and write separately. There may also be cache, compression, bus, and repeated-access effects, so theoretical payload traffic is not the same as measured DRAM bandwidth. Processing has two kinds of cost: operation count and memory traffic. Looking only at the number of model parameters can easily miss the data movement.

**Worked example 15-7: Copying at 30 fps.** Copying 18 MB of RAW12 per frame at 30 fps reads 540 MB/s and writes 540 MB/s, for total effective payload traffic of 1.08 GB/s. This excludes ISP accesses, encoding, cache, and contention, and cannot be used to infer device energy consumption. If one copy is removed, preserve evidence that the input and output are equivalent and that the lifetimes are valid.

**Reasoning and transfer.** A copy reads 18 MB and writes 18 MB. At 30 fps, each direction is 540 MB/s; total 1.08 GB/s. Transfer: replace a copy with shared ownership and prove completion/release before buffer reuse.

## 15.4 Serial Processing and Pipelines, Throughput, and Latency

### 15.4.1 How Long Does One Frame Take to Complete?

For a serial single-frame path, add the durations of the stages; for an ideal independent pipeline, the cycle time is set by the bottleneck (Equation (15-2)):

$$
T_{\rm path}=\sum_i T_i,\qquad C_{\rm ideal}=\max_i T_i,\qquad R_{\rm ideal}=1000/C_{\rm ideal}.\tag{15-2}
$$

T and C are in ms, and R is in fps. The second and third terms require steady-state conditions: independent resources, available buffers, and no additional overhead. C must not be treated as the per-frame response time. If capture, waiting, and display are not included in T, list them separately rather than using “end-to-end” to obscure omissions.

**Worked example 15-8: Three stages.** A 10/20/15 ms path takes 45 ms; the ideal bottleneck cycle is 20 ms, for a capacity limit of 50 fps; the first frame still takes 45 ms. With a 30 fps input, the output rate is only 30 fps because there are no more inputs; the capacity of 50 fps must not be reported as the measured completion rate.

**Reasoning and transfer.** First-frame completion is 10+20+15=45 ms. With independent resources and sufficient buffers, later capacity is 1000/20=50 fps, while 30 fps inputs produce 30 fps. Transfer: make stages 1 and 3 share a CPU and compute 25 ms per-frame demand before inspecting FIFO events.

### 15.4.2 Arrival Rate and Queues

When arrivals are faster than sustained service, waiting or dropped frames result. An infinite buffer does not solve instability; it merely turns the problem into continuously increasing latency. A finite buffer requires an explicit policy: drop the newest frame, drop the oldest, or apply backpressure. The appropriate policy depends on the task: saving every captured image and maintaining a low-latency preview may have different requirements.

**Worked example 15-9: 30 and 60 fps.** The arrival intervals are 33.33 and 16.67 ms, respectively. An ideal 20 ms bottleneck can continuously accept 30 fps; 60 fps exceeds capacity by 10 fps, so it cannot continue indefinitely with both no drops and bounded waiting. The number of drops in this 60-frame finite-queue run also depends on startup and draining, so the steady-state difference cannot directly give the exact result for a short sequence.

### 15.4.3 Simultaneous Events and Capacity Definition

In L15, capacity is the total number of frames received but not yet completed, including those being processed and those queued; when full, the newest input is dropped. Each resource uses a FIFO and non-preemptive execution, and a completion event is processed before an arrival at the same time. These rules determine boundary outcomes. Record each frame’s arrival, completion/drop, and each stage’s ready, start, and end times.

**Worked example 15-10: Same-time priority.** A single stage takes 1 ms, a frame arrives every 1 ms, and capacity is 1. If the old frame completes at time 1 before the new frame arrives, no frame is dropped; if the system first determines that the new frame has arrived while the queue is full, it may incorrectly drop a frame. Event priority is a testable contract, not an irrelevant implementation detail. The simulation tests this boundary explicitly.

**Reasoning and transfer.** At time 1 ms, process completion first, release capacity, then admit the next arrival. Reverse priority drops a frame despite a sustainable service rate. Transfer: add TTL expiration at the same instant as a result arrival and explicitly choose which event wins. Figure 15-3 compares serial processing with ideal pipelining.

![Serial versus pipelined execution of three stages (10, 20, and 15 ms)](../figures-en/ch15/timing.svg)

*Figure 15-3: Serial versus pipelined execution of three stages (10, 20, and 15 ms). Serial processing needs 45 ms per frame (22.2 fps); an ideal pipeline still has 45 ms first-frame latency but finishes a frame every 20 ms, the duration of the slowest stage (50 fps).*

### 15.4.4 Shared Resources Require Event Scheduling

Stages 1 and 3 share the CPU and cannot run simultaneously; even if each stage has a fixed duration, other frames may also compete for the resource. FIFO scheduling on a shared resource may cause a frame to wait between stages, so its response cannot be inferred from its operators alone. The serial whole-frame baseline treats 45 ms as a single service task, which is a different approach from scheduling multiple stages on a shared CPU.

**Worked example 15-11: Upper bound from shared-resource demand.** Stages 1 and 3 share a CPU and take 10 and 15 ms, respectively. Each frame requires 25 ms of CPU time, and B requires 20 ms. From resource demand alone, the throughput upper bound is no more than 40 fps. Actual FIFO scheduling, startup, and drain may reduce this, or make the completion-interval metric differ for a short sequence. Inspect the events rather than continuing to cite 50 fps.

**Reasoning and transfer.** Shared CPU demand 10+15=25 ms/frame bounds steady capacity at 40 fps. Short-sequence completion intervals can differ because startup/drain are excluded. Transfer: retain full arrivals/completions and compare response percentiles instead of treating one observed rate as a device guarantee.

## 15.5 CamX/CHI Concepts and Resource Requirements

### 15.5.1 Nodes, Graphs, and Use Cases

Nodes carry out processing, graphs express connections and dependencies, and a use case selects the corresponding capture task. The official CHI architecture documentation [3] describes the relationship between its topology and session/stream configuration. The teaching materials use an abstract graph to illustrate boundaries; actual internal implementation is supported by the selected documentation and source-code version, and one must not claim that all devices have the same structure based on the diagram.

Buffers in the graph likewise need a domain, stride, and owner; connecting nodes does not imply zero-copy memory. Different formats or transfers across resources require synchronization and conversion. Merely reading the graph does not prove that the runtime path was selected; logs should record the actual use case or other corresponding runtime evidence.

### 15.5.2 T0, T1, and T2

T0 uses a PC for budget calculations and event simulation; T1 uses the public Camera2 API and a compatible inference runtime for capture/execution; T2 extends the system when the BSP, source code, device, and permissions are all available. T0 is not a lower-grade result; it is an explicit conceptual and logical validation. A hardware model does not directly earn extra credit.

**Worked example 15-12: Gaps in a resource card.** With a phone and SDK but no matching CHI source code or build environment, one can query capabilities and attempt inference with a compatible runtime, but cannot label a custom CHI node as “verified.” A system-extension card should at minimum list the device, BSP, source code, build command, node/graph, and runtime logs; leave any missing items marked as pending.

### 15.5.3 IMSDK and Different Software Environments

The official IMSDK materials [4] use GStreamer plugins to organize camera, inference, and multimedia processing, and apply to its supported platforms and versions. This is a different entry point from Android Camera2; do not treat Linux example commands as steps for an ordinary Android application. Record the environment, format, and timing boundaries separately.

This chapter does not install an SDK or perform system deployment; the main text only describes the approach and its prerequisites, while L15 generates resources and events. Specific historical Spectra materials may serve as examples of applicable targets, but should not be generalized into current peak-performance claims for the entire series. Platform supplements should maintain document versions and verification dates.

### 15.5.4 Scope of Observation and Modification

An application can observe requests, results, and overall behavior; the system layer can observe nodes and buffers when resources permit. Modifications should be compared using the same task, fixed inputs, and a recovery path; missing logs must not be filled in with teaching timelines and presented as measurements. If the hardware is unconfirmed, do not give a simulated CPU a vendor component name to make it seem real.

P03 first completes the application task and then extends it; P04 selects only one system hypothesis. Changing one factor—copying, queues, or shared resources—is easier to attribute than changing the graph, format, and model at the same time; failures and rollback must also be saved.

## 15.6 Image Quality, Memory, Power, and Measurable Budgets

### 15.6.1 Constrain Before Selecting

More frames may improve noise in static regions, but also increase motion misalignment, buffering, and capture wait time. P02 must select an approach under fixed budgets for quality in static/moving regions, buffering, and response. Comparing only average quality while ignoring motion ghosting or resources does not establish usability.

Freeze thresholds during development and use an independent test to check each constraint. An approach that exceeds the resource budget but delivers good quality may serve as an upper bound, but must not be labeled the best deployable option; unsupported assumptions about the scene are part of the result. The budget should list assumptions and excluded items, not hide them in a footnote.

### 15.6.2 Measurement Boundaries and Distributions

Define queueing, processing, and end-to-end time using explicit events; distinguish first startup, steady state, and sustained load. Record device thermal state, input size, number of repetitions, and the synchronization completion point. Reporting only the best run does not represent the response distribution or prove that the system can keep up with capture over time.

L15 uses simulated milliseconds only; do not report PC runtime as camera performance. Define the completion rate using the interval between the first and last completions; short sequences are affected by startup. Overall sequence throughput may alternatively be calculated from the start through the drain period; do not conflate the two metrics. Per-frame records and events are more reproducible than a single “fps” figure.

### 15.6.3 Memory and Power Evidence

Payload, theoretical peak simultaneous live memory, process RSS, peak device allocation, and GPU/NPU buffers are different metrics. Specify the tool and scope; do not use the number of Python objects to stand in for float32 arrays. For power, specify the measurement boundary, tool, baseline, duration, and repetitions; otherwise mark it as pending measurement.

Theoretical GB/s also cannot be converted directly from advertised bandwidth into power consumption or battery life. Voltage, frequency, cache, thermal management, and other tasks affect device results, and this chapter includes no such measurements. Retaining these gaps will help plan real logging in the next chapter, rather than diminishing the value of the resource model.

### 15.6.4 From Simulation to an Actual Pipeline

The model can predict which resource will become a bottleneck; measurements are used to calibrate stages, scheduling, and sharing relationships. First compare the model with the event differences, then adjust one assumption at a time. Do not change all stages simultaneously to match the results and then claim the prediction succeeded; fitted data and independent calibration tests must also be kept separate.

**Worked example 15-13: Device example—query budget on R1.** On reference device R1 (a publicly available retail phone with Snapdragon 8 Gen 3), Camera2 capability queries are performed per device [Public documentation]: after the session issues a capture request, retrieve the actual values by pairing with CaptureResult. `SENSOR_EXPOSURE_TIME` returns the actual exposure in nanoseconds, and `SENSOR_FRAME_DURATION` returns the actual frame duration. Suppose that for an R1 RAW stream, the requested frame period is 33,333,333 nanoseconds (30 fps), and the result returns 33,000,000 nanoseconds [Teaching example values]. The reciprocal, 1 ÷ 0.033 ≈ 30.3 fps, describes the nominal sensor cadence if that frame duration persists. Record both requested and returned durations, then use capture and completion timestamps, including dropped frames, to measure sustained application throughput. If the frame is tightly packed 4096×3072 RAW12, its payload is 4096×3072×12÷8=18,874,368 bytes=18 MiB [Teaching example values]; the live payload for an eight-frame buffer is therefore 144 MiB and can be included in this chapter’s resource budget. These values are constructed teaching examples. Actual frame duration, stride, and buffer count must be measured on T1/T2 devices using the event metrics defined in Chapter 15 and L15. Figure 15-4 illustrates finite capacity and shared resources.

![A finite queue feeding shared resources](../figures-en/ch15/queue.svg)

*Figure 15-4: A finite queue feeding shared resources. Stages 1 and 3 share the CPU (25 ms per frame, so at most 40 fps), while stage 2 runs on an accelerator (20 ms, 50 fps); the shared CPU therefore limits throughput, and a full queue drops the newest frame.*

Figure 15-5 relates quality, resources, and evidence.

![The four columns of a resource budget: quality, latency and frame rate, peak memory, and memory traffic](../figures-en/ch15/budget.svg)

*Figure 15-5: The four columns of a resource budget: quality, latency and frame rate, peak memory, and memory traffic. All four must use the same input contract, frame count, and measurement boundary.*

## Chapter Summary and Comprehension Check

A camera system is layered: the application issues requests, the Android framework manages sessions, and the HAL (on Qualcomm platforms, CamX/CHI) drives the sensor, the Spectra ISP, and buffers, while the CPU, Adreno GPU, and Hexagon NPU share the remaining work. Image data and control data travel on different paths, and every buffer has a format, a row stride, and a lifetime. Memory budgets come from the peak of simultaneously live buffers, not from the total ever allocated, and each copy costs bandwidth for both its read and its write. Serial latency is the sum of stage times, whereas pipelined throughput is set by the slowest stage; when arrivals outpace service, queues grow or frames are dropped. Fix quality, responsiveness, and memory constraints before choosing a design, and keep models, official facts, and measurements separate.

After completing this chapter, answer the following without looking at the text:

1. Compute the row payload and the allocated size of one frame from its width, bit depth, and row stride. Why do the two differ?
2. For a three-stage pipeline, what determines latency, and what determines throughput?
3. Which claims in your system diagram are models, which come from official documentation, and which are measurements?

## 15.7 Classroom Exercises and Homework

Classroom activities are interspersed throughout the 90-minute lecture; predict first, then check with small arrays or a program. Table 15-1 lists the classroom activities.

*Table 15-1: Chapter 15 classroom activities interleaved with the 90-minute lecture (predict first, then check).*

| Activity | Section | Student Activity | Observable Deliverable |
|---|---|---|---|
| E01 Layering and arrows | 15.1, 15.2 | Diagram the image, control, result, and candidate resources for one capture | Layered teaching diagram |
| E02 Buffer calculation | 15.3 | Calculate RAW12, 16-bit, 8-frame, and RGB float32 | Bytes/MiB table |
| E03 Copying and stride | 15.3 | Add a 6144-byte row stride and the read/write traffic for one copy | Revised budget with assumptions |
| E04 Pipelining does not mean low latency | 15.4 | Draw a three-frame timeline and compare 30/60 fps | Start/end and queueing table |
| E05 Capabilities and evidence | 15.5, 15.6 | Review missing evidence in the claim “the model runs on certain hardware” | Resource and measurement card |

H01–H06 are foundational homework tasks, and H07–H08 are research extensions; graduate students must also provide ablations and evidence. Answer keys are provided to instructors separately. Table 15-2 lists the homework problems.

*Table 15-2: Chapter 15 homework problems (H01–H06 core; H07–H08 research extensions).*

| Question/Type | Prompt | Assessment Focus |
|---|---|---|
| H01/Concept | Distinguish the roles of the application, framework, HAL, CamX/CHI, and hardware; diagram the data and request/result paths. | Interfaces, implementation, and control |
| H02/Calculation | Calculate the bytes and MiB for one/eight frames of tightly packed 4000×3000 RAW12 and 16-bit storage; add one RGB float32 frame and the given stride, and list excluded items. | Units, layout, and peak conditions |
| H03/Calculation | For 10/20/15 ms, calculate serial time, first-frame latency and throughput for ideal pipelining on independent resources; determine whether sustained 30/60 fps is possible, and calculate the read/write traffic for one RAW12 copy. | Latency, throughput, and metrics |
| H04/Concept | Why can peak throughput, model runtime, process memory, and system power consumption not substitute for one another? Explain the relationship between a teaching budget and actual measurements. | Measurement targets and scope |
| H05/Diagnosis | For preview stutter, growing buffers, and slow response despite fast processing, propose queueing/copying/shared-resource causes and logs that distinguish them. | Actionable diagnosis |
| H06/Design | For 8-frame fusion, freeze the format, stride, simultaneously live buffers, number of copies, stage resources, queue capacity/policy, and quality budget. | Complete resource contract |
| H07/Research | Separately add one copy and one shared resource in a simulation, keeping all other conditions unchanged; analyze throughput, tail latency, and dropped frames. | Single-variable changes and model boundaries |
| H08/Research | Use existing device logs to calibrate one stage or queue model; define timing events, thermal state, repetitions, and error. If no device is available, submit an executable measurement protocol. | Measurement-versus-prediction differences |

### Assigned ownership and bounded replay

Implement [the T16 student ledger](../companion/chapter_15/replay.py), then connect its lifecycle trace to the L15 resource ledger. A frame contract contains format/domain, width/height, row/pixel strides, valid area, capture timestamp, request/session identity and current owner. T16's actual byte-plane fixture is 3×2, row stride 8, pixel stride 2; offsets 0, 2, 4, 8, 10, 12 yield six owned bytes. It is an offline plane exercise, not a complete YUV camera conversion.

Acquire ownership before reading, copy only validated offsets, then close the original exactly once after copying or synchronous processing. On paired processing, use try/finally so exceptions also release; expiry, overflow and reset release unmatched images. The reference stores at most two pending images and two unmatched results, bounds diagnostic trace 256 and finished timestamp history 128. TTL 5 is simulated arrival-clock units. At1 ms/image, a 5 ms TTL can accumulate up to five unmatched arrivals, so capacity 2 must still overflow/drop; TTL alone does not bound memory under faster inputs.

Use separate evidence for normal association, out-of-order callbacks, duplicate image, timeout, processor exception, overflow and reset. Each actual image object must have close_count1. Retaining an output byte copy transfers data ownership; retaining a pointer to closed storage does not. The bounded timestamp history is not permanent deduplication; a session/reset policy must reject stale callbacks in a live application. Submit traces, pending/peak counts, close counts, a byte/traffic table and a sustained-load failure.

L15's total in-flight frame capacity and T16's per-store association bounds are different definitions. Record both and do not replace simulation times with native CPU or device times. P03 [systems reference](../companion/projects/project_systems.py) composes bounded replay and CPU inference; it supports the actual host path only. The new Chapter 14 RAW model has its own complete preprocessing/weights/resource record; T17's frozen scalar SR backend is a separate model.

## 15.8 Lab L15: Buffers and Discrete Events

**Companion code:** Companion modules in [`english/companion/`](../companion/README.md) for Chapter 15: [`replay.py`](../companion/chapter_15/replay.py) (owned-buffer lifetime `Buffer` and bounded-queue `Ledger`) and [`project_systems.py`](../companion/projects/project_systems.py) (end-to-end replay and resource telemetry). Run: `PYTHONPATH=english python3 -m companion.chapter_15.replay --output /tmp/ch15-replay`.

About 2 hours: 20/25/35/25/15 minutes to complete the protocol, byte table, pipeline, single-variable revision, and report.

```sh
python book/tools/labs/l15_pipeline.py --output /tmp/ch15-l15-v1
python -m unittest discover -s book/tools/tests -v
```

Table 15-3 lists the actual lab configuration.

*Table 15-3: Lab L15 configuration (frozen model; no device required).*

| Item | Actual Configuration |
|---|---|
| Input | 60 frames, 30/60 fps, fixed-period arrivals |
| Stages | Baseline 10/20/15 ms; the copy approach adds a separate 10 ms COPY stage |
| Resources | A/B/C are independent; in the shared-resource approach, A and C share a CPU |
| Serial baseline | Whole-frame 45 ms task on a single CPU; internal stages do not interleave with those of other frames |
| Capacity | Ideal: 10000; finite: 4; total in-flight includes processing/waiting; drop new arrivals when full |
| Scheduling | FIFO per resource, non-preemptive, schedule when idle, completion before arrival at the same time |
| Metrics | First frame, per-frame, P90, completion-interval rate, completed/dropped, peak in-flight |
| Budget | RAW12/16-bit/stride 6144/RGB float32; excludes Python objects and power consumption |

First check the three-stage hand calculation, then examine 30 fps with no drops and 60 fps with congestion. The program generates 10 test cases and 1515 stage events; events.json contains per-frame and per-stage data, metrics.csv contains distributions and capacity, buffers.json lists bytes/MiB/8 frames/copy read/write traffic, and config.json records the model and event hashes. There are no external ground-truth arrays; theoretical checks come from independent hand calculations.

Compare the effects of adding only a copy versus sharing only a resource: COPY does not change the 20 ms longest stage, but it adds to the path; the shared CPU changes the per-frame resource requirement and scheduling. Under finite capacity, the two approaches may have the same number of dropped frames but different wait distributions. Inspect the full events; do not use a single completion rate to explain all behavior.

Submit 2–3 pages of Markdown, a byte ledger, events/timeline, a single-variable comparison, quality constraints and items pending measurement, and rerun commands. Grading: question 15%, method 25%, reproducibility 20%, evaluation 25%, limitations 15%. Device calibration is attached separately with logs; simulated values do not overwrite measurement columns. Choose T2 only if the resources have been confirmed.

## 15.9 Project Transition and Further Reading

“System Resource Budget Card” columns: format, stride, simultaneous lifetime, copies, resource ownership, queues, and timing events. P01 budget a minimal ISP, P02 select multi-frame, P03 implement the app and backend, and P04 calibrate one shared assumption.

## Key Terms

Table 15-4 lists the key terms and abbreviations introduced in this chapter.

*Table 15-4: Key terms and abbreviations in Chapter 15.*

| Term / abbreviation | Expansion | Meaning in this chapter |
|---|---|---|
| HAL | Hardware abstraction layer | Interface between the Android camera framework and the vendor implementation |
| CamX / CHI | Qualcomm camera HAL / Camera Hardware Interface | Qualcomm's HAL implementation and its extension interface |
| Spectra ISP | — | the phone's hardware image signal processor |
| Hexagon NPU (HTP) | Hexagon Tensor Processor | Qualcomm's neural-network accelerator |
| Adreno GPU | — | Qualcomm's graphics processor, also used for parallel compute |
| Payload | — | Bytes of actual pixel data in a row or frame |
| Row stride | — | Bytes per row in memory, including padding (Equation (15-1)) |
| Peak live memory | — | Sum of the buffers alive at the same moment |
| Latency | — | Time from a frame's input to its output |
| Throughput | — | Frames completed per second; set by the bottleneck stage (Equation (15-2)) |
| Queue / backpressure | — | Waiting work when arrivals exceed service, and the mechanism that limits it |
| T0 / T1 / T2 | — | Practice tiers: PC model, public APIs on a device, and system-level access |

## References and Further Reading

[1] Android Open Source Project. *Camera* (camera HAL architecture and Camera2 framework overview). <https://source.android.com/docs/core/camera>.

[2] Qualcomm Technologies. *Qualcomm AI Engine Direct (QNN) SDK documentation*. Developer documentation; use the version that matches your SDK release.

[3] Qualcomm Technologies. *Camera Hardware Interface (CHI) / CamX architecture overview*. Developer documentation for the selected platform and BSP release.

[4] Qualcomm Technologies. *Qualcomm Intelligent Multimedia SDK (IM SDK) documentation* (GStreamer-based camera, inference, and multimedia plugins). Developer documentation.

Vendor documents describe candidate capabilities for specific platforms and versions; as Section 15.2.4 explains, only measurements on the actual device show what executed. Chapter 15 has no capture dataset; see the [Companion Code Index](../companion/README.md) for the Lab L15 code.
