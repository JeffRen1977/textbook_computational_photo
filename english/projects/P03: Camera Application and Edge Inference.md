# P03: Camera Application and Edge Inference

Advanced undergraduate or graduate; 2–4 students; five weeks; 18–26 hours per student.

## Task and question

Can a complete camera-to-inference route preserve frame identity and numerical correctness while meeting its response/resource constraints? Choose a capability-checked T1 route or a clearly labeled T0 replay/CPU route.

## Minimum deliverables

Capability/version/model records; camera or replay data flow; frame/result association; correct layout/conversion; same-input numerical checks; bounded queues and resource timing; one optimization; failure recovery; and a runnable package. Reuse L16/L17 where appropriate. Real backend claims require actual execution evidence.

## Weekly plan

Week 1: capabilities, versions, and model freeze. Week 2: camera data flow. Week 3: same-input numerical checks. Week 4: timing and one optimization. Week 5: sustained operation, recovery, and demonstration.

## Evaluation contract

Record requests versus actual results, frame/timestamp association, YUV conversion domain, and separate model/transfer/queue/display timing. Preserve drops and memory. Report an actual CPU fallback as CPU; do not fill NPU/device columns with T0 values. The L16 reference APK/device route needs target build and execution records.

## Submission and milestones

Submit the problem, data/source manifest, code/environment version, configuration/model checksums, actual commands, results and same-display images, failures, resources, limitations, and individual contributions. If external data or weights have not been obtained, record the gap; a literature mention does not establish a supplied asset.

Every milestone needs a reviewable or runnable artifact and an owner. Reduce scope when resources are limited. Research extensions replace part of the base assignment rather than adding every module to one project.

Development trials may establish thresholds; freeze them before opening independent tests. Without ground truth, report only justified observations/proxies. Without a device, leave device measurements pending. Cross-rerun one baseline and one failure using the methods in [Chapter 18](../chapters/Chapter%2018%3A%20Emerging%20Topics%2C%20Research%20Methods%2C%20and%20Integrated%20Design.md) and L18. Reproduction success and meeting task criteria are separate decisions.

Each student must defend one key assumption, one domain/formula, one failure, and one system tradeoff. Evaluate team output and individual understanding separately; code volume, device price, and the highest absolute score do not automatically earn extra marks.

## Grading and defense

Capabilities/interface design 15%; data flow and numerical verification 25%; end-to-end evaluation 25%; reproduction/recovery/resources 20%; individual defense/contribution 15%.

**Companion code (`english/companion/`):** [`replay.py`](../companion/chapter_15/replay.py), [`deployment.py`](../companion/chapter_17/deployment.py), [`native_conversion.py`](../companion/chapter_17/native_conversion.py), [`native_backend.cpp`](../companion/chapter_17/native_backend.cpp), and [`project_systems.py`](../companion/projects/project_systems.py) (`PYTHONPATH=english python3 -m companion.projects.project_systems --output /tmp/p03`).
