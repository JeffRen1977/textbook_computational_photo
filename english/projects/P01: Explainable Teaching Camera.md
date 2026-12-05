# P01: Explainable Teaching Camera

Core undergraduate; 2–3 students; four weeks; 12–16 hours per student.

## Task and question

How do individual modules change the output of the same RAW input? Choose a refutable question and freeze the data, baseline, variable, criteria, and resource budget using the evidence template. This brief specifies student work; it does not claim a completed project.

## Minimum deliverables

An explicit RAW contract; black-level subtraction, demosaicing, fixed WB, CCM, and encoding; stage records; one deliberate fault and its diagnosis; a same-input comparison; one failure case; and an executable reproduction package. Reuse L03 and evaluation ideas from Chapter 7; a control or color extension should keep the core problem small.

## Weekly plan

Week 1: task, inputs, and contract. Week 2: minimal ISP and stage records. Week 3: a single-variable comparison, injected failure, and evaluation. Week 4: reproduction, report, and individual defense.

## Evaluation contract

Use the same source input, domain, crop, and display. Preserve clipping, abnormal samples, and boundary failures. Explain which observations support the diagnosis. Device-specific parameters remain pending until checked on the actual device.

## Submission and milestones

Submit the problem, data/source manifest, code/environment version, configuration/model checksums, actual commands, results and same-display images, failures, resources, limitations, and individual contributions. If external data or weights have not been obtained, record the gap; a literature mention does not establish a supplied asset.

Every milestone needs a reviewable or runnable artifact and an owner. Reduce scope when resources are limited. Research extensions replace part of the base assignment rather than adding every module to one project.

Development trials may establish thresholds; freeze them before opening independent tests. Without ground truth, report only justified observations/proxies. Without a device, leave device measurements pending. Cross-rerun one baseline and one failure using the methods in [Chapter 18](../chapters/Chapter%2018%3A%20Emerging%20Topics%2C%20Research%20Methods%2C%20and%20Integrated%20Design.md) and L18. Reproduction success and meeting task criteria are separate decisions.

Each student must defend one key assumption, one domain/formula, one failure, and one system tradeoff. Evaluate team output and individual understanding separately; code volume, device price, and the highest absolute score do not automatically earn extra marks.

## Grading and defense

Problem/contracts 15%; method and implementation 25%; stage diagnosis and evaluation 25%; reproduction/resources 20%; individual defense/contribution 15%.

**Companion code (`english/companion/`):** [`raw_data.py`](../companion/chapter_02/raw_data.py), [`sensor.py`](../companion/chapter_02/sensor.py), [`isp.py`](../companion/chapter_03/isp.py), [`color.py`](../companion/chapter_06/color.py), and [`evaluation.py`](../companion/chapter_07/evaluation.py) (see [`english/companion/README.md`](../companion/README.md)).
