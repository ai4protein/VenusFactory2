# When does historical feedback improve screening decisions?

Correctly linking observations to their consequences reduced screening loss on both sets of publications. Most of this advantage was present in the first generation. Neither assessment established continued improvement in the ability to learn from feedback. When asked to judge proposed replacements for their own ancestor, the fifth-generation supervisors changed few decisions. The direction of the mean effect differed between collections.

## Design and outcomes

Twelve paths each produced five successive proposals for a decision rule. A rule specified which historical observations to pool, the minimum number required and how large the average benefit must be to change a decision. It could permit a previously refused trial, withdraw a previously accepted change, or continue after a proposed withdrawal. The [retention procedure](PROTOCOL.md) that selected these rules was fixed. All three alternatives could be scored offline, including rejected proposals.

We measured recovery of ten publication topics in [UPCLASS](https://doi.org/10.5281/zenodo.3672781) and five [evidence categories](https://geneontology.org/docs/guide-go-evidence-codes/) among papers cited in [Gene Ontology annotations](https://release.geneontology.org/2026-08-05/annotations/gaf/index.html). The held-out sets contained 94,800 papers in 316 groups and 31,800 papers in 212 groups, respectively. Training, prior estimation and adaptation used separate observations within each collection. The same 16 title rankers, proposal streams and scoring procedures were used on both collections. The second collection changes the documents and prediction target. It does not replicate generation of the rules.

Credit was the number of labeled papers among the first ten. In the ranking study, loss was the shortfall from the better ranker in each of two exposure periods. In the upgrade study, regret was the shortfall from the best attainable sequence of actions in hindsight. Both are reported in percentage points per period. A positive saving means that the designated learner reduced loss relative to the comparator. Missing labels may reflect incomplete curation. These outcomes measure retrieval of published tags and do not measure the validity of a scientific hypothesis.

## Does a later rule make better use of feedback?

| Held-out ranking loss | G1 | G2 | G3 | G4 | G5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Topics, matched outcomes | 2.608600 | 2.612836 | 2.609771 | 2.609391 | 2.608188 |
| Topics, reassigned outcomes | 3.304869 | 3.303929 | 3.315187 | 3.327383 | 3.314643 |
| Evidence codes, matched outcomes | 2.830459 | 2.803361 | 2.785795 | 2.777024 | 2.773683 |
| Evidence codes, reassigned outcomes | 3.068470 | 3.069772 | 3.069797 | 3.075300 | 3.075373 |

| Savings at G5 and adjusted interval | Topics | Evidence codes |
| --- | ---: | ---: |
| Against reassignment within each initial action | 0.706454 [0.589162, 0.823747] | 0.301690 [0.183932, 0.419448] |
| Against G1 | 0.000412 [−0.027747, 0.028571] | 0.056776 [−0.012403, 0.125955] |
| Against G3 | 0.001582 [−0.018689, 0.021853] | 0.012112 [−0.024747, 0.048970] |
| Increase in the advantage of matching since G1 | 0.010186 [−0.085530, 0.105902] | 0.063679 [−0.010621, 0.137979] |
| Against the fixed rule giving fourfold weight to historical performance | −0.293513 [−0.364825, −0.222200] | −0.097386 [−0.190470, −0.004302] |

Each [topic contrast](tables.md) and [evidence-code contrast](replication/tables.md) pairs the same paths and document groups. The primary intervals combine the two marginal standard errors and adjust for twelve comparisons per assessment. G5 beat each of 31 additional within-action reassignments on both assessments. The matching advantage increased from G1 in 19 of 31 reassignments for topics and all 31 for evidence codes. These reassignments reuse the fitted programs. On both collections the simple fixed rule achieved lower loss than G5.

The evidence-code mean improved at all four steps. At the last step two paths improved, eight tied and two worsened. The [separate crossed bootstrap](durability/tables.md) gave positive adjusted intervals for cumulative improvement [0.009215, 0.129238] and growth in the matching advantage [0.008733, 0.145290] on this collection. Both primary intervals included zero. None of the four bootstrap intervals for adjacent improvements had a strictly positive lower bound. The cumulative result therefore depends on the uncertainty calculation. Neither collection met the criteria for continued gains.

## Did better development choices transfer to new publications?

The gate accepted 15 of the 48 proposals after initialization, rejected 30 and withdrew three after trial. Its mean development gap to the best feasible action in hindsight declined from 0.006782 at G2 to 0.001718, 0.001266 and zero at G5. The choice at the end of a trial affects only the remaining period. A withdrawal can avoid further loss while leaving the cost of trial unchanged.

In the [descriptive comparison of the same offers](gate-results.md), the retained rule lost to its alternative on the independent topic groups in 5, 2, 4 and 3 cases across G2–G5. Eight accepted proposals lost to the parent and six rejected proposals would have improved on it. All three withdrawals avoided a worse terminal choice. The small number of withdrawals precludes a general conclusion. A smaller development gap did not consistently identify better choices on other articles.

## Does better feedback change the proposal itself?

Each of 60 packets supplied one common G1 parent to three fresh calls. One call received correctly matched history, another received permuted outcomes, and a third received the same information without links to specific contexts. Submission order was randomized. These proposals had no descendants.

| Saving from matched history at proposal time | Topics, 99% interval | Swap P | Evidence codes, 99% interval | Swap P |
| --- | ---: | ---: | ---: | ---: |
| Against permuted history | 0.024011 [−0.017085, 0.065107] | 0.005585 | 0.041013 [0.006471, 0.075556] | 0.000061 |
| Against unlinked history | 0.004460 [−0.016672, 0.025592] | 0.366699 | 0.016274 [−0.018681, 0.051228] | 0.046509 |

The [randomized comparisons](forks/tables.md) condition the swap tests on the packets. The intervals account for variation across 12 parents and across document groups. On neither assessment did the comparison with unlinked history pass the two-sided 0.025 cutoff. The empirical sign rule also beat the matched proposals by 0.050748 and 0.090468 points, respectively. The data are compatible with a cost of misleading feedback. They give limited support for preferring matched over unlinked information during generation.

## Can the learner judge upgrades to its own lineage?

The [supervisor assessment](supervision/PROTOCOL.md) fitted each checkpoint on 720 earlier cases from 24 packets. Each path then judged nine replacement offers for its G1 parent on 88 new triples of topic groups or 54 new triples of evidence-code groups. Offers were identical at every checkpoint and shared across controls. The earlier mean performance of each test offer was observable. The test triples and packets did not supply calibration examples.

| Supervisor outcome | Topics | Evidence codes |
| --- | ---: | ---: |
| G5 saving against G1, adjusted interval | 0.0001545 [−0.0005781, 0.0008872] | −0.0011145 [−0.0048737, 0.0026446] |
| G5 decisions changed from the initial rule | 52 / 9,504 | 172 / 5,832 |
| Improved / worsened / tied among changes | 27 / 21 / 4 | 26 / 106 / 40 |
| Withdrawals at G5 | 1,096 | 664 |
| Better / worse / tied than continuing among withdrawals | 469 / 418 / 209 | 238 / 312 / 114 |
| Saving against disabling withdrawal, crossed interval | 0.0005031 [−0.0034352, 0.0057652] | −0.0018808 [−0.0110390, 0.0047180] |

The [supervisor results](supervision/tables.md) show no consistent reduction in regret. All changes originated in refusals. On the topic assessment, G5 changed 52 decisions about one offer on path 8. For evidence codes, changes occurred on paths 1 and 8. The original rule still withdrew trials. Forcing the same trials to continue isolates the last decision, with no change to who entered a trial. The [estimated effect of withdrawal](durability/tables.md) was small and uncertain on both collections.

### Exploratory analysis of unchanged decisions

The [post hoc replay](supervision/activation.md) found that even the smallest G5 cutoff for revising an acceptance or a withdrawal was 50 basis points. Among qualifying cells matched during assessment, the largest estimated gains from revising these two decisions were 3.95 and 8.46 basis points for topics and 6.55 and 3.67 for evidence codes. No such change could occur with the fitted tables. On path 8 the refusal cutoff fell from 100 to zero between G3 and G5. The resulting changes saved loss on topics and increased loss on evidence codes. Lowering a cutoff can enable action without improving selection.

## Resources and interpretation

Local Codex CLI 0.180.0-alpha.5.1 requested `gpt-6.3-astra` with `ultra`. Each slot allowed one call, 360 seconds and 8,000 reply characters. All 60 successive proposals and 180 randomized proposals were valid. The largest recorded elapsed time was 244.135 seconds. The receipts retain 960 reconnection notices and 240 HTTPS fallbacks within those calls. The serving model and monetary cost were not reported.

| Calls | Slots | Reported tokens |
| --- | ---: | ---: |
| Five generations | 60 | 947,837 |
| Matched proposals | 60 | 1,010,878 |
| Permuted proposals | 60 | 1,004,638 |
| Unlinked proposals | 60 | 1,013,324 |
| Total | 240 | 3,976,677 |

Equal allocated calls and limits yielded different realized usage. Of 3,614,499 input tokens, 1,913,856 were cached. Of 362,178 output tokens, 326,524 were reported as reasoning. The second corpus, supervisor comparisons and resampling used no additional calls.

The results support using historical associations to fit a screening rule. They do not establish an improving proposal generator or an increasingly reliable supervisor. The descendant histories that would have followed other upgrade decisions remain unobserved. The [review](REVIEW.md) identifies the limits on generalization. The [validation record](validation.md) and [replay instructions](README.md) describe what can be checked without additional model calls.
