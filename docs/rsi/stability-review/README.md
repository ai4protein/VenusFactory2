# Do decisions improve when earlier approvals are checked again?

**The test found no sustained advantage from correctly paired history.** Over 51 held groups the aligned cumulative selector ended at 210.373, compared with 212.675 at the start. The paired gain was 2.302 with a 95% interval from -0.918 to 5.778. In the aligned arm, the prespecified history rotation selected exactly the same programs. Learning from a separate follow-up sample produced a temporary difference at G2 that disappeared at G3. All three primary criteria failed. Only one endpoint qualified.

The outcome is literal title coverage among protein-related index records. It does not measure scientific discovery, protein function or intervention outcomes. This is a backwards transfer of a frozen program library to earlier publication years. A program is a pair of bounded score expressions for admitting and retaining a forecast. Approving a program is a separate decision made across groups.

## Design and separate historical sample

The [original plan](PROTOCOL.md) specified both selection and the minimum group counts. The 2025 attempt stopped with 25 complete groups, below 32. No development or test counts were released. The first screen is preserved in [stopped.json](stopped.json) and its original implementation at commit 60503be. The [new calendar](SEASONS.md) was fixed before the historical intake, using the same allocation and evidence thresholds. The [secondary rule](FEEDBACK.md) was added during intake, before allocation. Both decision histories were committed at 35b1990 before scoring. Digests check the recorded files. They cannot independently attest first access.

The [Europe PMC search](https://www.ebi.ac.uk/europepmc/webservices/rest/) returned 399,807 records. Of these, 344,644 survived initial eligibility. There were 448 successful requests including 12 counts, one HTTP 503 followed by recovery, and 65 exact duplicate cursor rows across reconciliations. The 1988 first-quarter request returned 7,483 of 7,486 records. Two date subintervals recovered full membership with matching prior records. Two inconsistent dates were excluded from ordering. See [collection accounting](collection.json) and [flow](flow.json).

| Period and role | Eligible outlet-periods | Selected | Other role already used | Shared name pair | Remaining |
|---|---:|---:|---:|---:|---:|
| 1986-1991 support | 584 | 252 | 41 | 263 | 28 |
| 1992-1997 target | 892 | 379 | 123 | 390 | 0 |

One target from an unfinished group was discarded. Exactly 63 complete groups qualified. The access-flag endpoint needed 64 groups to support separate samples and was not tested. Each group had four support and six target outlets. The 12 development groups supplied three batches of four. The 51 held groups contained 204 support and 306 target outlets. In each target the last six papers were scored, for 1,836 distinct scored papers. Neither shared journals nor pairs of normalized author signatures were allowed across selected groups. This favors less connected journals. Author signatures are imperfect, historical indexing is mutable, and selection cannot guarantee independence from all earlier studies or model exposure.

All comparisons reuse the [original programs](../archive-coverage/policies.json) and [delivery ledger](../archive-coverage/requests.jsonl). That study requested gpt-6.3-astra at ultra effort through local Codex for 30 slots, with 453,357 input and 414,216 output tokens, 120 reconnections and no service-confirmed model identity, effort or cost. There were **zero additional writer requests or model tokens** in this transfer. Each selection method had the same opportunities, proposals and outcomes. Decision computation varies. All four historical program losses can be calculated in advance, but only eligible columns at that wave may enter selection. The proposals remain unchanged even if approval takes a different path.

## Primary results

Loss is mean Brier loss per scored paper times 1,000. Gain is reference loss minus evaluated loss. Intervals resample complete held groups 20,000 times, keeping three lineages paired within each group. They condition on the learned programs and the small development sample. These are marginal intervals. The criteria require joint success, with no selection of a favorable comparison. Full results include every arm, all paired group totals and sensitivity to dropping a group or changing writer.

| Aligned path | G0 | G1 | G2 | G3 |
|---|---:|---:|---:|---:|
| Historical approval, full calibration | 213.015 | 212.689 | 212.202 | 213.021 |
| Historical approval, strict admission | 212.675 | 212.535 | 211.756 | 212.687 |
| Cumulative selection | 212.675 | 212.675 | 211.032 | 210.373 |
| Rotated outcomes | 212.675 | 212.675 | 211.032 | 210.373 |
| Most recent batch only | 212.675 | 212.675 | 212.675 | 212.675 |
| Cumulative without deletion veto | 212.675 | 212.639 | 211.032 | 209.541 |
| Always adopt | 212.675 | 212.771 | 211.032 | 209.858 |

Constant p scored 214.733, always q scored 226.688 and the positive prefix then positive trial baseline scored 213.632. G3 cumulative selection scored 212.277 in the reassigned-writer arm and 212.864 in the unaided-writer arm. Earlier reassignment of writer feedback is distinct from rotating outcomes during the current selection experiment. The scheduled rotation left the reassigned arm unchanged as well. In the unaided arm it altered one program and 13 lineage-target decisions per generation.

| Aligned G3 comparison | Gain | 95% interval |
|---|---:|---:|
| Strict admission versus warm | 0.334 | -0.511 to 1.440 |
| Versus cold admission with warm retention | 0.095 | -0.023 to 0.245 |
| Versus fully cold | 0.381 | 0.119 to 0.700 |
| Versus three-of-four admission | 0.512 | -0.292 to 1.593 |
| Cumulative versus rotated outcomes | 0.000 | 0.000 to 0.000 |
| Versus recent only | 2.302 | -0.918 to 5.778 |
| Versus no deletion veto | -0.832 | -1.773 to -0.007 |
| Versus always adopt | -0.516 | -1.708 to 0.649 |
| Versus historical approval with strict admission | 2.313 | 0.087 to 4.970 |
| Versus G0 | 2.302 | -0.918 to 5.778 |

Strict admission changed 53 of 918 repeated lineage-target decisions compared with warm. It blocked 32 admissions and restored 21. It prevented 26 errors worth 1.001 loss units and lost 27 beneficial changes worth 0.667 units. Its advantage over warm changed sign under one group deletion. Only nine decisions across seven groups separated it from cold admission with warm retention. The fully cold comparison alone cannot identify the contribution of the admission safeguard.

Cumulative selection accepted four offers and rejected five. Each acceptance improved held performance over holding. Two refusals missed improvements. No return occurred in this arm. At G3 the first lineage's offer beat holding by 339 summed loss units on development but lost by six after deleting the most favorable group. The veto cost 2.496 held loss units in that lineage, accounting for the entire mean deficit relative to removing the veto. The development totals use integer units of 1/2400 per target. The three consecutive paired gains were 0, 1.643 and 0.659. Only the second lineage improved in the last step. The G3 interval was -0.118 to 1.553.

## What failed at G3?

The historical program and the delayed-feedback selector both suffered a return in the third lineage. They returned different components.

* Under historical approval the third lineage restored the G1 admission expression and retained the G2 keep expression. The original G3 loss rose by 0.818 on average (gain interval -2.276 to 0.481). There were 51 additional admissions in the third lineage. The 28 beneficial changes saved 1,498 integer units but 23 harmful changes cost 3,800, a net loss of 2,302. The [path calculation](posthoc.py) prints both signed sums. The lineage lost 3.135 scaled points. The other two gained 0.637 and 0.042. The new cumulative selector held G2 on that lineage.
* Under [delayed feedback](feedback.lock), the third lineage missed a useful G1 proposal during development. The subsequent check changed the estimated acceptance gain by +52 integer units at G2, turning a tie into an acceptance. At G3 the return score of 406 exceeded the adjusted new-offer score of 107. The selector returned the whole program to G0. The follow-up gain for that return was -714. On held groups this return cost 2.757 scaled points in the third lineage. The other two rejected their offers, leaving their scores unchanged while missing potential gains.

| Aligned follow-up method | G0 | G1 | G2 | G3 |
|---|---:|---:|---:|---:|
| Learned offsets | 212.675 | 212.608 | 211.756 | 212.675 |
| No offsets | 212.675 | 212.608 | 212.675 | 212.675 |
| Rotated follow-up | 212.675 | 212.608 | 211.756 | 212.675 |

The G2 advantage of 0.919 over no offsets had an interval from -0.307 to 2.251. G3 lost the full difference. On held groups one of three acceptances and two of three returns were harmful. Two of three refusals missed improvements. Across all three arms, return was available in nine of 27 learned decisions. Only one such opportunity had any earlier return feedback and its adjustment was zero. None could use a nonzero learned return adjustment. The test therefore cannot establish whether return thresholds improved with experience.

## Pairing sensitivity after scoring

The planned rotation changed 59 of 72 outcome pairs during cumulative selection. It changed two of nine leading choices before the deletion veto and none of the aligned active program indices. For delayed feedback it altered 25 of 36 follow-up pairs. Four of nine aligned score pairs changed but all actions matched. The zero contrasts describe those particular controls.

An exploratory [development-only permutation analysis](pairing.py) tested whether the fixed rotation was representative. Across 512 synchronized within-k random reassignments, only four preserved all nine cumulative active indices and 20 preserved all three G3 indices. For delayed feedback, 442 preserved the entire sequence. The primary selection path is sensitive to pairing despite the tie with the single scheduled rotation. This diagnostic does not estimate the benefit of correct pairing on unseen outcomes. No permutation was selected for rescoring. The [diagnosis](diagnosis.json) also includes the separate post hoc held path accounting above.

An informative next test would need repeated opportunities to use prior return feedback, multiple predeclared history controls, and independent samples for further cycles in which a changed parent can alter new proposals. No live policy or manuscript was changed.

## Numerical replay

Use Python 3.12 or newer in this directory. No model, credentials, network or third-party package is needed for replay.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error verify.py
python -B -E -S -W error posthoc.py
```

[Development counts](development.json), [test counts](test.json), [choice histories](decisions.lock), [primary results](results.json) and [secondary results](feedback.json) support exact replay. The verifier checks cold, full and reduced votes against a second expression interpreter, independently checks selection and all principal contrasts, and rebuilds the two sealed decision histories. The last two commands print these final digests in order.

```text
529ee07b3bc50eb986493805cc00338ef4e4b11d8d1de4601b165608ee9274e3
cc5acc149500bd38c3ae731f40bd7f2fb10c1411fb73f888b890110e904fec32
```
