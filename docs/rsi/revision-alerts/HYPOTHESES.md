# Does matched feedback help a reviewer improve?

When successive reports concern different papers, changes in loss combine
changes in the rule with changes in the cases. We test whether comparing
several rules on the same cases improves subsequent revisions. This is an
offline test of a bibliographic forecast. It cannot establish an improvement
in scientific reasoning, experimental design or the value of a discovery.

Fix this analysis during acquisition, before opening any teaching or
evaluation result and before any model request. Apply [sampling](SAMPLING.md),
[allocation](PRIOR.md) and [development admission](ADMISSION.md) in order.
A failure ends the experiment. If it proceeds, analyse both fields
separately. Any claim of transfer requires all stated conditions in
**both** fields. The two feeds share a provider, months, fitting data and
writing histories. Neither is an independent replication of the other.

## Unit of analysis

The outcome is a second version in the same feed within 180 days. For each
later target, writing block and checkpoint, predict the flag before reading
any later target outcome. Use the same targets and earlier examples for
every condition. Use Brier loss, the square of the probability minus the
flag, reported in probability units unless explicitly scaled. Average
equally over targets within field and equally over the nine writing blocks.
A paper seen by nine reviewers counts as one target. All comparisons are
paired within block and target. G1 is literally shared. Include every
allocated case and every scheduled slot, including [invalid proposals](WRITING.md).

## Quantities

| Symbol | Loss on one target |
| --- | --- |
| C | Latest effective draft without applying its conditional correction |
| D | Same draft after four completed observations |
| K | Same correction with the four outcomes integrated out |
| J | Recommendation of this reviewer on the common final menu |
| M | Same recommendation with both credit values forced to zero at every choice |
| H | Same reviewer retaining the first draft's update of credit |
| E | Forecast of the incumbent after all four decisions in succession |
| F | Succession with the first reviewer always judging proposals |
| P | Succession choosing the minimum loss on the completed prefix |
| N | Succession with credit forced to zero |
| U | Succession with conditional corrections disabled for all drafts |
| V | Succession using the first install, return and credit equations for every version |

For K, keep the four actual support covariates in chronological order.
For each of 16 binary patterns, compute the clipped conditional forecast.
Average these probabilities with product Bernoulli weights using each
support paper's fitted stratum probability B, and round once to the
nearest thousandth, halfway up. Use the loss of this average. This
computational comparison holds the draft fixed and removes the observed
flags. It assumes independent events given the stratum. It is distinct
from learning from a rotated teaching report.

Define A = C − D and T = K − D as gains. A measures the change after the
whole correction. T compares access to the four actual flags with averaging
over possible flags under a fixed distribution. A can improve by worsening
C or by adding a nearly constant shift. Require improvements on D and T as
well. For each draft report the probability shift d, its square and twice
its product with the initial error y − c. Verify the identity
A = 2(y − c)d − d² before rounding any aggregate. Report the proportion
of forecasts changed by at least one thousandth.

For E, start with G1 and offer G2 through the checkpoint in order, ending
at turn four. Earlier unoccupied slots precede the first proposal. These
offers differ in number across checkpoints. A common-menu test fixes this
difference for J. Check that F and V make the same choices and forecasts.
Alternatives using modified credit or authority reuse the original drafts.
They cannot determine what another training history would have generated.

The fixed forecasts are the basic and rich logistic regressions, pooled
and stratum probabilities, fast and slow updates from [admission](ADMISSION.md),
the mean of basic, rich and stratum, the four-observation rate with one
added success and one added failure, and a constant 0.01. Bound and round
as for the other probabilities. Compare J with always keeping, installing,
returning where possible and keeping otherwise, and choosing the lowest
prefix loss. The best option given the outcome measures regret only.

## Decision criteria

Orient A, T and the negatives of D and J upward. Use the earlier
[planning margin](../assessment-changes/HYPOTHESES.md) of 0.002 Brier
units. It does not estimate a clinical or editorial benefit. For **each**
oriented quantity require all of the following on the matched history.

1. G5 improves on G1 and on G5 of each ordinary, displaced and withheld
   history. Each of the four estimates must be at least 0.002 with a
   positive lower interval endpoint.
2. The slope, using weights (−2, −1, 0, 1, 2)/10 for G1 through G5, and
   the G5 minus G3 contrast must each have a positive lower endpoint.
3. All four adjacent changes must have lower endpoints above −0.002.
   Report every step. A decline of at least 0.002 with an upper endpoint
   below zero qualifies as a deterioration at that step.

**RQ3.** Require all ten criteria for each of A, T and −D, positive lower
endpoints for both A and T at G5 and an upper endpoint below 0.002 for
C5 − C1. Report D at G5 against every fixed forecaster separately. A claim
of superiority to fixed methods requires a gain of at least 0.002 and a
positive lower endpoint against each. Do not infer that a particular
generation is a turning point from an isolated difference.

**RQ4.** Require all ten criteria for −J. Also require matched G5 to
outperform each of the four common-menu comparison rules by at least 0.002
with positive lower endpoints. Record counts and rates of keeping,
installing and returning, the availability of each alternative and
the effect of each transition. Record excess loss over the best available
option. Ties count as zero. For first to last and third to last, sum
the loss gains over each of the nine action transitions, divide by all
targets and check the sum against the overall change.

On the same final menus, a realized harmful installation or return costs
at least 0.001 more than keeping. A missed change requires keeping when
the corresponding action would save at least 0.001. Report both misses and
their union. Also report the opportunity counts, unconditional rates and
rates among actions taken, leaving empty denominators undefined. Report
the mean excess cost attributable to each error over **all** targets, with
zero for other cases. Costs of overlapping misses cannot be added.

For an action-specific claim require 20 distinct targets offering a gain
and 20 offering a loss of at least 0.001 for that alternative. From G1 to
G5 require positive lower endpoints for the decrease in its unconditional
error rate and excess cost. For each decrease require that the upper
endpoint on the increase in the complementary error's cost be below
0.002. Harmful acceptance and missed installation are complements, as are
harmful return and missed return. An error realized on an individual
paper need not imply an error in expectation.

**Credit and succession.** For evidence of a credit contribution, require
both M and H to be worse than J at matched G5 by at least 0.002 with
positive lower endpoints. For successful succession require a matched G5
improvement in E by this margin and interval criterion over E at G1 and
G3, E at G5 under all other histories, F, P, N, U and D at G5, and every
fixed forecast. Give frequencies of changes in predictions and actions
under altered authority. Report all failures even if one component improves.

## Uncertainty and robustness

Use 50,000 paired crossed resamples. Draw nine block indices with
replacement. Independently draw with replacement 30 calendar indices from
July 2022 to December 2024. Order the blocks by zero-based label and the
months chronologically. Use NumPy PCG64 with seed 361701. First draw the
(50000, 9) array of block indices, then the (50000, 30) array of month
indices as int64 in row-major order. Share these draws across all
comparisons and both subjects. For each replicate use the product of
block and month counts and divide by nine times the number of selected
targets with multiplicity. Retain all papers in a month together. Discard
a draw with no targets in either field from both and report the count.

Use linear 2.5th and 97.5th percentiles. Intervals are pointwise, and the
evidence requirements are conjunctions. Do not select a favorable arm,
month, subject or contrast to rescue a failed criterion. For A, T, D,
J and E compare matched G5 against G1, G3 and ordinary G5 in three further
ways. Report the number of blocks showing improvement, the range when
omitting one block or one nonempty month at a time, and circular three-month
block intervals. Use seed 361702 for the last, drawing the same array
shape for writing blocks first, then ten starts per replicate and retaining
each start and its two successors modulo 30. Also give the effect of the
matched versus ordinary comparison on G2 to show the earliest change.

These intervals are conditional on one fitted reference, four teaching
waves, one historical frame, one set of prompts and one realized sequence
of requests. The experiment cannot isolate an effect of report length or
prove that a model has never seen the underlying articles. Differences in
actual tokens and failures are outcomes of the writing process. Report them
separately. No decision here changes production behavior.
