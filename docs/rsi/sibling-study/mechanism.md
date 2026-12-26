# Where a revision lost credit

These analyses followed the [locked comparisons](results.md). The examples were selected after inspecting outcomes. They explain the bookkeeping of changes on historical panels. They cannot identify the causes of the model's reasoning or define a tested intervention for future work.

## Which stage changed the return?

On each path, compare the incumbent in one generation with the rule retained in the next. A transition from refusal to withdrawal adds only the trial period. A transition from acceptance to withdrawal gives up only the final period. Their contributions can be read directly from [the nine action pairs](transitions.json). The rows below divide the sum on each type of transition by the full panel denominator. The component can be larger in magnitude than the overall change if other transitions offset it.

| Panel | G3 minus G2 | From refusal to withdrawal | G5 minus G4 | From acceptance to withdrawal |
|---|---:|---:|---:|---:|
| 2021 | −0.001732 | −0.001603 | −0.002731 | −0.001561 |
| 2020 | +0.001953 | −0.000410 | −0.001621 | −0.002709 |
| UPCLASS | −0.000669 | −0.000844 | −0.002727 | −0.001093 |
| GO | −0.002403 | −0.002427 | −0.002816 | −0.000729 |

The newly attempted trials that ended in withdrawal lost credit on average on each panel at G3. On 2021 citations, 18 of the 91 transitions from refusal to withdrawal improved return and 57 worsened it. On 2020 citations other decisions more than offset the loss, particularly changes from withdrawal to acceptance. There was no universal decline beginning at G3. All four panels declined from G4 to G5, although the 2020 change became slightly positive on deleting path 10.

To separate changes in the decision rule itself, combine each previous entry test with the new continuation test and vice versa. Evaluate the four combinations on the same packets. Average the effect of replacing each test first and second. The two terms then add to the observed change. This divides any interaction equally. It does not imply that the two tests evolved independently. The [replay](../../../scripts/evidence_lab/cross_sibling.py) checks all actions with independent scalar arithmetic.

| Panel | Entry at G3 | Continuation at G3 | Entry at G5 | Continuation at G5 |
|---|---:|---:|---:|---:|
| 2021 | −0.001512 | −0.000219 | −0.001147 | −0.001583 |
| 2020 | +0.000386 | +0.001567 | +0.000096 | −0.001718 |
| UPCLASS | −0.000163 | −0.000506 | −0.001498 | −0.001229 |
| GO | −0.002036 | −0.000367 | −0.002032 | −0.000784 |

Changes in continuation had negative average contributions on all four panels at G5. This compares the new continuation test to the previous one. The test of disabling withdrawal entirely answers a different question.

## What happened on two paths?

[Path 10](calls/g5-p10-true.json) kept the entry rule and proposed that immediate gains would subsequently reverse. In the notation of the [instruction](../../../scripts/evidence_lab/sibling_prompt.py) it changed the continuation score from 72h + 20a + 16b to 12h − 20a − 32b. It passed the incumbent's development test. The sum of the two development packets held back from the judge was negative. The change also reduced transfer return on every panel. The [sibling](calls/g5-p10-local.json) proposed continuing only when b was negative. That rule lost credit on every panel as well. Both requests could still see earlier trial outcomes and aggregates.

[Path 7](calls/g5-p07-true.json) retained the continuation rule. It increased the relative weight attached to uncertain early observations when deciding to start a trial. The resulting rule gained on 2020 citations and lost on the other three panels. The signs were the same for the [local sibling](calls/g5-p07-local.json). The values below are per-path changes in return, before averaging over paths. Each comparison uses that path's G4 parent.

| Revision | 2021 | 2020 | UPCLASS | GO |
|---|---:|---:|---:|---:|
| Path 10, accurate | −0.0206825 | −0.0197425 | −0.0151653 | −0.0103162 |
| Path 10, reassigned | −0.0181155 | −0.0155122 | −0.0198152 | −0.0118832 |
| Path 7, accurate | −0.0072462 | +0.0023148 | −0.0197666 | −0.0205074 |
| Path 7, reassigned | −0.0097780 | +0.0005787 | −0.0123483 | −0.0109836 |

## How did later judges change the cost of mistakes?

In the [common-target replay](TARGETS.md), let the terminal change be the return of the revision minus that of the parent on a transfer packet. If the judge refuses or withdraws the revision, the cost is the positive part of this change. For acceptance it is the absolute value of its negative part. Averaging these costs over all positions gives three components whose sum is the loss relative to choosing the better rule on each packet. Each judge and each of its eleven targets has equal weight. The [cost calculation](../../../scripts/evidence_lab/loss_sibling.py) also checks the original error counts and the net return of every judge.

This table gives G1 cost minus G5 cost in percentage points using all logical slots. A positive value means the later judge reduced that cost. The row sum equals the G5 minus G1 change in value, up to rounding.

| Panel | Refusal | Withdrawal | Acceptance | Net change |
|---|---:|---:|---:|---:|
| 2021 | +0.00037783 | −0.00034650 | +0.00000830 | +0.00003963 |
| 2020 | +0.00035652 | −0.00047429 | +0.00001257 | −0.00010521 |
| UPCLASS | +0.00056925 | −0.00064841 | +0.00024495 | +0.00016579 |
| GO | +0.00037412 | −0.00044003 | +0.00031131 | +0.00024540 |

Refusal costs fell and withdrawal costs rose in all four panels under both logical and deduplicated weighting. The decrease in harmful acceptance costs persisted after deduplication on UPCLASS and GO only. There the reduction in harmful acceptance outweighed a net increase in the cost of missed beneficial changes. Those judges still had negative terminal return relative to keeping their targets unchanged. Lower losses from one decision can coexist with worse overall performance.

[Per-path changes](edits.json) · [Entry and continuation combinations](crossed.json) · [Costs with both weighting schemes](costs.json)
