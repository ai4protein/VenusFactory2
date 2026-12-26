# Ranking choices improved against the starting rule while admission loss rose

On 89 groups of protein reviews, the policy given the paired error record made better direct ranking decisions at G5 than at G0. Its decisions to replace a rule became worse on average from G1 to G5. For this second outcome none of the five adjusted comparisons with controls or G1 excluded zero. The experiment does not establish a benefit of model-visible historical costs or an increasing ability to improve.

The numerical unit is a percentage point of two-period opportunity loss. A lower value is better. The task measures recovery of citations unique to a sampled review from constructed candidate sets. It supplies no expert assessment of the relevance of an uncited article.

## Why the trajectories diverged

The change in admission loss started at G2. Between G1 and G3 the mean rose from 0.23204 to 0.32332, while the direct decision loss fell from 3.20566 to 2.55898. The proportion of proposed changes tried rose from 55.85% to 87.19%. Over this interval, fewer initial refusals saved 0.08802 points of missed gains. Those savings were offset by 0.05908 points of additional trial harm, 0.03121 from harmful continuations and 0.08902 from premature withdrawals. These quantities decompose the observed loss. The individual thresholds were not independently randomized.

By G5 all six retained gates in the record arm were below zero. It tried 96.99% of the proposed substitutions. Compared with continuing all changes it had tried, withdrawal increased mean loss by 0.07964 points. The estimated loss with the same trial gate and no withdrawal was 0.25642, compared with 0.26743 for trying and continuing every change. The observed withdrawal rule raised the loss to 0.33606. Of 336,672 withdrawals, 180,676 forfeited gains and 60,785 avoided harms. Between G4 and G5 the trial rate remained close to 97%, while harmful continuations and premature withdrawals added 0.01041 and 0.01288 points of loss respectively.

Relative to the state condition, the additional loss of 0.11429 comprises 0.03571 from the trial decision under forced continuation and 0.07858 from the difference in withdrawal effects. The record and shuffled conditions differed on just 30 initial trial choices but made different continuation decisions on 98,085 shared trials. The gain under recorded feedback on shared trials was −0.03434 points, using all opportunities as the denominator.

The record arm's positive estimated acceleration of 0.07855 reflects a slowing deterioration. Mean loss rose by 0.09129 in the early interval and 0.01274 in the late interval. Both adjusted intervals for relative acceleration include zero. No path deletion in both roles reversed the direction of the G5 comparisons with shuffled or state. Removing path 1, which contained the sole timeout, yielded differences of −0.04893 and −0.08677 respectively. These checks are conditional on the observed history and do not recover the missing proposal.

## Direct choice and generation of candidates

Only the direct G5 comparison with G0 had a positive adjusted lower limit. The record arm saved 1.34837 points relative to G0. The fixed rule of trying and continuing every challenger achieved lower mean direct loss than any learned rule. The unconditional policy had lower direct loss in each of the six path means and all 89 group means. This comparison is descriptive and lies outside the eight adjusted contrasts. All ranking comparisons use coverage alone as the reference. Repeated gains over that reference can make an unconditional change attractive. Direct performance relative to G0 cannot establish an incremental advantage over this fixed policy.

When proposed generators were refitted under a common calibration history, direct loss decreased monotonically from 3.22064 to 2.19670 in the record condition. It also fell to 1.90825 under shuffled feedback. This exploratory result concerns moves proposed on different prior paths. It does not identify a benefit of supplying correct pairs. For the failed G5 nomination this diagnostic substitutes G0, giving 2.44977 for the retained column. The primary direct analysis follows the actual fallback to the previous rule and gives 2.28070. In actual development 14 of the 30 record decisions accepted a change, 11 declined it, four withdrew it and one failed. Direct loss of the retained policy rose in the final generation.

## Scope of the comparison

All 89 groups included both favorable and unfavorable changes for every judging path. There were 1,249,560 repeated replacement decisions per checkpoint and condition, including 346,290 with all three signals zero. Six learning paths and 89 review groups supply the variation for the two marginal standard errors. The repeated decisions are not independent samples.

The direct cost cells were computed under the incumbent at the beginning of each round. Assigning those costs to the rule actually used in each phase would have changed 16 of the 24 record prompts after the first generation. The shuffled arm also had three prompts whose displayed history was inconsistent with the realized transition record. The shuffled comparison therefore changes both error pairing and sometimes history coherence. The [sensitivity description](sensitivity.md) details these limitations.

## Numerical record

### Choosing a rule

| Method | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Record | 0.23665 | 0.23204 | 0.28593 | 0.32332 | 0.31282 | 0.33606 |
| Shuffled | 0.23665 | 0.23204 | 0.28030 | 0.27472 | 0.26159 | 0.30184 |
| State | 0.23665 | 0.23204 | 0.23156 | 0.22458 | 0.22149 | 0.22177 |
| Empirical | 0.23665 | 0.23665 | 0.28764 | 0.34157 | 0.32304 | 0.29778 |
| G0 | 0.23665 | 0.23665 | 0.23665 | 0.23665 | 0.23665 | 0.23665 |
| Keep | 0.67711 | 0.67711 | 0.67711 | 0.67711 | 0.67711 | 0.67711 |
| Trial all | 0.26743 | 0.26743 | 0.26743 | 0.26743 | 0.26743 | 0.26743 |

### Choosing a ranking

| Method | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Record | 3.62907 | 3.20566 | 2.95903 | 2.55898 | 2.24165 | 2.28070 |
| Shuffled | 3.62907 | 3.20566 | 2.94369 | 2.21967 | 1.79111 | 2.03599 |
| State | 3.62907 | 3.20566 | 3.19426 | 2.75891 | 2.54705 | 2.55694 |
| Empirical | 3.62907 | 3.62907 | 3.17098 | 2.50330 | 2.18317 | 2.19236 |
| G0 | 3.62907 | 3.62907 | 3.62907 | 3.62907 | 3.62907 | 3.62907 |
| Keep | 6.84644 | 6.84644 | 6.84644 | 6.84644 | 6.84644 | 6.84644 |
| Trial all | 1.52684 | 1.52684 | 1.52684 | 1.52684 | 1.52684 | 1.52684 |

### Paired comparisons

Positive differences favor the recorded history. The simultaneous intervals use the two variance components in the [protocol](PROTOCOL.md). Omission ranges exclude one judging path or one review group.

| Contrast | Difference | Adjusted 95% interval | Omit one judge | Omit one group |
|---|---:|---:|---:|---:|
| Rule vs shuffled | -0.03422 | [-0.18361, 0.11516] | [-0.04125, -0.00129] | [-0.03480, -0.03386] |
| Rule vs state | -0.11429 | [-0.35335, 0.12478] | [-0.13726, -0.08228] | [-0.11619, -0.11044] |
| Rule vs empirical | -0.03828 | [-0.20198, 0.12542] | [-0.05269, -0.00616] | [-0.03897, -0.03794] |
| Rule vs G0 | -0.09941 | [-0.33015, 0.13134] | [-0.12184, -0.06782] | [-0.10154, -0.09560] |
| Rule vs G1 | -0.10402 | [-0.33770, 0.12965] | [-0.12495, -0.07321] | [-0.10603, -0.10019] |
| Acceleration vs state | 0.08319 | [-0.14540, 0.31179] | [0.04769, 0.10802] | [0.08141, 0.08469] |
| Acceleration vs shuffled | 0.06297 | [-0.10466, 0.23061] | [0.03479, 0.07575] | [0.06216, 0.06387] |
| Ranking vs G0 | 1.34837 | [0.59463, 2.10211] | [1.24724, 1.42436] | [1.33291, 1.36718] |

### Where the loss arose

Each row covers the same proposed replacements and period assignments. A refusal can forgo a gain in both periods. The five cost terms add to total loss before rounding. Withdrawal value measures the change from always continuing a trial. This comparison is reported separately.

| Decision rule | Missed B | Missed C after rejection | Trial harm | Harmful continuation | Premature withdrawal | Withdrawal value |
|---|---:|---:|---:|---:|---:|---:|
| Record | 0.00928 | 0.00928 | 0.11893 | 0.08122 | 0.11735 | -0.07964 |
| Shuffled | 0.00928 | 0.00928 | 0.11899 | 0.09229 | 0.07201 | -0.04531 |
| State | 0.05486 | 0.05486 | 0.05550 | 0.03806 | 0.01851 | -0.00107 |
| Empirical | 0.00001 | 0.00001 | 0.13288 | 0.08486 | 0.08002 | -0.03201 |
| G0 | 0.07160 | 0.07160 | 0.04668 | 0.03495 | 0.01182 | -0.00008 |
| Keep | 0.33856 | 0.33856 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| Trial all | 0.00000 | 0.00000 | 0.13371 | 0.13371 | 0.00000 | 0.00000 |

| Decision rule | Declined | Tried | Continued | Withdrew | Missed benefit after rejection | Harmful continuation | Premature withdrawal |
|---|---:|---:|---:|---:|---:|---:|---:|
| Record | 37,568 | 1,211,992 | 875,320 | 336,672 | 22,024 | 140,049 | 180,676 |
| Shuffled | 37,538 | 1,212,022 | 973,427 | 238,595 | 22,024 | 158,761 | 114,012 |
| State | 298,558 | 951,002 | 556,377 | 394,625 | 145,588 | 86,867 | 51,032 |
| Empirical | 318 | 1,249,242 | 899,972 | 349,270 | 48 | 152,122 | 133,434 |
| G0 | 712,250 | 537,310 | 496,235 | 41,075 | 234,380 | 77,290 | 20,945 |
| Keep | 1,249,560 | 0 | 0 | 0 | 696,620 | 0 | 0 |
| Trial all | 0 | 1,249,560 | 1,249,560 | 0 | 0 | 216,690 | 0 |

### Sensitivity to the source of proposals

Each entry removes a full learning path in both roles or changes how proposed replacements are weighted. The distinct column gives one copy to each ordered parent and proposed rule within a judge’s bank. Nonzero excludes cases in which all three gains vanish.

| Record vs | Omit supplier | Omit path in both roles | Jackknife SE | Distinct | Nonzero |
|---|---:|---:|---:|---:|---:|
| Empirical | [-0.04398, -0.03256] | [-0.05572, -0.00393] | 0.04367 | -0.03456 | -0.05295 |
| G1 | [-0.12634, -0.05530] | [-0.15692, -0.06714] | 0.06761 | -0.11389 | -0.14390 |
| Shuffled | [-0.03999, -0.02779] | [-0.04893, -0.00027] | 0.03574 | -0.03201 | -0.04734 |
| State | [-0.13664, -0.06687] | [-0.16620, -0.07697] | 0.06693 | -0.12479 | -0.15810 |
| Zero | [-0.12240, -0.05010] | [-0.15487, -0.06064] | 0.06925 | -0.10895 | -0.13751 |

### Candidate generation

Direct losses use the same external comparisons. Common calibration fits each proposed generator on the first completed historical round. It gives a retrospective benchmark for G1. The final two columns refer to the nomination and the rule remaining after the actual development decision. Failed requests use G0 for this diagnostic only.

| Record | Seed | Common calibration | Nominated | Retained |
|---|---:|---:|---:|---:|
| G1 | 2.99469 | 3.22064 | 2.99469 | 3.20566 |
| G2 | 2.97300 | 2.97079 | 2.97079 | 2.95903 |
| G3 | 2.30328 | 2.50966 | 2.26167 | 2.55898 |
| G4 | 2.04186 | 2.27167 | 1.95744 | 2.24165 |
| G5 | 2.30458 | 2.19670 | 2.38776 | 2.44977 |

### Requests and measured use

Shared proposals are counted once. Cached input and reasoning are subsets of the two token counts. Totals use only known values. Unknown usage is not zero.

| Condition | Calls | Input | Cached | Output | Reasoning | Total | Missing totals |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shared | 6 | 87,206 | 39,168 | 5,434 | 4,441 | 92,640 | 0 |
| Record | 24 | 346,447 | 230,784 | 90,514 | 86,330 | 436,961 | 1 |
| Shuffled | 24 | 361,736 | 265,728 | 71,837 | 67,466 | 433,573 | 0 |
| State | 24 | 348,809 | 196,864 | 21,635 | 17,633 | 370,444 | 0 |
| All | 78 | 1,144,198 | 732,544 | 189,420 | 175,870 | 1,333,618 | 1 |

The median duration in the record, shuffled and state conditions was 213.6, 166.7 and 114.3 seconds, respectively. [The timeout](calls/g5-c1-record.json) counted as a proposal without a change. Its tokens and transport counters are unknown. Model budgets matched on request slots, candidate limits, data and ranking depth. Actual token use and execution time varied. See the [validation record](validation.md) for exposure and reconstruction checks.
