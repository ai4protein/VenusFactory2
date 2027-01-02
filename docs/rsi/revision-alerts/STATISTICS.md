# Reading the revision-alert statistics

The [protocol](HYPOTHESES.md) specifies the estimates and tests. Equations
and actions are fixed before [counting any target](EVALUATION.md).
The smallest published unit of analysis is a subject, a calendar month
and a writing history. Use the paired totals to recompute uncertainty
without an article archive.

## Tables

Each subject has one monthly score table and one table of decision
changes. A score row named `fixed` gives the number of manuscripts,
number of events, nine fixed forecast losses and five menu losses. The
last, `oracle`, uses hindsight. The position forecast is the stratum
rate and the persistence forecast assigns probability 0.01. Each other
row contains sums for one writing history. The initial nine histories
are included once per month. Each subsequent generation contributes
nine histories in each of four feedback conditions. The original units
are manuscripts for counts, thousandths for signed movements, and
millionths for losses, their differences and both terms in the correction
identity. A zero count in a month with no observations has zero weight.

The monthly changes tables use one row for each writing block and initial
checkpoint (G1 or G3) paired with G5 under matched feedback. Each cell
retains the frequency of a particular transition and its total saving.
A decline in one cell can offset improvement in another. We also retain
the numbers of resolved and newly introduced errors on the same targets.

| File | Interpretation |
| --- | --- |
| `trajectories.csv` | Mean loss, gain, movement and the frequency of different predictions or terminal actions. G1 is shared. |
| `baselines.csv` | Each fixed method evaluated once per target. |
| `errors.csv` | Counts and rates by procedure and kind of error. |
| `transitions.csv` | How changes from one recommendation to another contribute to the change in mean loss. |
| `comparisons.csv` | Estimates, intervals, change criteria, calendar checks and leave-one-out ranges. |
| `evidence.json` | The exact failed requirements and the conjunctions for the two fields. |

In the error table, counts concern decisions. Divide common-menu
availability and opportunity counts by nine to recover numbers of
distinct targets. Unlike the common menu, the succession options can
depend on the writing history. The unconditional rate is per decision
averaged over blocks and targets. A conditional rate is empty when the
action never occurred. A missed change here means keeping a version when
the specified alternative would have saved at least 0.001. A single keep
can miss two alternatives. `wrong_keep` counts their union.

## Comparisons

Each comparison faces in the direction of benefit. For example,
`J_G5_G1` is J at G1 minus J at G5, whereas `A_G5_G1` is A at G5 minus
A at G1. Each `step_g` compares g to g−1. `movement` denotes the
adapted minus the unadjusted probability. `product` is twice the product
of movement and initial error. `square` is the squared movement. Their
difference equals adaptation gain. The last three comparisons describe
changes in these quantities without declaring a preferred direction.

| Criterion | Rule |
| --- | --- |
| margin | At least 0.002 with a lower interval endpoint above zero |
| improve | Lower endpoint above zero |
| preserve | Lower endpoint above −0.002 |
| describe | No decision test |

A positive estimate below a margin can fail. Bounds and decisions use
the unrounded estimates. The separate decline indicator applies only to
adjacent checkpoints. For the error-specific requirements, test the
opportunity counts as well as the three comparisons per error. Do not
add the number of passing checks across families to produce a score.

[One calculation](alert_intervals.py) forms the crossed weights using
block counts first. [The second](alert_recompute.py) reconstructs each
term in month order and sorts the draws for explicit linear interpolation.
Both use all 50,000 draws for each method, omitting a replicate from both
fields only when it has no cases in at least one field. They check the
same [definitions](alert_contrasts.py). Agreement checks calculations.
It cannot verify source completeness or turn the subjects into independent
replications.
