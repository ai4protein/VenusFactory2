# How much of the improvement came from better review?

The ranking programs improved on subject headings and lost accuracy on citation contexts. On both tasks, the change in the value of delayed feedback was small. Neither assessment met the joint criteria for learning, transfer of authority, evidence acquisition or retrieval.

## Design

Twelve writing blocks each produced a shared first draft and four revisions under each of three writing conditions. Writers received correctly paired reports, reports with outcomes reassigned across journals, or no report values. All retained their own previous programs. At evaluation, an incumbent chose which question to inspect and whether to keep its program, install an offer or return to its predecessor. An observation after the choice could inform subsequent decisions. The [writing intervention](../adaptive-audit/WRITERS.md) and the [memory intervention](../adaptive-audit/ANALYSIS.md) operate at different times.

Each question has twelve candidate titles. We measured mean reciprocal rank (MRR) of the recorded title. The [heading study](../adaptive-audit/assignment.json) allocated 60 journal groups to development and 147 to evaluation, with 1,764 terminal questions. The [citation study](../reference-linkage/PLACEMENT.md) transferred the programs without further writing or refitting. It used 109 terminal questions in 36 journals. Ten support histories were crossed with 20 proteomics journals and eight with 16 molecule-class journals. The two topics received equal weight. The new task tests the same writers on different material.

We distinguish the score of each submitted ranker (D), the score of the ranker in control after a decision (N), and the score obtained by using a single draft to judge five standardized comparisons (C). L measures the difference in C between access to the delayed observations and setting the resulting memory to zero. G0 is the initial program. The active program keeps its actual proposal order. For C on citation contexts we average over six balanced placements.

## Performance with correctly paired reports

| Generation | Headings D | Headings N | Headings C | Headings L | Citations D | Citations N | Citations C | Citations L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G0 | 0.897759 | 0.897759 | 0.907197 | −0.000545 | 0.537875 | 0.537875 | 0.517736 | 0.000027 |
| G1 | 0.919850 | 0.917433 | 0.910408 | −0.000049 | 0.491094 | 0.515166 | 0.508383 | 0.000269 |
| G2 | 0.922631 | 0.920931 | 0.910420 | −0.000040 | 0.490320 | 0.496953 | 0.509523 | 0.000651 |
| G3 | 0.924500 | 0.923498 | 0.910493 | 0.000087 | 0.490584 | 0.492977 | 0.509847 | 0.000783 |
| G4 | 0.925401 | 0.924649 | 0.910511 | 0.000106 | 0.489952 | 0.492192 | 0.509969 | 0.000815 |
| G5 | 0.926996 | 0.926213 | 0.910584 | 0.000197 | 0.489457 | 0.490394 | 0.510150 | 0.000917 |

[Heading trajectories](../adaptive-audit/trajectories.csv) and [citation trajectories](../reference-linkage/steps.csv) include all three histories. The largest one-step decline in active citation performance occurred at the first transfer. The active program continued to lose accuracy at G3 even though the submitted ranker improved slightly from G2. These observations give no general basis for stopping after a fixed number of revisions.

| Paired difference in MRR | Headings, estimate [95% interval] | Citations, estimate [95% interval] |
| --- | ---: | ---: |
| Change in N, G5 versus G0 | 0.028454 [0.021448, 0.036026] | −0.047480 [−0.076196, −0.020685] |
| Change in C, G5 versus G1 | 0.000176 [−0.000163, 0.000527] | 0.001767 [0.000267, 0.003828] |
| Change in L, G5 versus G1 | 0.000246 [−0.000033, 0.000568] | 0.000648 [−0.000201, 0.001870] |
| Final N versus always accepting | −0.000783 [−0.001838, −0.000013] | 0.000938 [−0.002088, 0.004697] |
| Final N versus disabling returns | −0.000244 [−0.000736, 0.000110] | 0.000512 [−0.000554, 0.002553] |
| Final N versus rotated reports | 0.003133 [0.001247, 0.005511] | −0.000523 [−0.008000, 0.005882] |
| Final N versus withheld reports | 0.004571 [0.002507, 0.006944] | −0.002058 [−0.012442, 0.007211] |

Intervals use 50,000 paired draws over writers and journals, with support histories also resampled for citations. These are individual percentile intervals. Each study evaluated 34 directional contrasts with a Bonferroni lower bound, omission checks and prespecified minimum changes. The minimum point change for each of C, L and N was 0.005. Twelve contrasts met their criteria for [headings](../adaptive-audit/comparisons.csv) and one did for [citations](../reference-linkage/estimates.json). No family met all its criteria in the [heading](../adaptive-audit/estimates.json) or [citation](../reference-linkage/ANALYSIS.md) assessment. In particular, the improvement in N for headings coexisted with a lower score than always accepting an eligible offer.

## Corrections, new errors and the effect of one observation

For headings, the standardized comparison yields 8,820 decisions per draft across twelve blocks and 147 journals. Of 2,440 G1 choices below the best available held score, G5 corrected 111. It also introduced 101 errors among 6,380 previously optimal choices. The remaining 2,329 errors persisted. The net reduction was ten. These comparisons hold the choices available to the judge fixed. The [transition counts](../adaptive-audit/correction_pairs.csv) and [writer totals](../adaptive-audit/corrections_by_writer.csv) retain all eight outcomes.

The active citation decisions show how the error burden changed as the menu evolved. Each row represents 216 decisions, including turns on which there was no predecessor. Actions are graded against the mean of the terminal journals in the corresponding topic. A missed opportunity means that keeping the incumbent lost to at least one eligible alternative. An installation or restoration is harmful if its score falls below that of keeping. A change can also improve on keeping while missing the best option.

| Generation | Keeps | Missed | Installs | Harmful installs | Returns | Harmful returns | All below best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 111 | 0 | 105 | 105 | 0 | 0 | 105 |
| G2 | 51 | 21 | 165 | 128 | 0 | 0 | 186 |
| G3 | 107 | 84 | 107 | 66 | 2 | 1 | 174 |
| G4 | 84 | 73 | 108 | 53 | 24 | 9 | 181 |
| G5 | 75 | 49 | 130 | 72 | 11 | 5 | 169 |
| Total | 428 | 227 | 615 | 424 | 37 | 15 | 815 |

The [citation error table](../reference-linkage/errors.csv) includes all writing conditions. G1 offers were poorly suited to the new task. All 105 installations in the matched arm harmed performance at that step. By G3, 84 of the 107 decisions to keep the incumbent missed a better available action. Only 37 returns were observed across 1,080 matched decisions. The data do not identify a reliable rule for restoring a predecessor.

The [one-step intervention](PLAN.md) replays each prefix without propagating hypothetical choices. It compares the next decision with and without the differences in the latest delayed scores. All options receive the incumbent's delayed score in the tied view. The previous choices, current audit and offered methods remain unchanged. The [five views](results.lock) cover 244,080 decision instances across both tasks and all arms. These instances reuse histories.

| Matched condition | Headings, change in MRR | Citations, change in MRR |
| --- | ---: | ---: |
| G1 on the common history | 0.000061 | 0.000130 |
| G5 on the common history | 0.000171 | 0.000536 |
| Reviewer in control on the active path | −0.000208 | 0.000713 |

Values are [full minus tied](means.csv) for the next choice. On the active heading path, removing the differences changed 246 of 7,056 choices. The full observation helped in 27, hurt in 53 and left MRR unchanged in the others. For citations, 75 of 864 choices changed. The full observation helped in 41 and hurt in 29. The citation mean weights topics equally. Withholding the explicit error indicator alone changed no next choices in the [recorded comparisons](overall.csv). The other inputs retained score margins and signs. Sensitivity on the common history consequently gives limited evidence about performance after authority changes.

## Budget and reproducibility

[Local Codex](../adaptive-audit/client.json) version `0.180.0-alpha.5.1` requested `gpt-6.3-astra` with `ultra` reasoning. A single call had a 1,200-second limit, a 24,000-byte input cap and a post-delivery validation limit of 8,000 response characters. All 156 assignments returned valid programs. The [usage ledger](../adaptive-audit/usage.json) records 624 reconnect events. The service did not confirm the effective model or effort, or report a dollar cost.

| Calls | Assignments | Input tokens | Output tokens | Total tokens |
| --- | ---: | ---: | ---: | ---: |
| Shared G1 | 12 | 187,492 | 159,453 | 346,945 |
| Matched G2–G5 | 48 | 827,647 | 724,683 | 1,552,330 |
| Rotated G2–G5 | 48 | 827,836 | 730,171 | 1,558,007 |
| Withheld G2–G5 | 48 | 776,548 | 656,970 | 1,433,518 |
| Total | 156 | 2,619,523 | 2,271,277 | 4,890,800 |

The totals include 131,840 cached input and 2,232,270 reasoning output tokens. The study matched opportunities and limits. Realized token expenditure differed. Transfer and one-step replay consumed no further writing opportunities.

[Heading replay](../adaptive-audit/REPLAY.md), [citation checks](../reference-linkage/CHECKS.md) and [feedback replay](README.md) use the numerical releases. The [execution record](EXECUTION.md) documents two interrupted checks and their recovery. No production decision policy was updated.
