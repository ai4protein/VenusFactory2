# Later rules withdrew less often, with no consistent gain in search quality

A five-generation experiment separated the decision to start a trial from the decision to continue it. On the new indexing panel, loss declined from 0.111841 at G1 to 0.109553 percentage points at G5. All six paths changed in this direction. When every generation started from the same parameters, loss instead rose from 0.109745 to 0.111030. Neither comparison excluded zero after adjustment. On the expert panel, the ordinary inherited rules continued every admitted trial across all six checkpoints. Neither endpoint met the [transfer criteria](TRANSFER.md).

## What could change

Each proposal reached trial if its first observed gain was positive. Only the decision following the second observation could differ across methods. The terminal outcome was hidden until after this decision. Thus only harmful continuation and missed gains following withdrawal could contribute to improvement. Costs are percentage points of two-period opportunity loss averaged over **all** offers, including refusals and ties. Lower values are better. The comparisons condition on the same 78 historical offers and the same two supplier folds.

| Endpoint and method | G0 | G1 | G2 | G3 | G4 | G5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Expert relevance, ordinary inheritance | 0.055752 | 0.055752 | 0.055752 | 0.055752 | 0.055752 | 0.055752 |
| Expert relevance, common start | 0.055752 | 0.055752 | 0.055520 | 0.055520 | 0.055520 | 0.055520 |
| Manual indexing, inheritance | 0.110274 | 0.111841 | 0.110237 | 0.109626 | 0.109626 | 0.109553 |
| Manual indexing, reset | 0.110274 | 0.111841 | 0.110237 | 0.109881 | 0.110996 | 0.110151 |
| Manual indexing, inheritance without error table | 0.110274 | 0.111841 | 0.110884 | 0.109966 | 0.109966 | 0.109928 |
| Manual indexing, reset without error table | 0.110274 | 0.111841 | 0.110884 | 0.110182 | 0.110601 | 0.110149 |
| Manual indexing, common start | 0.110274 | 0.109745 | 0.110981 | 0.111023 | 0.111023 | 0.111030 |
| Manual indexing, common start with reset | 0.110274 | 0.109745 | 0.110981 | 0.110596 | 0.109830 | 0.109915 |

G0 uses equal weights and a zero threshold. G1 installs a shared initial proposal within each path. The two arms within each feedback condition still share the parent, step and prompt at G2. Consequently G3 is the earliest point at which inheritance can differ from reset. With feedback, the number of paths with different parents at G3, G4 and G5 was five, six and six. The corresponding numbers with a different action on at least one nonzero terminal gain were three, six and six for indexing, and zero throughout for expert relevance.

## What accounted for the change

The fitted weight on the first observation ranged from 30% to 60% at G1 and from 58% to 100% at G5 across the two supplier folds and six paths. Three of the twelve G5 fits placed all weight on the first observation. None of the retained G5 generators in the inheritance arm used regional adjustments. Seven proposals with regions were rejected and one was rolled back. The accepted proposals in that arm used global rules.

On indexing, 2,764 of 42,588 offers reached trial per path. Of these, 914 had a positive terminal gain, 270 a negative gain and 1,580 a tie. Across the six paths, withdrawal fell from 904 to 282 of 16,584 trials. All 622 changes were from withdrawal to continuation. Of these, 334 had nonzero terminal gain. Loss from missing beneficial changes declined by 0.002333 points while harm from continuing increased by 0.000046. The G3 and G4 losses coincided. The G3 to G5 reduction of 0.000072 came entirely from path five. Continuing every admitted trial yielded 0.109479, slightly below the fitted G5 loss on average and better on each path.

The ordinary starting positions improved more than the fitted rules. Before choosing among the five positions, the terminal component of indexing loss fell from 0.009289 to 0.005709. The additional benefit of calibration fell from 0.001341 to 0.000049. With a common start, calibration saved 0.000528 at G1 and cost 0.000756 at G5. Three paths deteriorated, and three tied. The common start controls the initial rule and regional intercepts while preserving search directions. It cannot identify a separate effect of historical feedback on every component. The historical topics form one calibration block, so the learned history window cannot affect this transfer measurement.

## Did the second observation guide withdrawals?

An exploratory [matched analysis](audit/matched_withdrawal.json) held the number of withdrawals fixed within each path, document group, supplier fold and observed first gain. If n trials in a stratum had terminal gains summing to S and the reviewer withdrew w of them, withdrawing w uniformly at random would cost wS/n relative to continuing all, before normalization. This expectation uses the realized withdrawal count. It is unavailable to a prospective policy.

On indexing, the expected reduction in loss under this reassignment was 0.002250 points from G1 to G5. The observed reduction was 0.002287. The difference of 0.000037 was small. At both checkpoints the observed rule had slightly higher loss than this matched expectation. These observations are consistent with a shift in the frequency of withdrawal within strata. They give little evidence of better discrimination using the second observation. The calculation conditions on decisions made in the evaluation sample and cannot assign a causal share of the improvement to a mechanism.

## Paired savings

Positive values favor inheritance with feedback at G5. The last two rows compare common starts. Intervals use the paired path and group margins and the planned adjustment across all 20 contrasts. Each row is conditional on the sampled paths, shared calibration, fixed offers and queries. Narrow or degenerate intervals on the expert panel can reflect identical decisions in these samples.

| Reference | Expert relevance, pp [interval] | Manual indexing, pp [interval] |
| --- | ---: | ---: |
| G1 | 0 [0, 0] | 0.002287 [−0.006925, 0.011499] |
| Reset | 0 [0, 0] | 0.000598 [−0.002066, 0.003262] |
| Inheritance without error table | 0 [0, 0] | 0.000375 [−0.001470, 0.002219] |
| Always continue | 0 [0, 0] | −0.000074 [−0.000931, 0.000783] |
| Empirical x | −0.001397 [−0.008931, 0.006137] | 0.016770 [−0.011838, 0.045379] |
| Empirical x + y | −0.001195 [−0.008836, 0.006445] | 0.017277 [−0.010156, 0.044709] |
| G3 | 0 [0, 0] | 0.000072 [−0.000424, 0.000569] |
| Inheritance by feedback interaction | 0 [0, 0] | 0.000377 [−0.002326, 0.003080] |
| G1 with common start | 0.000232 [−0.001553, 0.002017] | −0.001284 [−0.008601, 0.006032] |
| Reset with common start | 0.000232 [−0.001553, 0.002017] | −0.001115 [−0.008586, 0.006357] |

## Why the design could not demonstrate a useful effect

The expert panel had 172 positives among 10,494 candidates. Of 24,804 offers per path, 771 reached trial and 660 of these ended in ties. Positive terminal gains occurred in only two groups and negative gains in four, below the required ten of each. The small common-start gain came from one path. The indexing panel met this support check with 42 and 29 groups, respectively.

The support check missed an important constraint. Holding admission fixed, even perfect knowledge of the final outcome can at most remove all G1 harm from continuation and all G1 missed gains after withdrawal. The resulting sample upper bounds were 0.002125 for expert relevance and 0.007948 for indexing. Both fall below the specified 0.01 margin. Under the common start the bounds were 0.002125 and 0.005852. Thus the planned useful-effect threshold was unreachable on these samples. This limits interpretation of the failed criterion. It provides no evidence of population equivalence. The adjusted intervals describe sampling uncertainty and can extend beyond the bound for a particular realized panel.

## Development decisions

The outer selector held its own rule fixed. In the 96 logical decisions after initialization, it accepted 49 proposals, rejected 46 and rolled back one. Logical counts include shared requests. Comparing against the subsequent C batch, the inheritance arm accepted one proposal that proved harmful and rejected five that would have helped. Two of those missed opportunities occurred at G4 and three at G5. At G3 the arm accepted one proposal and rejected five, including three for which all three observed savings were zero.

The only rollback occurred on path three of the inheritance arm at G5. The proposed generator saved 1,729 basis points summed over batch A and lost 6,201 on B. The subsequent C comparison favored the parent by 600 in the same summed units. This event came too late to inform another generation, and there was no erroneous outer rollback to learn from. The two feedback arms received aggregate trial errors from G1–G4 in later prompts. Both state controls omitted this table. The experiment does not establish that the outer selector learned when to override itself.

## Interpretation for the paper

The evidence supports a change in the operating point of the review rule. A more permissive rule lost fewer beneficial trials on one bibliographic proxy. The common-start comparison does not support improved search, and the experiment offers no demonstration of sustained scientific self-improvement. Manual indexing measures topical overlap. Expert judgments concern a single literature task. Neither measures a change in a protein property or the quality of a proposed experiment.

[Full numerical results](results.json) · [Development audit](development.json) · [Retrospective ceilings](headroom.json) · [Feasibility analysis](feasibility.md)
