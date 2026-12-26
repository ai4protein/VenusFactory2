# The value of withdrawing a trial rule declined across checkpoints

The [frozen rules](PROTOCOL.md) faced the same 18 historical substitutions on 26 new literature topics. Mean two-period loss in the record arm rose at every step from G1 through G5. The positive net value of withdrawal at G1 was almost absent by G5. The 26 topics supply new judgments, while the paths and the rule changes come from previous work.

## Observations

The [inventory](inventory.json) covers 15,161 papers in 234 disjoint pools. Nine pools share each query. Of 26 topics, 20 had at least one favorable rule change under graded credit and 17 had at least one unfavorable change. The strict counts were 18 and 13. The 18 slots represented 17 distinct substitutions. The repeated pair occurred at G2 and G3 on the fifth historical path. Every slot entered the results, including zero gains.

The trial period and the terminal period each contribute half the loss. Values are in percentage points. Lower values indicate better decisions. The original policy always chose a trial and continued only if the average signal was positive. No model received the TREC outcomes.

| Arm | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Recorded history | 0.106453 | 0.106639 | 0.115557 | 0.116092 | 0.116753 | 0.121673 |
| Current-rule replay | 0.106453 | 0.106639 | 0.111687 | 0.119401 | 0.121248 | 0.122260 |
| Permuted outcomes | 0.106453 | 0.106639 | 0.117872 | 0.122193 | 0.122301 | 0.122271 |
| State alone | 0.106453 | 0.106639 | 0.106639 | 0.106746 | 0.106746 | 0.106453 |
| Empirical | 0.106453 | 0.106453 | 0.119523 | 0.123303 | 0.122911 | 0.122911 |

Always retaining the parent scored 0.102194 and always replacing it scored 0.122073. The terminal period alone gave 0.091205 at G1 and 0.121274 at G5 in the record arm. Because every record policy tried the challenger, all incurred the same first-period cost. The change in total loss therefore came entirely from the second decision.

## Four prespecified comparisons

The first two contrasts subtract record loss from control loss. The last two subtract the control's change in improvement rate from that in record. The [results](results.json) contain all path-by-topic estimates. Each interval uses the two marginal sources of variation with a t critical value of 3.8100, controlling the four comparisons together at approximately 95%.

| Contrast | Gain (pp) | Adjusted interval | 17 distinct changes | Range deleting one proposal |
|---|---:|---:|---:|---:|
| G5 vs replay | +0.000586 | −0.007530 to +0.008703 | +0.000817 | +0.000305 to +0.001076 |
| G5 vs state | −0.015220 | −0.070008 to +0.039567 | −0.013677 | −0.017010 to −0.010463 |
| Acceleration vs replay | −0.006032 | −0.041603 to +0.029540 | −0.005523 | −0.007719 to −0.001399 |
| Acceleration vs state | +0.003472 | −0.030167 to +0.037110 | +0.004042 | +0.002852 to +0.004683 |

Neither the joint G5 criterion nor the acceleration criterion was met. The increase in loss slowed over the two equal windows. Under strict credit, G5 loss was 0.096889 for record, 0.096058 for replay and 0.079298 for state. All four strict intervals included zero.

## When withdrawal helped

At G5 the record arm tried every candidate. Across six paths, 26 topics, six assignments and 18 slots there were 16,848 repeated opportunities. Trial use incurred a loss in 2,436. The agent continued a harmful change in 1,498 and withdrew a beneficial one in 916. Of 9,484 withdrawals, 938 avoided a terminal loss, 916 forfeited a gain and 7,630 had zero terminal difference. The three counts describe repeated decisions, with no assumption of independent trials.

The value of withdrawal relative to continuing every trial fell from 0.015434 points at G1 to 0.000399 at G5. Only one of six paths had positive value at G5. Eight topics showed a benefit, fourteen showed harm and four tied. Deleting one path gave −0.001882 to +0.001411 points. Deleting one topic gave −0.003073 to +0.002073. Strict credit gave a larger G5 benefit of 0.005868, with both deletion ranges above zero. The magnitude and stability depended on the rating definition.

## A separate test of early rejection

The [calibration analysis](gate.md) was specified after the absence of early rejections became visible in development. It used up to five recorded outcomes per path. The G5 fit used the completed fifth round, which was unavailable to the proposer before that round. The fitted thresholds were 2, −10,001, 35, 106, −10,001 and 106 basis points. A fixed threshold of zero starts a trial only when the first signal is positive. Each comparison leaves the learned second decision unchanged.

| G5 policy | Trials | B-period harms avoided | Missed B gains | Graded loss | Strict loss |
|---|---:|---:|---:|---:|---:|
| Recorded threshold | 16,848 | 0 | 0 | 0.121673 | 0.096889 |
| History-fitted threshold | 6,376 | 1,359 | 1,222 | 0.105644 | 0.074340 |
| Fixed zero threshold | 2,256 | 1,650 | 1,488 | 0.095869 | 0.058110 |

The counts use graded judgments. Avoided trial harms are the differences in the `trial_harm` counts relative to trial of every proposal. In the same order the avoided loss contributions were 0, 0.035230 and 0.045648 points, before charging missed opportunities and terminal errors. Under strict credit the corresponding contributions were 0, 0.031531 and 0.045746. The [calibration archive](gate.json) preserves both sets of counts and costs.

The fitted threshold gained 0.016029 points over the recorded policy but lost 0.009775 against zero. The latter difference remained unfavorable on deleting any one path or topic. The fixed-zero comparison is useful as a benchmark for a new study. This extra fit neither changes the learned paths nor identifies the causal effect of a different initial policy on later proposals. All changes remained offline.

[Source inventory](sources.md) · [Procedure](PROTOCOL.md) · [Reproduction](../decision-memory/README.md) · [Decision memory](../decision-memory/results.md)
