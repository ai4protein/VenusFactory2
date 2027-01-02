# Does the pace of revision change?

A lower loss at the end of five generations can come from a single useful
revision. A positive slope can coexist with later stagnation. We will
compare the gains in two equal intervals using the same calendar, targets
and writing blocks. We specify this diagnostic during metadata collection,
before screening the new sample, observing development outcomes or
requesting drafts. It uses only the public monthly totals produced if
the [admission criteria](ADMISSION.md) and all subsequent checks permit
scoring. It cannot alter any rule, assignment, request or release decision.

## Two intervals and a shared starting point

For each target and writing block let $Y_g$ be one of three quantities,
oriented so that increases indicate improvement. All use squared
probability units.

| Quantity | Question |
| --- | --- |
| Negative corrected loss, −D | Does the draft predict more accurately after four completed observations? |
| Gain from observed flags, T = K − D | Does the draft make better use of the outcomes of those observations? |
| Negative decision loss, −J | Does the reviewer make a better recommendation when given the same alternatives? |

The [primary analysis](../revision-alerts/HYPOTHESES.md) defines C, D, K
and J. Apply its rules to the [new calendar](SAMPLING.md). For each
quantity compute the following within each arm.

- Early gain per revision is $(Y_3-Y_1)/2$.
- Late gain per revision is $(Y_5-Y_3)/2$.
- The change in gain is late minus early, $(Y_5-2Y_3+Y_1)/2$.
- Report all four adjacent changes, including G2 to G3 and G3 to G4.

Report each contrast for the matched history and its paired difference
from each of the ordinary, displaced and withheld histories. Subtract
the comparator within each writing block and calendar month before
averaging. Every comparison shares the same first draft. At G2 the
matched report can compare just one earlier draft. G3 is the first
revision that can compare two drafts on the newly completed wave. This
timing motivates the split. It does not establish a turning point.

Keep the distinctions between the outcomes. A positive change in gain
can arise when deterioration slows. A positive difference from a control
can arise when that control deteriorates. A positive T can accompany
a poor corrected forecast. Report the early and late gains alongside
every change in gain and read them with the primary comparisons.

## Sources of change

Report the following identities for all four steps, both intervals and
their difference. Apply the same identities to the paired contrasts.
Let $\Delta$ denote the corresponding linear contrast.

- $\Delta(-D)=\Delta(-C)+\Delta[2(y-c)d]-\Delta[d^2]$, where
  $c$ is the initial probability and $d$ the signed correction.
  These terms separate the change in initial accuracy, the alignment of
  the correction with the initial residual and the penalty for its size.
- $\Delta T=\Delta K+\Delta(-D)$. Report the change in the
  loss obtained by averaging over possible flags, which can raise T
  when the accuracy of the corrected forecast stays constant.
- $\Delta(-J)=\Delta(-M)+\Delta(M-J)$. M is the loss when the
  same reviewer makes recommendations with credit fixed at zero.
  Separately report $\Delta(-H)+\Delta(H-J)$, where H retains
  the first draft's credit update. These are two decompositions of the
  same change and cannot be added together. They compare replays of
  fixed drafts. They cannot establish the effect of training another writer.

Check the identities in integer units before averaging. Keep the action
counts, newly introduced errors, resolved errors and costs in the
primary decision analysis. An aggregate increase in loss does not identify
the reason for an individual recommendation.

## Pairing and interpretation

Use the original equal target and writing block weights in each field.
Use the 50,000 paired crossed resamples specified in the primary analysis
with seed 361701. Retain the same months and blocks across both fields,
all histories and all contrasts. Discard a draw with an empty field for
both fields. Calculate the contrasts before computing intervals.
Give linear percentile 95% intervals for all adjacent changes, early and
late gains and changes in gain. For the 24 changes in gain (three measures,
four comparisons and two fields), also report the 95th percentile of the
largest absolute deviation from the original estimate across the 24
entries in each draw. Add and subtract this common value from each
estimate. These simultaneous bootstrap bands are approximate, especially
with only nine writing blocks. Report component means without individual
significance tests.

Use all five checkpoints, including fallbacks, and retain negative or
inconclusive comparisons. A claim of faster improvement would require
positive early and late matched estimates, positive lower simultaneous
limits on the change in gain for the matched history and its differences
from all three controls, and support for RQ3 and RQ4 in both fields. The primary criteria apply independently.
A change in gain over two intervals cannot establish that every successive
revision improves faster or that the rate will persist beyond G5.
