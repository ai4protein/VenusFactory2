# Learning and selection across five generations

**The fifth generation recovered more citations than the first in both years. The study did not establish that the ability to improve continued to grow.** Later proposals also outperformed initial proposals when all submissions were scored. The incremental contribution of action-specific error feedback remained uncertain. Retaining previously refused offers contributed the largest net saving in supervision. No earlier retention was reversed in the G1 to G5 comparison.

Seven of 42 adjusted contrasts passed in 2021 and fourteen in 2020. Both years missed the [joint criteria](PROTOCOL.md#decision-criteria). Two development conditions also failed. Only three paths experienced a change in inheritance followed by a distinct proposal, and one condition delivered fewer valid programs than required. The [complete register](summary.json) retains every comparison and failed requirement.

## Independent citation recovery

After excluding earlier records and cross-year matches, the [sampling procedure](acquisition/PROTOCOL.md) retained 492 of 600 reviews from 2021 and 450 of 600 from 2020. The corresponding candidate sets contained 35,966 and 32,999 papers. Each group had six queries and nine pools shared by the queries. Twelve paths evaluated the same groups. The resulting observations are paired.

| Mean credit (%) | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|
| 2021 adaptive | 41.22272 | 41.32909 | 41.35178 | 41.38155 | 41.39990 |
| 2021 blind | 41.22272 | 41.34118 | 41.36998 | 41.37873 | 41.38070 |
| 2021 mixed | 41.22272 | 41.25637 | 41.29088 | 41.36052 | 41.39024 |
| 2021 fixed supervisor | 41.22272 | 41.32909 | 41.35178 | 41.38257 | 41.39397 |
| 2020 adaptive | 42.04293 | 42.16791 | 42.18262 | 42.21080 | 42.23302 |
| 2020 blind | 42.04293 | 42.17160 | 42.20988 | 42.21605 | 42.21667 |
| 2020 mixed | 42.04293 | 42.08220 | 42.11645 | 42.17335 | 42.20221 |
| 2020 fixed supervisor | 42.04293 | 42.16791 | 42.18262 | 42.20510 | 42.22284 |

The mean increased across all five checkpoints in all four conditions. On every path, adaptive G5 earned more credit than G1 in both years. Much of the increase came in the first update. Only the G1 to G2 change in 2020 cleared the adjusted lower bound among the eight adjacent adaptive credit comparisons. The apparent downturn at G3 in earlier work did not recur in these mean scores. Neither year established a gain from G3 to G5.

The primary contrast tables report differences in percentage points with paired crossed bootstrap limits. The primary family allocates 0.05 across [84 comparisons](tables/contrasts.csv). Higher values favor the later or adaptive procedure. Each ranking contrast averages 12 paths and either 82 or 75 groups. Uncertainty is conditional on the study design and the submitted programs.

| Paired contrast | 2021 | 2020 |
|---|---:|---:|
| Adaptive G5 minus G1 | 0.177176 [0.034066, 0.351903] | 0.190096 [0.023392, 0.377211] |
| Adaptive G5 minus G3 | 0.048120 [−0.039291, 0.164407] | 0.050407 [−0.048517, 0.187640] |
| G5 minus blind G5 | 0.019196 [−0.074123, 0.133808] | 0.016358 [−0.093519, 0.161067] |
| G5 minus mixed G5 | 0.009657 [−0.093943, 0.106845] | 0.030815 [−0.075107, 0.138016] |
| G5 minus fixed supervisor G5 | 0.005928 [−0.043998, 0.060088] | 0.010185 [−0.045106, 0.092682] |
| G5 minus historical leader | 1.000169 [0.484740, 1.579600] | 0.818210 [0.257269, 1.426986] |
| G5 minus query-specific greedy choice | 0.055047 [−0.235192, 0.317259] | 0.073765 [−0.161067, 0.333907] |
| G5 minus G5 without both error signals | −0.009033 [−0.061782, 0.017220] | −0.012346 [−0.071297, 0.023942] |
| Change in the value of error memory from G1 to G5 | −0.007382 [−0.075854, 0.049833] | 0.004290 [−0.066867, 0.066286] |
| G5 minus G5 without within-query withdrawal | −0.008187 [−0.084487, 0.068275] | 0.015741 [−0.055776, 0.091623] |

The historical leader, column 7 in the [reference scores](tables/references.csv), combines BM25 and character trigram similarity under the [specified column order](../../../scripts/evidence_lab/lineage_corpus_check.py). It also had the highest retrospective mean of all 16 fixed methods in both years, at 40.39973% and 41.41481%. Any constant mixture has a mean bounded by the best column. Adaptive G5 exceeded this bound, but the comparison with a simple rule using earlier pools in the same query and the current first pool remained inconclusive. A strategy can respond to its inputs without improving how it uses prior errors.

Disabling both action-specific memories increased mean G5 credit slightly in each year. Neither difference was resolved. The incremental value of these signals did not increase consistently. The blind and mixed comparisons separately tested whether providing the model with a correctly labeled error table improved the resulting procedures. The intervals include zero for both comparisons.

### Did the proposals themselves improve?

| Paired contrast | 2021 | 2020 |
|---|---:|---:|
| Offered G5 minus offered G1 | 0.178870 [0.002831, 0.360158] | 0.208923 [0.050448, 0.385328] |
| Offered G5 minus offered G3 | 0.033638 [−0.064704, 0.143590] | 0.026395 [−0.078616, 0.158901] |
| Offered G5 minus blind G5 offers | 0.017502 [−0.065331, 0.116467] | 0.017593 [−0.066932, 0.107540] |
| Offered G5 minus mixed G5 offers | −0.003568 [−0.116298, 0.094790] | 0.031417 [−0.066184, 0.139423] |
| Offered G5 minus fixed G5 offers | −0.002258 [−0.042022, 0.047910] | 0.000617 [−0.047178, 0.057937] |
| G5 minus G1 generator in identical G1 states | 0.144529 [−0.007483, 0.310281] | 0.202000 [0.012268, 0.429582] |

The [submitted offers](tables/trajectories.csv) improved on the first generation even when scored without preferential retention. Failed deliveries were represented by their parents. The advantage did not extend to the three other G5 conditions. When the generator alone saw identical G1 histories, G5 proposed a different distribution on 16,376 of 17,712 occasions in 2021 and 14,988 of 16,200 in 2020. Both point estimates were positive. Only the 2020 interval excluded zero.

Within the adaptive programs' own trajectories, distinct proposals relative to the current incumbent fell from 14,645 to 9,613 in 2021 and from 13,570 to 8,319 in 2020. The counts of [terminal disagreements](tables/inner_actions.csv) also fell, from 3,512 to 1,657 and from 2,998 to 1,393. Repeating an incumbent gives a terminal difference of zero by construction. A lower count of disagreements alone cannot establish more accurate decisions. In the retention branch, terminal errors fell from 2,160 to 1,371 and from 1,850 to 1,170. Yet the contribution from that branch to mean regret per scored period rose from 0.431 to 0.605 and from 0.416 to 0.579 percentage points.

## Selection of upgrades on the same offers

There were 13 sets of six groups in 2021 and 12 in 2020. Four and three remaining groups contributed to ranking only. Within each path, all supervisors saw the same 176 offers after excluding the judging path's 16 offers. The bank therefore varied across judging paths. It retained repeated offers and zero-gain failures. In both years the original fixed gate had [opportunities for both beneficial and harmful changes](tables/support.csv) after each of the three actions. This satisfies the support requirement for the common-offer test. It does not establish that enough development paths inherited different programs.

| Mean regret per period (percentage points) | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|
| 2021 | 0.106987 | 0.106987 | 0.103235 | 0.100622 | 0.100165 |
| 2020 | 0.110236 | 0.110236 | 0.103117 | 0.096901 | 0.095790 |

G1 and G2 used the same supervisor within each path. G5 reduced regret relative to the original fixed gate in both years. Its reduction relative to G1 cleared the adjusted lower bound in 2020 alone. Only the G3 to G4 change in 2020 passed among all adjacent changes in supervision. The common bank measures choices over already available offers. It holds the subsequent history fixed.

| Paired contrast | 2021 | 2020 |
|---|---:|---:|
| Savings from G1 to G5 | 0.006821 [−0.000223, 0.015245] | 0.014446 [0.000302, 0.029399] |
| G5 versus fixed gate | 0.008397 [0.000279, 0.017889] | 0.017293 [0.001579, 0.034563] |
| G5 versus blind G5 | 0.006536 [−0.000336, 0.013846] | 0.013505 [0.000365, 0.027417] |
| G5 versus mixed G5 | 0.006305 [−0.000739, 0.014061] | 0.013788 [0.000066, 0.028015] |
| G5 versus accepting every offer | −0.019378 [−0.048490, 0.003680] | −0.025551 [−0.058972, 0.003578] |
| G5 versus retaining every admitted trial | −0.003318 [−0.009996, 0.003416] | −0.004645 [−0.017801, 0.007587] |
| G5 versus refusing every offer | 0.035691 [−0.019957, 0.088925] | 0.052247 [−0.018883, 0.109462] |

Accepting every offer had lower mean regret than G5 in both years, including all [six assignments of the three periods](tables/order.csv). The main-order intervals for these differences include zero. Unconditional acceptance and forcing continuation of admitted trials differ because the latter preserves each G5 refusal.

### Which decisions accounted for the change?

The [paired action table](tables/transitions.csv) decomposes the change in regret between G1 and G5. Each contribution averages over the entire set of opportunities in that year, including unchanged actions. The counts refer to judgments of offers, with repeated evaluations by different paths.

| Original → G5 | 2021 decisions | 2021 contribution | 2020 decisions | 2020 contribution |
|---|---:|---:|---:|---:|
| Refuse → retain | 1,382 | +0.010840 | 1,522 | +0.014446 |
| Refuse → withdraw | 1,150 | −0.004772 | 927 | −0.003055 |
| Withdraw → retain | 1,548 | +0.000753 | 1,146 | +0.003056 |

Reconsidering refusals accounted for most of the saving. Starting a trial and then withdrawing it could still be expensive. Of 1,150 changes from refusal to withdrawal in 2021, 928 increased regret and 94 reduced it. In 2020, 659 of 927 increased regret and 147 reduced it. Both actions use the original incumbent in the last period, so a terminal-only measure would assign zero gain to every such change.

G5 retained **all 10,328 and 9,239** offers retained by G1 in the two years, including 3,426 and 2,644 with a negative terminal gain. G5 therefore never reversed a G1 decision to continue when withdrawal would have gained credit in the final period. A final loss need not imply a loss over both periods relative to refusal. The comparison with the original fixed gate differs. Only one of the twelve G5 supervisors changed any fixed retention in each year, compared with twelve that changed a refusal and ten that changed a withdrawal.

Compared with continuing the same admitted trials, G5 withdrawals avoided a terminal loss 1,136 times in 2021 and 966 times in 2020, forfeited a terminal gain 1,815 and 1,433 times, and tied 300 and 228 times. Comparing G5 with G1, some former withdrawals became successful retentions, but others caused harm. Overall savings and the ability to identify the right trials for withdrawal are distinct outcomes.

### Terminal errors by decision

| Assessment | Refusals with a positive final gain | Retentions with a negative final gain | Withdrawals with a positive final gain |
|---|---:|---:|---:|
| 2021 G1 | 5,448 / 13,479 (40.42%) | 3,426 / 10,328 (33.17%) | 1,876 / 3,649 (51.41%) |
| 2021 G5 | 4,111 / 10,947 (37.55%) | 4,570 / 13,258 (34.47%) | 1,815 / 3,251 (55.83%) |
| 2020 G1 | 5,599 / 13,259 (42.23%) | 2,644 / 9,239 (28.62%) | 1,497 / 2,846 (52.60%) |
| 2020 G5 | 4,098 / 10,810 (37.91%) | 3,357 / 11,907 (28.19%) | 1,433 / 2,627 (54.55%) |

Each denominator includes all decisions of that type, including terminal ties. The proportion of refusals with a positive terminal gain decreased. The number of harmful withdrawals also decreased, but these accounted for a larger fraction of the withdrawals that remained. Changes in the accepted population complicate a comparison of percentages. The [transitions](tables/transitions.csv) show which individual decisions changed. These error counts use the sign of terminal gain alone. They cannot rank policies by cumulative cost.

The median admission coefficient fell from −5 to −67.5 across the twelve paths and the median continuation threshold fell from 8 to −22.5. All twelve final gates assigned equal weight to the first two batches. In the realized bank, retaining an offer gave a positive total trial and final gain in 1,259 of 2,496 donor cases in 2021 and 1,253 of 2,304 in 2020, compared with 861 and 702 losses. These counts precede replication across judges. A more permissive rule could benefit from the composition of this bank. The observation does not show that the model learned to recognize the profitable cases.

### Withdrawal selection at a common trial rate

The [secondary analysis](targeting.json) imposed the same admission rule on every judge. For each rule it admitted 13,222 trials in 2021 and 11,407 in 2020 across the twelve judging paths. The saving in percentage points per period uses all 176 opportunities in each path and set, including offers that never entered a trial. G5 withdrew 1,845 and 1,526 of those trials, down from 3,219 and 2,549 at G1. The comparison preserves each rule's withdrawal frequency within strata defined before observing trial and final outcomes. Selection measures savings over the expected value of reassigning the same number of withdrawals within each stratum.

| Paired contrast | 2021 | 2020 |
|---|---:|---:|
| G5 selection value | −0.000597 [−0.003470, 0.001900] | −0.000819 [−0.003622, 0.001848] |
| G5 minus G1 selection value | −0.000494 [−0.002597, 0.001525] | 0.001455 [−0.000640, 0.004665] |
| G5 minus blind G5 | −0.000573 [−0.002711, 0.001485] | 0.001347 [−0.000697, 0.004506] |
| G5 minus mixed G5 | −0.000570 [−0.002892, 0.001501] | 0.001350 [−0.000768, 0.004562] |
| G5 minus fixed supervisor | −0.000563 [−0.002582, 0.001539] | 0.001100 [−0.001087, 0.004319] |

The intervals account for a separate family of ten comparisons. All ten opportunity checks passed. None of the adjusted lower limits was positive. The estimates do not distinguish improved targeting from changes in withdrawal frequency. They also do not establish equivalent performance.

## Development

The four conditions shared their starting proposal in all 12 paths. They received 60 proposal slots each. The local Codex client requested gpt-6.3-astra with ultra effort and a configured timeout of 360 seconds. Across 159 distinct requests, 149 programs were valid and ten requests timed out. Three timeouts affected two conditions each. Seven affected one condition each. Together they accounted for 13 of the 240 logical slots. Each of those 13 retained its parent. The numbers of requests used once, twice and four times were 102, 45 and 12. No replacement was drawn.

| Feedback and supervision | G1 valid | G2 | G3 | G4 | G5 | Known tokens with shared usage |
|---|---:|---:|---:|---:|---:|---:|
| Adaptive | 12 | 11 | 12 | 12 | 10 | 1,128,812 |
| Blind | 12 | 12 | 11 | 12 | 12 | 1,086,746 |
| Mixed | 12 | 12 | 10 | 11 | 9 | 1,093,503 |
| Fixed | 12 | 11 | 12 | 12 | 10 | 1,130,697 |

Counting each [physical call](tables/calls.csv) once gives **2,960,651 known tokens**. Of 2,286,896 input tokens, 1,166,592 were cached. Of 673,755 output tokens, 642,383 were recorded as reasoning tokens. Usage for all ten timeouts and provider-reported cost and model identity for all calls were unavailable. Each condition had the same slot and time limits. Realized token use and valid deliveries differed. Mixed G5 fell below the required ten valid deliveries.

### When did decisions change later proposals?

The adaptive and fixed conditions used identical prompts up to and including G4. Both inherited an updated supervisory rule on eleven paths at G3. In the fixed condition the new rule remained a shadow rule. The difference in authority first changed decisions at G4. Only paths **1, 4 and 6** subsequently had different retained components, different prompts and different G5 offers. This fell short of the specified eight paths.

| Adaptive generation | Search retained | Refused | Withdrawn | Failed | Supervisor retained | Refused | Withdrawn | Failed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G2 | 9 | 0 | 2 | 1 | 0 | 11 | 0 | 1 |
| G3 | 3 | 5 | 4 | 0 | 11 | 1 | 0 | 0 |
| G4 | 8 | 1 | 3 | 0 | 9 | 2 | 1 | 0 |
| G5 | 6 | 0 | 4 | 2 | 6 | 4 | 0 | 2 |

The [paired development replay](tables/development.csv) applied the original fixed gate to the adaptive condition's own offers. Across the 48 post-initialization opportunities, the acting gate changed seven ranking decisions, four from refusal to retention and three from refusal to withdrawal. It changed three supervisory decisions, all from refusal to retention. For ranking upgrades, the average two-period saving was +0.001432 percentage points and the average final-period saving was −0.000926. The corresponding figures for supervisory upgrades were +0.000290 and −0.000142. These are comparisons at the same visit. They condition on the actual offers, including offers that the fixed condition would not have generated.

### Why did new parameters often leave decisions unchanged?

The [post hoc reachability check](reachability/README.md) examined G2–G4, the generations able to affect a later prompt after initialization. In all 35 valid ranking upgrades a different permissible gate could change which ranking procedure was retained. A gate actually proposed earlier along the same path could change inheritance on only four. At G3 all 12 ranking choices admitted an alternative, but no earlier gate on those paths changed a single choice. Supervisor proposals were more constrained. In 11 of 35 valid cases every permissible gate gave the same action. These results separate limited exploration from decisions on which the gate family allows no variation.

The exploratory [one-step development replay](repair/README.md) tested whether explicitly reducing past errors would improve later decisions on the same recorded offers. The correction could select a different gate only when historical payoff improved and no completed historical example became worse. It changed eight rules at G4. Only three actions changed. One benefited and two caused harm. The mean change in two-period payoff relative to the recorded rule was **−0.008927** percentage points. At G5 five rules changed and one action improved, for **+0.000723** points. Rotating the final outcomes among training examples gave −0.007538 and +0.002170 points respectively. Neither comparison supports a consistent benefit from preserving the outcome pairing.

On G4 path 1, for example, the new admission threshold changed from −45 to 13 while the other two coefficients stayed at 50 and −15. The mean saving on earlier upgrades was +0.015104 points. The new gate then refused an offer that actually gained 0.095139 points in the trial and 0.042361 in the final period. The resulting loss was 0.068750 points per period. This [recorded counterfactual](repair/tables/choices.csv) illustrates how a correction that improves the historical average can fail on the next offer. Only the original decision contributed to the next prompt.

[Study guide](README.md) · [Interpretation](REVIEW.md) · [Audit record](validation.md)
