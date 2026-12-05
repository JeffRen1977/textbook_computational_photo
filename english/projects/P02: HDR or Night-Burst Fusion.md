# P02: HDR or Night-Burst Fusion

Advanced undergraduate or graduate; 2–3 students; five weeks; 16–24 hours per student.

## Task and question

When does multi-frame fusion improve the selected scene, and when do motion, exposure, or correspondence failures prevent that improvement? Freeze a task and one main variable; select HDR or low-light as the main route rather than combining every feature.

## Minimum deliverables

A single-frame baseline, alignment/fusion, validity and motion rejection or fallback, static and motion cases, consistent display, a frame-count or exposure comparison, one independent ablation, regional failures, and a reproduction/resource package. Reuse L08/L09 as starting references, not as proof of real-device behavior.

## Weekly plan

Week 1: task/data/criteria. Week 2: single-frame and static fusion baselines. Week 3: alignment and motion/fallback. Week 4: evaluation, ablation, and resources. Week 5: cross-rerun, report, and defense.

## Evaluation contract

Freeze exposure/time metadata, response domain, target time, alignment, valid masks, fusion weights, reference source, and viewing. Use motion or generated ground truth only for scoring unless a separate oracle route is explicitly labeled. Report coverage, effective frame count, failures, capture span, and processing/buffer costs.

## Submission and milestones

Submit the problem, data/source manifest, code/environment version, configuration/model checksums, actual commands, results and same-display images, failures, resources, limitations, and individual contributions. If external data or weights have not been obtained, record the gap; a literature mention does not establish a supplied asset.

Every milestone needs a reviewable or runnable artifact and an owner. Reduce scope when resources are limited. Research extensions replace part of the base assignment rather than adding every module to one project.

Development trials may establish thresholds; freeze them before opening independent tests. Without ground truth, report only justified observations/proxies. Without a device, leave device measurements pending. Cross-rerun one baseline and one failure using the methods in [Chapter 18](../chapters/Chapter%2018%3A%20Emerging%20Topics%2C%20Research%20Methods%2C%20and%20Integrated%20Design.md) and L18. Reproduction success and meeting task criteria are separate decisions.

Each student must defend one key assumption, one domain/formula, one failure, and one system tradeoff. Evaluate team output and individual understanding separately; code volume, device price, and the highest absolute score do not automatically earn extra marks.

## Grading and defense

Problem/protocol 15%; baseline and fusion implementation 25%; quality/failure/ablation evaluation 30%; reproduction/resources 15%; individual defense/contribution 15%.

**Companion code (`english/companion/`):** [`hdr.py`](../companion/chapter_08/hdr.py), [`burst.py`](../companion/chapter_09/burst.py), [`registration.py`](../companion/chapter_08/registration.py), [`motion.py`](../companion/chapter_08/motion.py), and [`project_core.py`](../companion/projects/project_core.py) (`PYTHONPATH=english python3 -m companion.projects.project_core --output /tmp/p02`).
