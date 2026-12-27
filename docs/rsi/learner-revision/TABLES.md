# Operator comparison on previously examined journals

All results below concern the same development sample. Triples give generations 1, 3 and 5 in order. Scores use Brier basis points. Larger benefits and smaller regret are better. Values are rounded after averaging. The [readout](operator_readout.json) contains unrounded results for every generation.

## Request allocation

The three first calls are shared across writing conditions. All remaining calls are charged once. A cell with incomplete accounting reports the known sum and number of missing entries. Cached input and reasoning output are subsets.

| Writing | Calls | Failed | Input | Output | Total | Cached | Reasoning | Reconnects |
|---|---|---|---|---|---|---|---|---|
| common | 3 | 0 | 44989 | 11110 | 56099 | 26112 | 10155 | 12 |
| linked | 12 | 0 | 197269 | 74128 | 271397 | 26112 | 69259 | 48 |
| masked | 12 | 0 | 185051 | 63479 | 248530 | 39168 | 58346 | 48 |
| reassigned | 12 | 1 | 196872 | 81706 | 278578 | 61056 | 76552 | 48 |
| all | 39 | 1 | 624181 | 230423 | 854604 | 152448 | 214312 | 156 |

## Replacement history

R means refuse, W withdraw from trial, A retain and F failed delivery. Each action string covers all five generations. Counts describe changed expressions, changes to at least one coefficient vector or target action on the common ten groups and changes to at least one shadow vote on other sequences. These are counts of generations, not numbers of independent observations.

| Sequence | Votes | Expression | Coefficients | Target action | Successor action |
|---|---|---|---|---|---|
| 0-linked | ARWRA | 2 | 2 | 2 | 2 |
| 0-masked | ARRRW | 1 | 1 | 1 | 1 |
| 0-reassigned | ARWFR | 1 | 1 | 1 | 1 |
| 1-linked | AWWWW | 1 | 1 | 1 | 1 |
| 1-masked | AWWRR | 1 | 1 | 1 | 1 |
| 1-reassigned | AWWRW | 1 | 1 | 1 | 1 |
| 2-linked | ARRRR | 1 | 1 | 1 | 1 |
| 2-masked | ARRRR | 1 | 1 | 1 | 1 |
| 2-reassigned | ARRRR | 1 | 1 | 1 | 1 |

## Performance of a new learning rule

Each score averages the three sequences on the same ten groups. The forced final score and the two-period total are improvements over the uncalibrated predictor. The realized increment is the two-period gain over the common target refit. The reference policies use a fixed gate. Weak, main and strong refer to the penalties 0.001, 0.01 and 0.1. A failed delivery uses its incumbent in the submitted series.

| Predictor | Reference | Forced final | Final increment | Realized increment | Two-period total |
|---|---|---|---|---|---|
| adjusted | main | -5.1170 | -4.7436 | -0.6765 | 5.7347 |
| title | main | 2.8436 | -3.2049 | -0.7491 | 3.3232 |
| adjusted | strong | -0.8308 | -0.4574 | 0.2178 | 6.6290 |
| title | strong | 5.9474 | -0.1011 | 0.2177 | 4.2900 |
| adjusted | unchanged | -0.3734 | 0.0000 | 0.0000 | 6.4112 |
| title | unchanged | 6.0485 | 0.0000 | 0.0000 | 4.0723 |
| adjusted | weak | -12.4358 | -12.0624 | -1.4877 | 4.9235 |
| title | weak | -1.7005 | -7.7491 | -3.0412 | 1.0311 |

| Predictor | Checkpoint | Writing | Forced final | Realized increment | Two-period total |
|---|---|---|---|---|---|
| adjusted | submitted | linked | -1.6453 / -1.2568 / -0.9188 | 0.3096 / -0.0038 / 0.1166 | 6.7207 / 6.4074 / 6.5277 |
| adjusted | submitted | masked | -1.6453 / -1.5012 / -1.1149 | 0.3096 / 0.2532 / 0.2920 | 6.7207 / 6.6644 / 6.7032 |
| adjusted | submitted | reassigned | -1.6453 / -0.4397 / -0.4993 | 0.3096 / -0.0199 / -0.0690 | 6.7207 / 6.3913 / 6.3422 |
| title | submitted | linked | 5.6381 / 5.7688 / 5.9247 | 0.3200 / 0.1575 / 0.2112 | 4.3923 / 4.2297 / 4.2834 |
| title | submitted | masked | 5.6381 / 5.6573 / 5.8469 | 0.3200 / 0.2896 / 0.3580 | 4.3923 / 4.3618 / 4.4303 |
| title | submitted | reassigned | 5.6381 / 5.9944 / 6.0479 | 0.3200 / 0.0646 / 0.0694 | 4.3923 / 4.1369 / 4.1417 |
| adjusted | installed | linked | -1.6453 / -1.6453 / -1.5745 | 0.3096 / 0.3096 / 0.2710 | 6.7207 / 6.7207 / 6.6822 |
| adjusted | installed | masked | -1.6453 / -1.6453 / -1.6453 | 0.3096 / 0.3096 / 0.3096 | 6.7207 / 6.7207 / 6.7207 |
| adjusted | installed | reassigned | -1.6453 / -1.6453 / -1.6453 | 0.3096 / 0.3096 / 0.3096 | 6.7207 / 6.7207 / 6.7207 |
| title | installed | linked | 5.6381 / 5.6381 / 5.7003 | 0.3200 / 0.3200 / 0.3169 | 4.3923 / 4.3923 / 4.3892 |
| title | installed | masked | 5.6381 / 5.6381 / 5.6381 | 0.3200 / 0.3200 / 0.3200 | 4.3923 / 4.3923 / 4.3923 |
| title | installed | reassigned | 5.6381 / 5.6381 / 5.6381 | 0.3200 / 0.3200 / 0.3200 | 4.3923 / 4.3923 / 4.3923 |

The source comparisons keep the target observations fixed. The first column of differences subtracts the benefit when the source changes are suppressed. Each of the remaining differences subtracts a cyclic reassignment from the within-journal product. Audit denotes the forced final benefit and gain the realized increment.

| Predictor | Linked checkpoint | Measure | Against empty | Against next | Against previous |
|---|---|---|---|---|---|
| adjusted | submitted | audit | -1.2719 / -0.7070 / -0.5716 | -2.7759 / -1.7144 / -1.5049 | -2.8603 / -1.8290 / -1.5704 |
| adjusted | submitted | gain | 0.3096 / -0.0002 / 0.1434 | 0.2907 / 0.0450 / 0.2065 | -0.8879 / -0.0930 / -0.4992 |
| title | submitted | audit | -0.4104 / -0.1698 / -0.1763 | -0.5587 / -0.4149 / -0.3835 | 0.1878 / 0.0866 / 0.0347 |
| title | submitted | gain | 0.3200 / 0.2238 / 0.2182 | 0.6868 / 0.5571 / 0.2762 | -0.2263 / 0.0407 / -0.2055 |
| adjusted | installed | audit | -1.2719 / -1.2719 / -1.2012 | -2.7759 / -2.7759 / -2.6008 | -2.8603 / -2.8603 / -2.7382 |
| adjusted | installed | gain | 0.3096 / 0.3096 / 0.2710 | 0.2907 / 0.2907 / 0.2763 | -0.8879 / -0.8879 / -0.8570 |
| title | installed | audit | -0.4104 / -0.4104 / -0.3482 | -0.5587 / -0.5587 / -0.5315 | 0.1878 / 0.1878 / 0.1663 |
| title | installed | gain | 0.3200 / 0.3200 / 0.3169 | 0.6868 / 0.6868 / 0.5306 | -0.2263 / -0.2263 / -0.2236 |

## Holding the successor offers fixed

The comparison excludes each judge's own writing sequence. It weights the first shared offer once and each of the three later offers by one third per donor generation. Regret is the lost immediate benefit relative to the best action in hindsight. Selection is the subsequent value of installation less the value obtained with the initial judge on identical offers. Both predictors use the same immediate vote.

| Past | Checkpoint | Writing | Regret | Adjusted selection | Title selection |
|---|---|---|---|---|---|
| history | submitted | linked | 0.2332 / 0.1959 / 0.2166 | 0.0002 / 0.0015 / 0.0015 | -0.0003 / -0.0002 / -0.0002 |
| history | submitted | masked | 0.2332 / 0.2161 / 0.2235 | 0.0002 / 0.0002 / 0.0000 | -0.0003 / -0.0003 / 0.0000 |
| history | submitted | reassigned | 0.2332 / 0.1909 / 0.1895 | 0.0002 / 0.0012 / -0.0609 | -0.0003 / -0.0007 / -0.0707 |
| history | installed | linked | 0.2332 / 0.2332 / 0.2165 | 0.0002 / 0.0002 / 0.0002 | -0.0003 / -0.0003 / -0.0003 |
| history | installed | masked | 0.2332 / 0.2332 / 0.2332 | 0.0002 / 0.0002 / 0.0002 | -0.0003 / -0.0003 / -0.0003 |
| history | installed | reassigned | 0.2332 / 0.2332 / 0.2332 | 0.0002 / 0.0002 / 0.0002 | -0.0003 / -0.0003 / -0.0003 |
| reset | submitted | linked | 0.3173 / 0.3149 / 0.3173 | 0.0000 / 0.0003 / 0.0000 | 0.0000 / 0.0001 / 0.0000 |
| reset | submitted | masked | 0.3173 / 0.3173 / 0.3173 | 0.0000 / 0.0000 / 0.0000 | 0.0000 / 0.0000 / 0.0000 |
| reset | submitted | reassigned | 0.3173 / 0.3006 / 0.2824 | 0.0000 / 0.0003 / -0.0623 | 0.0000 / 0.0001 / -0.0706 |
| reset | installed | linked | 0.3173 / 0.3173 / 0.3173 | 0.0000 / 0.0000 / 0.0000 | 0.0000 / 0.0000 / 0.0000 |
| reset | installed | masked | 0.3173 / 0.3173 / 0.3173 | 0.0000 / 0.0000 / 0.0000 | 0.0000 / 0.0000 / 0.0000 |
| reset | installed | reassigned | 0.3173 / 0.3173 / 0.3173 | 0.0000 / 0.0000 / 0.0000 | 0.0000 / 0.0000 / 0.0000 |

## Restoring a displaced parent

Each row covers three sequences of five slots for one writing condition, including shared initial calls. In the matched analysis the recorded parent is restored at the start of every comparison. Counts below concern only distinct proposals actually installed. The two error counts are premature restoration and failure to restore, scored by the mean follow-up of both predictors. Regret is summed over those installations. Empty subsets have zero total loss and cannot distinguish policies.

| Writing | Monitor | Installed | Restored | Positive | Negative | Prior | Vote changed vs current | Too soon | Missed | Regret |
|---|---|---|---|---|---|---|---|---|---|---|
| linked | never | 4 | 0 | 2 | 2 | 1 | 1 | 0 | 2 | 0.7718 |
| masked | never | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| reassigned | never | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| linked | always | 4 | 4 | 2 | 2 | 1 | 3 | 2 | 0 | 0.0215 |
| masked | always | 3 | 3 | 1 | 2 | 0 | 3 | 1 | 0 | 0.0092 |
| reassigned | always | 3 | 3 | 1 | 2 | 0 | 3 | 1 | 0 | 0.0092 |
| linked | current | 4 | 1 | 2 | 2 | 1 | 0 | 1 | 2 | 0.7842 |
| masked | current | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| reassigned | current | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| linked | history | 4 | 1 | 2 | 2 | 1 | 0 | 1 | 2 | 0.7842 |
| masked | history | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| reassigned | history | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| linked | reversed | 4 | 1 | 2 | 2 | 1 | 0 | 1 | 2 | 0.7842 |
| masked | reversed | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |
| reassigned | reversed | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 2 | 0.7718 |

In sequential replay the active version carries forward. The reported levels are mean benefits over the common refit on the second follow-up group, including failed offers and refusals. Each triple here gives all five, generations 2 and 3, then generations 4 and 5. The two predictors share every group.

| Writing | Monitor | Installed | Restored | Adjusted levels | Title levels |
|---|---|---|---|---|---|
| linked | never | 4 | 0 | -0.8912 / -1.7937 / -0.2023 | -0.2621 / -0.8909 / 0.2800 |
| masked | never | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| reassigned | never | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| linked | always | 5 | 5 | -2.4520 / -5.4376 / -0.6924 | -2.3753 / -6.0349 / 0.1187 |
| masked | always | 5 | 5 | -2.4520 / -5.4376 / -0.6924 | -2.3753 / -6.0349 / 0.1187 |
| reassigned | always | 3 | 3 | -2.4520 / -5.4376 / -0.6924 | -2.3753 / -6.0349 / 0.1187 |
| linked | current | 4 | 1 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| masked | current | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| reassigned | current | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| linked | history | 4 | 1 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| masked | history | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| reassigned | history | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| linked | reversed | 4 | 1 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| masked | reversed | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |
| reassigned | reversed | 3 | 0 | -0.8936 / -1.7937 / -0.2085 | -0.2613 / -0.8909 / 0.2821 |

## Sensitivity to writing sequence and journal group

These comparisons restart lower history at each six-journal group. The table covers linked writing alone. An omission range recalculates the mean after removing one entire sequence or group. The [paired tables](precision.json) also report changes relative to both writing controls. With three writing sequences the ranges describe sensitivity and supply no confidence level.

| Predictor | Checkpoint | Interval | Benefit | Change | Omit sequence | Omit group |
|---|---|---|---|---|---|---|
| adjusted | installed | 1-3 | forced | 0.0000 | 0.0000 to 0.0000 | 0.0000 to 0.0000 |
| adjusted | installed | 1-3 | gain | 0.0000 | 0.0000 to 0.0000 | 0.0000 to 0.0000 |
| adjusted | installed | 3-5 | forced | 0.0708 | 0.0000 to 0.1062 | 0.0236 to 0.1261 |
| adjusted | installed | 3-5 | gain | -0.0817 | -0.1225 to 0.0000 | -0.1000 to -0.0415 |
| title | installed | 1-3 | forced | 0.0000 | 0.0000 to 0.0000 | 0.0000 to 0.0000 |
| title | installed | 1-3 | gain | 0.0000 | 0.0000 to 0.0000 | 0.0000 to 0.0000 |
| title | installed | 3-5 | forced | 0.0622 | 0.0000 to 0.0933 | 0.0225 to 0.0853 |
| title | installed | 3-5 | gain | 0.0299 | 0.0000 to 0.0449 | -0.0004 to 0.0454 |
| adjusted | submitted | 1-3 | forced | 0.3885 | 0.0214 to 0.5947 | -0.2536 to 0.9076 |
| adjusted | submitted | 1-3 | gain | -0.0740 | -0.1123 to -0.0307 | -0.2222 to 0.2668 |
| adjusted | submitted | 3-5 | forced | 0.3380 | 0.0924 to 0.4873 | 0.0975 to 0.4492 |
| adjusted | submitted | 3-5 | gain | -0.1047 | -0.1467 to -0.0664 | -0.1777 to -0.0566 |
| title | submitted | 1-3 | forced | 0.1307 | 0.0400 to 0.1993 | -0.0635 to 0.2676 |
| title | submitted | 1-3 | gain | -0.1405 | -0.2297 to 0.0212 | -0.2622 to 0.0126 |
| title | submitted | 3-5 | forced | 0.1559 | 0.0737 to 0.2103 | 0.0688 to 0.2460 |
| title | submitted | 3-5 | gain | 0.0858 | 0.0197 to 0.1349 | 0.0471 to 0.1128 |
