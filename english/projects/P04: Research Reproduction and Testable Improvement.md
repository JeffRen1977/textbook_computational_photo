# P04: Research Reproduction and Testable Improvement

Graduate; 1–3 students; six weeks; 24–36 hours per student.

## Task and question

Can the principal assumption or result of a selected primary paper be reproduced, and why does one change improve or fail? Select HDR, burst, SR, learned ISP, or video. T0 can provide the initial route.

## Minimum deliverables

Primary source/permission card; task and hypothesis; documented reproduction differences; scene splits; traditional and paper baselines; one intervention; two independent ablations; cross-scene/domain evaluation; failures; resources; and a reproduction package.

## Weekly plan

Week 1: topic, sources, and resources. Week 2: minimal baseline. Week 3: reproduction differences. Week 4: one intervention. Week 5: ablations and generalization. Week 6: audit and defense.

## Evaluation contract

Keep domains, reference, and metric protocols consistent. Label approximations and deviations; do not inherit a paper score. Freeze success criteria before independent tests. Mark thresholds selected from old evidence as retrospective. Related frames/patches are not independent scene samples. A well-supported negative result can meet the project objectives.

## Submission and milestones

Submit the problem, data/source manifest, code/environment version, configuration/model checksums, actual commands, results and same-display images, failures, resources, limitations, and individual contributions. If external data or weights have not been obtained, record the gap; a literature mention does not establish a supplied asset.

Every milestone needs a reviewable or runnable artifact and an owner. Reduce scope when resources are limited. Research extensions replace part of the base assignment rather than adding every module to one project.

Development trials may establish thresholds; freeze them before opening independent tests. Without ground truth, report only justified observations/proxies. Without a device, leave device measurements pending. Cross-rerun one baseline and one failure using the methods in [Chapter 18](../chapters/Chapter%2018%3A%20Emerging%20Topics%2C%20Research%20Methods%2C%20and%20Integrated%20Design.md) and L18. Reproduction success and meeting task criteria are separate decisions.

Each student must defend one key assumption, one domain/formula, one failure, and one system tradeoff. Evaluate team output and individual understanding separately; code volume, device price, and the highest absolute score do not automatically earn extra marks.

## Grading and defense

Problem/sources 15%; baselines/reproduction 20%; ablation/generalization 30%; evidence/failures/reproduction package 20%; individual defense/contribution 15%.

**Companion code (`english/companion/`):** [`sr.py`](../companion/chapter_13/sr.py), [`learning.py`](../companion/chapter_14/learning.py), [`evaluation.py`](../companion/chapter_07/evaluation.py), and [`data_pack.py`](../companion/chapter_18/data_pack.py) (`PYTHONPATH=english python3 -m companion.chapter_18.data_pack --output /tmp/p04-data`).
