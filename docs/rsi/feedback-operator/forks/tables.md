## Scope and units

| Quantity | Reading |
| --- | --- |
| Design | Each of 12 parent slots contributes five parallel packets. All arms share the same external groups. This one-step test cannot establish progress over generations. |
| Delivery | All 60 slots per arm enter the primary comparison. A failed delivery reuses the parent. Complete triples are a selected subset. Missing token counts are unknown. Cached input and reasoning output are subsets. Summed seconds include concurrent work. |
| Launch timing | Client time is recorded before starting the command. Fractional digits do not establish clock accuracy. A tied timestamp permits every position in its rank range. Earlier and later mean the entire range lies to one side of the assigned rank. These times cannot establish server order or exclude interference between calls. |
| Information | Count displayed bins once each. A moved bundle can have an identical value. Cases in changed bins count membership only. The pooled format exposes the same bundles without bin labels and may differ in length. |
| Behavior | Parameters and loss vectors are compared per packet. Group costs are compared per packet and document group. Equal means or group costs do not identify the actions taken. |
| Inference | Positive savings mean lower paired loss. Intervals combine the 12 parent and document group standard errors in quadrature. Swap tests count ties and require no interference. The sign support flag comes from the primary analysis. Action contributions are archived summaries checked for additivity. |

## Delivery, elapsed seconds and prompt length in characters

| Arm | Scheduled | Valid | Failed | Sum s | Median s | Max s | Total chars | Min chars | Median chars | Max chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Paired | 60 | 60 | 0 | 9257.440000 | 147.256500 | 244.135000 | 224154 | 3695 | 3720.000000 | 3900 |
| Mixed | 60 | 60 | 0 | 9016.017000 | 144.345000 | 224.693000 | 224154 | 3695 | 3720.000000 | 3900 |
| Pooled | 60 | 60 | 0 | 9306.551000 | 152.303000 | 213.035000 | 228642 | 3767 | 3792.000000 | 3996 |

## Failure categories

| Arm | Reason | Count |
| --- | --- | --- |
| All | None | 0 |

## Reported token counts including interrupted calls

| Arm | Counter | Reported | Missing | Known sum | Known median |
| --- | --- | --- | --- | --- | --- |
| Paired | input tokens | 60 | 0 | 909260 | 15150.000000 |
| Paired | cached input tokens | 60 | 0 | 432896 | 13056.000000 |
| Paired | output tokens | 60 | 0 | 101618 | 1518.500000 |
| Paired | reasoning output tokens | 60 | 0 | 92557 | 1363.500000 |
| Paired | total tokens | 60 | 0 | 1010878 | 16659.000000 |
| Mixed | input tokens | 60 | 0 | 909709 | 15151.000000 |
| Mixed | cached input tokens | 60 | 0 | 483072 | 13056.000000 |
| Mixed | output tokens | 60 | 0 | 94929 | 1435.500000 |
| Mixed | reasoning output tokens | 60 | 0 | 86036 | 1287.000000 |
| Mixed | total tokens | 60 | 0 | 1004638 | 16586.000000 |
| Pooled | input tokens | 60 | 0 | 909876 | 15160.000000 |
| Pooled | cached input tokens | 60 | 0 | 497152 | 13056.000000 |
| Pooled | output tokens | 60 | 0 | 103448 | 1702.000000 |
| Pooled | reasoning output tokens | 60 | 0 | 94592 | 1549.500000 |
| Pooled | total tokens | 60 | 0 | 1013324 | 16861.500000 |

## Transport notices and unavailable provider information

| Arm | Reconnected calls | HTTPS retry calls | Unknown served model | Unknown cost | Known USD |
| --- | --- | --- | --- | --- | --- |
| Paired | 60 | 60 | 60 | 60 | NA |
| Mixed | 60 | 60 | 60 | 60 | NA |
| Pooled | 60 | 60 | 60 | 60 | NA |

## Client start rank within each packet

| Arm | Submission rank | Unique first | Unique second | Unique third | Tied |
| --- | --- | --- | --- | --- | --- |
| Paired | 1 | 15 | 0 | 0 | 0 |
| Paired | 2 | 0 | 20 | 0 | 0 |
| Paired | 3 | 0 | 0 | 25 | 0 |
| Mixed | 1 | 25 | 0 | 0 | 0 |
| Mixed | 2 | 0 | 19 | 0 | 0 |
| Mixed | 3 | 0 | 0 | 16 | 0 |
| Pooled | 1 | 20 | 0 | 0 | 0 |
| Pooled | 2 | 0 | 21 | 0 | 0 |
| Pooled | 3 | 0 | 0 | 19 | 0 |

## Client starts relative to the planned submission rank

| Scope | Arm | Earlier | Exact and unique | Later | Compatible tie | Any tie |
| --- | --- | --- | --- | --- | --- | --- |
| Packet | Paired | 0 | 60 | 0 | 0 | 0 |
| Packet | Mixed | 0 | 60 | 0 | 0 | 0 |
| Packet | Pooled | 0 | 60 | 0 | 0 | 0 |
| Wave | Paired | 0 | 60 | 0 | 0 | 0 |
| Wave | Mixed | 0 | 60 | 0 | 0 | 0 |
| Wave | Pooled | 0 | 60 | 0 | 0 | 0 |

## Recorded time precision and adjacent wave boundaries

| Fractional digits and counts | Distinct starts | Start before previous finish | Same timestamp at boundary | Strictly later |
| --- | --- | --- | --- | --- |
| 6 digits (180) | 180 | 0 | 0 | 29 |

## Outcome reassignment in historical prompts

| Branch | Strata | Totals only | Bundles | Position moved | Value changed | Changed fraction | Cases in changed bins | All cases |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reject | 120 | 0 | 600 | 459 | 459 | 76.50% | 19941 | 26068 |
| accept | 120 | 59 | 305 | 254 | 254 | 83.28% | 5458 | 7256 |
| rollback | 120 | 114 | 30 | 25 | 23 | 76.67% | 92 | 1236 |
| All | 360 | 173 | 935 | 738 | 736 | 78.72% | 25491 | 34560 |

## Packet consistency across the three arms

| Matched parents and features | Matched totals | Matched outcome multisets | Mixed differs in value | Mixed identical in value |
| --- | --- | --- | --- | --- |
| 60 | 60 | 60 | 60 | 0 |

## Parameter and observed loss differences

| Arm | Reference | Subset | Packets | Parameters differ | Group vector differs | Group costs differ | Lower mean | Higher mean | Equal mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Paired | Parent | Scheduled | 60 | 100.00% | 100.00% | 82.77% | 19 | 41 | 0 |
| Paired | Parent | Complete | 60 | 100.00% | 100.00% | 82.77% | 19 | 41 | 0 |
| Mixed | Parent | Scheduled | 60 | 100.00% | 98.33% | 73.70% | 8 | 51 | 1 |
| Mixed | Parent | Complete | 60 | 100.00% | 98.33% | 73.70% | 8 | 51 | 1 |
| Pooled | Parent | Scheduled | 60 | 100.00% | 98.33% | 72.62% | 16 | 43 | 1 |
| Pooled | Parent | Complete | 60 | 100.00% | 98.33% | 72.62% | 16 | 43 | 1 |
| Paired | Mixed | Scheduled | 60 | 100.00% | 91.67% | 74.19% | 36 | 19 | 5 |
| Paired | Mixed | Complete | 60 | 100.00% | 91.67% | 74.19% | 36 | 19 | 5 |
| Paired | Pooled | Scheduled | 60 | 96.67% | 86.67% | 67.38% | 28 | 24 | 8 |
| Paired | Pooled | Complete | 60 | 96.67% | 86.67% | 67.38% | 28 | 24 | 8 |

## Mean loss and contributions by original action in percentage points per period

| Method | Mean | Refusal | Continuation | Withdrawal |
| --- | --- | --- | --- | --- |
| Paired | 2.631049 | 1.727011 | 0.397399 | 0.506639 |
| Mixed | 2.655060 | 1.742277 | 0.401131 | 0.511653 |
| Pooled | 2.635509 | 1.728455 | 0.400053 | 0.507002 |
| Parent | 2.608600 | 1.733221 | 0.387774 | 0.487605 |
| Empirical | 2.580301 | 1.715981 | 0.382714 | 0.481606 |

## Savings with paired information and 99% intervals in percentage points

| Comparator | Saving | Parent SE | Group SE | Lower | Upper | Drop parent min | Drop parent max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Mixed | 0.024011 | 0.012784 | 0.003412 | -0.017085 | 0.065107 | 0.013000 | 0.028380 |
| Pooled | 0.004460 | 0.006422 | 0.002249 | -0.016672 | 0.025592 | 0.000788 | 0.008199 |
| Parent | -0.022449 | 0.008859 | 0.005022 | -0.054077 | 0.009180 | -0.029060 | -0.018995 |
| Empirical | -0.050748 | 0.005225 | 0.008935 | -0.082896 | -0.018600 | -0.052848 | -0.048177 |

## Signed contributions to savings by original action

| Comparator | Refusal | Continuation | Withdrawal | Total |
| --- | --- | --- | --- | --- |
| Mixed | 0.015266 | 0.003732 | 0.005014 | 0.024011 |
| Pooled | 0.001444 | 0.002654 | 0.000363 | 0.004460 |
| Parent | 0.006210 | -0.009626 | -0.019033 | -0.022449 |
| Empirical | -0.011030 | -0.014686 | -0.025033 | -0.050748 |

## Secondary sensitivity to complete delivery in percentage points

| Comparator | All | Complete packets | Complete mean | Other packets | Other mean |
| --- | --- | --- | --- | --- | --- |
| Mixed | 0.024011 | 60 | 0.024011 | 0 | NA |
| Pooled | 0.004460 | 60 | 0.004460 | 0 | NA |
| Parent | -0.022449 | 60 | -0.022449 | 0 | NA |
| Empirical | -0.050748 | 60 | -0.050748 | 0 | NA |

## Two-sided randomization tests using raw integer packet differences

| Comparator | Absolute sum | At least as extreme | Draws | Adjusted by one, p |
| --- | --- | --- | --- | --- |
| Mixed | 7284000 | 365 | 65535 | 0.005585 |
| Pooled | 1353000 | 24031 | 65535 | 0.366699 |

## Prespecified criteria

| Criterion | Met |
| --- | --- |
| Primary sign support | Yes |
| At least 48 valid proposals per arm | Yes |
| All four lower limits above 0.01 pp | No |
| Both randomization p values below 0.025 | No |
| Joint generation benefit | No |
