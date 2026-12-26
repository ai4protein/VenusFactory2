# Recovery of publication evidence codes

The test set contains 212 disjoint groups of 150 papers (31,800 papers). Each group contributes 80 paired decisions, giving 16,960 decisions per policy. Methods and paths share these documents. A match means that a publication was cited with the code.

Losses and contrasts are in percentage points. Lower loss is better. Positive savings favor the aligned or paired condition. Intervals use the two marginal standard errors across document groups and paths or parents. The 12 adaptation intervals use a 5% Bonferroni family level. Each of the four generation intervals uses 99% coverage. Both use 11 degrees of freedom.

## Adaptation over five generations

| Criterion | Outcome |
| --- | ---: |
| At least 20 groups per sign in every action | Met |
| Support and all seven practical comparisons | Not met |
| Practical improvement and all three action comparisons | Not met |
| All conditions for sustained improvement | Not met |

| Initial decision | Groups with positive benefit | Groups with negative benefit |
| --- | ---: | ---: |
| Reject | 212 | 212 |
| Accept | 209 | 211 |
| Rollback | 142 | 154 |

One group can contain both signs. The alignment advantage equals loss after reassigning all three actions minus aligned loss. A positive gain since G1 or G3 means that this advantage grew.

| Loss or advantage | G0 | G1 | G2 | G3 | G4 | G5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Aligned | 3.063974 | 2.830459 | 2.803361 | 2.785795 | 2.777024 | 2.773683 |
| All actions shuffled | 3.063974 | 3.068470 | 3.069772 | 3.069797 | 3.075300 | 3.075373 |
| Refusals shuffled | 3.063974 | 3.001253 | 3.003538 | 3.003562 | 3.009065 | 3.009434 |
| Continuations shuffled | 3.063974 | 2.875319 | 2.848221 | 2.830655 | 2.821885 | 2.818249 |
| Withdrawals shuffled | 3.063974 | 2.852815 | 2.824735 | 2.807169 | 2.798398 | 2.795057 |
| Always install | 3.063974 | 2.830459 | 2.770956 | 2.792600 | 2.776214 | 2.765232 |
| Empty rule | 3.063974 | 3.063974 | 3.063974 | 3.063974 | 3.063974 | 3.063974 |
| Empirical rule | 2.694281 | 2.694281 | 2.694281 | 2.694281 | 2.694281 | 2.694281 |
| Fixed prior | 2.676297 | 2.676297 | 2.676297 | 2.676297 | 2.676297 | 2.676297 |
| Always use | 3.280366 | 3.280366 | 3.280366 | 3.280366 | 3.280366 | 3.280366 |
| Never use | 3.283903 | 3.283903 | 3.283903 | 3.283903 | 3.283903 | 3.283903 |
| Alignment advantage | 0.000000 | 0.238011 | 0.266411 | 0.284002 | 0.298275 | 0.301690 |

The first ten rows compare aligned G5 with each reference. The final two compare alignment advantages. The first seven lower bounds must exceed 0.01 and the other five must exceed zero. Sustained improvement also requires monotone loss and advantage from G1 onward.

| Reference or change | Savings | Adjusted interval | Lower bound criterion |
| --- | ---: | ---: | ---: |
| Aligned G1 | 0.056776 | [-0.012403, 0.125955] | Not met |
| Aligned G3 | 0.012112 | [-0.024747, 0.048970] | Not met |
| Empty rule | 0.290291 | [0.181422, 0.399160] | Met |
| Empirical rule | -0.079403 | [-0.153172, -0.005633] | Not met |
| Fixed prior | -0.097386 | [-0.190470, -0.004302] | Not met |
| Always install | -0.008451 | [-0.058876, 0.041973] | Not met |
| All actions shuffled | 0.301690 | [0.183932, 0.419448] | Met |
| Refusals shuffled | 0.235751 | [0.131584, 0.339918] | Met |
| Continuations shuffled | 0.044566 | [0.011982, 0.077149] | Met |
| Withdrawals shuffled | 0.021374 | [-0.002824, 0.045572] | Not met |
| Alignment gain since G1 | 0.063679 | [-0.010621, 0.137979] | Not met |
| Alignment gain since G3 | 0.017689 | [-0.029765, 0.065143] | Not met |

### Additional reassignments

G5 advantages across the 31 additional assignments use the same learners and documents.

| Reassignment | Median | Min | Max | Positive | Negative | Ties |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All actions shuffled | 0.308004 | 0.267468 | 0.341269 | 31 | 0 | 0 |
| Refusals shuffled | 0.238723 | 0.206122 | 0.267050 | 31 | 0 | 0 |
| Continuations shuffled | 0.045524 | 0.035181 | 0.056063 | 31 | 0 | 0 |
| Withdrawals shuffled | 0.027442 | 0.016387 | 0.040684 | 31 | 0 | 0 |

## Proposal generation before selection

Each of the 60 matched packages supplies one request per condition. Five packages share each parent. Failures retain the parent. The primary comparisons include all packages.

| Criterion | Outcome |
| --- | ---: |
| Sign support | Met |
| At least 48 deliveries per condition | Met |
| Four lower bounds above 0.01 | Not met |
| Both swap tests below 0.025 | Not met |
| All conditions for a one-step generation benefit | Not met |

| Condition | Loss | Delivered | Failed |
| --- | ---: | ---: | ---: |
| Paired | 2.784748 | 60 | 0 |
| Mixed | 2.825762 | 60 | 0 |
| Pooled | 2.801022 | 60 | 0 |
| Parent | 2.830459 | NA | NA |
| Empirical rule | 2.694281 | NA | NA |

The complete-package sensitivity includes 60 packages. The two randomized comparisons use 65,535 within-package swaps with a plus-one correction.

| Paired vs | Savings | Adjusted interval | Swap p | Complete packages only |
| --- | ---: | ---: | ---: | ---: |
| Mixed | 0.041013 | [0.006471, 0.075556] | 0.000061 | 0.041013 |
| Pooled | 0.016274 | [-0.018681, 0.051228] | 0.046509 | 0.016274 |
| Parent | 0.045710 | [-0.003077, 0.094498] | NA | 0.045710 |
| Empirical rule | -0.090468 | [-0.133110, -0.047825] | NA | -0.090468 |

Signed contributions partition the savings by the original decision. The final columns show the range of point estimates after excluding each of the twelve parents in turn.

| Paired vs | Refusal | Continuation | Withdrawal | Min | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mixed | 0.034744 | 0.003125 | 0.003145 | 0.036766 | 0.045626 |
| Pooled | 0.014790 | 0.001209 | 0.000275 | 0.010142 | 0.021071 |
| Parent | 0.067615 | -0.008495 | -0.013409 | 0.038813 | 0.051072 |
| Empirical rule | -0.053233 | -0.020656 | -0.016578 | -0.093798 | -0.087864 |

## Source-specific descriptions

The source tables describe the same fitted models. Small sources may contribute few groups. The source comparisons carry no separate inferential decision. NA indicates no applicable estimate.

| Source | Groups | Papers | Loss G1 | Loss G3 | Loss G5 | Advantage G1 | Advantage G3 | Advantage G5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MOUSE | 61 | 9150 | 2.550120 | 2.497182 | 2.484546 | 0.278518 | 0.338371 | 0.358094 |
| HUMAN | 68 | 10200 | 2.933211 | 2.879519 | 2.863588 | 0.262331 | 0.314874 | 0.337240 |
| YEAST | 21 | 3150 | 2.897321 | 2.875248 | 2.859871 | 0.223462 | 0.258185 | 0.281250 |
| ARATH | 19 | 2850 | 3.545504 | 3.518092 | 3.509320 | 0.120888 | 0.130208 | 0.141721 |
| DROME | 34 | 5100 | 2.596661 | 2.556219 | 2.548560 | 0.192862 | 0.240809 | 0.253064 |
| CAEEL | 9 | 1350 | 3.171875 | 3.146412 | 3.150463 | 0.231481 | 0.230324 | 0.219907 |

| Source | G5 vs fixed prior | G5 vs empirical | Paired vs mixed | Paired vs pooled |
| --- | ---: | ---: | ---: | ---: |
| MOUSE | -0.109546 | -0.102374 | 0.050017 | 0.020406 |
| HUMAN | -0.097963 | -0.074066 | 0.044470 | 0.017754 |
| YEAST | 0.009177 | -0.032490 | 0.023512 | 0.008631 |
| ARATH | -0.101425 | -0.061952 | 0.034485 | 0.017708 |
| DROME | -0.094516 | -0.083487 | 0.032077 | 0.012592 |
| CAEEL | -0.261574 | -0.094907 | 0.042245 | 0.005787 |

### Pooled contrasts after omitting each source

Each source heading identifies the omitted test groups. The remaining groups receive equal weight. Training, prior estimation, adaptation, proposals and selection remain fixed.

| Contrast | Full | MOUSE | HUMAN | YEAST | ARATH | DROME | CAEEL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Adaptation / Aligned G1 | 0.056776 | 0.053222 | 0.050709 | 0.058901 | 0.058803 | 0.058433 | 0.058344 |
| Adaptation / Aligned G3 | 0.012112 | 0.011900 | 0.010308 | 0.011753 | 0.012441 | 0.012962 | 0.012828 |
| Adaptation / Empty rule | 0.290291 | 0.267212 | 0.280056 | 0.292730 | 0.303271 | 0.302698 | 0.289204 |
| Adaptation / Empirical rule | -0.079403 | -0.070123 | -0.081923 | -0.084560 | -0.081120 | -0.078622 | -0.078715 |
| Adaptation / Fixed prior | -0.097386 | -0.092474 | -0.097114 | -0.109102 | -0.096988 | -0.097934 | -0.090107 |
| Adaptation / Always install | -0.008451 | -0.008933 | -0.009512 | -0.009353 | -0.007772 | -0.007315 | -0.008133 |
| Adaptation / All actions shuffled | 0.301690 | 0.278905 | 0.284903 | 0.303938 | 0.317438 | 0.310978 | 0.305316 |
| Adaptation / Refusals shuffled | 0.235751 | 0.220302 | 0.219003 | 0.238765 | 0.251052 | 0.239613 | 0.238352 |
| Adaptation / Continuations shuffled | 0.044566 | 0.037286 | 0.046513 | 0.043194 | 0.045013 | 0.048221 | 0.046259 |
| Adaptation / Withdrawals shuffled | 0.021374 | 0.021316 | 0.019387 | 0.021979 | 0.021373 | 0.023145 | 0.020705 |
| Adaptation / Alignment gain since G1 | 0.063679 | 0.057257 | 0.058377 | 0.064327 | 0.067897 | 0.064343 | 0.067016 |
| Adaptation / Alignment gain since G3 | 0.017689 | 0.016867 | 0.015480 | 0.017098 | 0.018297 | 0.018727 | 0.018935 |
| Generation / Mixed | 0.041013 | 0.037376 | 0.039381 | 0.042937 | 0.041656 | 0.042720 | 0.040959 |
| Generation / Pooled | 0.016274 | 0.014604 | 0.015574 | 0.017114 | 0.016132 | 0.016977 | 0.016739 |
| Generation / Parent | 0.045710 | 0.042688 | 0.039931 | 0.049815 | 0.047323 | 0.045371 | 0.046962 |
| Generation / Empirical rule | -0.090468 | -0.080657 | -0.092701 | -0.093646 | -0.092600 | -0.091684 | -0.090096 |

Both experiments reuse the proposal streams from the topic study. Cross-task claims require the corresponding criteria in each corpus. These tables concern the evidence-code corpus alone.
