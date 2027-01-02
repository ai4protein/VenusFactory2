# What changed after five rounds of feedback?

A literature service quoting an editorial assessment may need to check it again when the article is revised. We asked Scientist to predict whether the evidence-strength term changed between two eLife Reviewed Preprints. Of 230 later manuscripts, 94 changed and 136 retained the same term.

**The gain from four observations fell from G1 to G5.** The first draft gained 0.001413 Brier units after observing four earlier outcomes. The fifth lost 0.005843. The difference was −0.007256 (95% interval −0.010609 to −0.003848). The fifth draft started from a lower mean loss. Its final loss was slightly lower than G1, with an interval spanning gains and losses. Advice on identical options improved against a simple rule that selected the lowest loss to date. The estimated improvement over the first reviewer remained uncertain.

## Following one series of revisions

Each of 12 writing blocks began with a different program. Subsequent writers received correctly paired feedback, the same outcomes reassigned to different manuscripts, or no reports. A fourth path exchanged the last two waves of correctly paired feedback. Each path had the same revision limits. [Token use differed](USAGE.md). The table follows the correctly paired path. The [complete trajectories](scores.csv) include the controls.

For each manuscript, **C** is the Brier loss of the latest proposal before four earlier observations and **D** is its loss after them. **A** is the gain C − D. **J** measures the loss of the option recommended by the reviewer on a common menu. **E** measures the loss of the program left in charge after sequential decisions. A positive A is favorable. Lower values are favorable in the other four columns.

| Generation | C | D | A | J | E |
| --- | ---: | ---: | ---: | ---: | ---: |
| G1 | 0.221967 | 0.220554 | 0.001413 | 0.229613 | 0.220554 |
| G2 | 0.212734 | 0.216092 | -0.003358 | 0.228300 | 0.220541 |
| G3 | 0.210198 | 0.213984 | -0.003787 | 0.227511 | 0.220306 |
| G4 | 0.210420 | 0.214646 | -0.004227 | 0.225437 | 0.220978 |
| G5 | 0.210961 | 0.216804 | -0.005843 | 0.223299 | 0.220866 |

All 12 writing blocks had a smaller A at G5 than at G1. The largest adjacent fall came at the first revision (−0.004771, interval −0.006429 to −0.003104). D reached its lowest mean at G3. From G3 to G5 it rose by 0.002820 (interval −0.003469 to 0.009319). The data do not establish a discrete onset of deterioration at G3. [Exchanging the two reports](DECISIONS.md) did not establish a persistent order effect.

## The same manuscripts at each checkpoint

Positive values favor paired G5. For A, subtract the reference gain from the paired gain. For the three losses, subtract the paired loss from the reference loss. Each row compares the same 230 manuscripts within each writing block.

| Quantity | Reference | Improvement | 95% interval |
| --- | --- | ---: | --- |
| A | Shared G1 | -0.007256 | [-0.010609, -0.003848] |
| A | Paired G3 | -0.002056 | [-0.004767, 0.000711] |
| A | Displaced G5 | -0.007979 | [-0.012568, -0.003167] |
| A | Withheld G5 | -0.006301 | [-0.009231, -0.003338] |
| D | Shared G1 | 0.003750 | [-0.009888, 0.014985] |
| D | Paired G3 | -0.002820 | [-0.009319, 0.003469] |
| D | Displaced G5 | 0.020324 | [-0.002752, 0.043920] |
| D | Withheld G5 | 0.002067 | [-0.009490, 0.011562] |
| J | Shared G1 | 0.006314 | [-0.010102, 0.022689] |
| J | Paired G3 | 0.004212 | [-0.000326, 0.008872] |
| J | Displaced G5 | 0.001686 | [-0.016201, 0.019786] |
| J | Withheld G5 | 0.005473 | [-0.009189, 0.019869] |
| E | Shared G1 | -0.000312 | [-0.004780, 0.003891] |
| E | Paired G3 | -0.000559 | [-0.003703, 0.002570] |
| E | Displaced G5 | 0.008831 | [-0.000523, 0.019204] |
| E | Withheld G5 | -0.000504 | [-0.004514, 0.003573] |

Lower initial loss accounted for the point estimate of improved D. Before any observations, mean loss fell by 0.011006 from G1 to G5 (interval −0.004783 to 0.024497). Subtracting the 0.007256 decline in A leaves a 0.003750 reduction after correction. The [outcome comparison](FEEDBACK.md) estimates how much of the change in A came from using the observed outcomes and how much remained when the correction had no access to their values.

The strongest of nine [fixed forecasts](DESIGN.md) by mean loss was the slow update of the position-specific rate (0.220898). Its loss exceeded D at G5 by 0.004093 (interval −0.007255 to 0.013387) and E by 0.000032 (−0.003788 to 0.003960). Among the tested alternatives, the full procedure met the comparison criteria against the fast update, the four-observation rate, the pooled rate and persistence.

## Which claims survived the comparisons?

The [criteria](HYPOTHESES.md) require all conditions in a row. A count describes those conditions, many of which use the same forecasts. It is not a count of successful experiments.

| Question | Met | Evidence |
| --- | ---: | --- |
| Does the agent learn more from four observations? | 0/20 | Both the change in A and its slope were negative. |
| Does advice improve on the same options? | 3/10 | The fifth reviewer beat selection by earlier loss. The final two adjacent comparisons excluded declines of 0.002. |
| Does transferring control improve the program in use? | 4/16 | The four gains were over fixed forecasts. The procedure did not establish an advantage over G1 or the frozen reviewer. |
| Does the revised credit update improve advice? | 0/2 | Neither removing credit nor reverting to the G1 update established a benefit of the learned version. |
| Does exchanging reports alter advice at both checkpoints? | 0/2 | Both 97.5% intervals included zero. |

The [pre-outcome check](separation.lock) ruled out none of the 50 individual criteria and none of the 325 pairs of positive margins in the first three groups. These are necessary conditions for success. They do not guarantee joint feasibility or adequate precision. [All estimates](estimates.csv) include the descriptive contrasts and counts of blocks with positive gains.

## Dependence and scope

Intervals use 50,000 paired draws of the 12 writing blocks and 22 months of initial publication. They are pointwise. The 41,400 program evaluations share 230 outcomes. The four observations per target used 121 distinct earlier manuscripts for 920 lookups, with 113 used more than once. One appeared in 30 observation sets.

| Paired G5 versus G1 | All 230 | Remaining 200 after removing those 30 | 95% interval with runs of three months |
| --- | ---: | ---: | --- |
| C | 0.011006 | 0.012824 | [-0.006455, 0.022959] |
| D | 0.003750 | 0.005248 | [-0.011585, 0.014096] |
| A | -0.007256 | -0.007576 | [-0.010102, -0.003990] |
| J | 0.006314 | 0.006159 | [-0.007780, 0.017775] |
| E | -0.000312 | 0.000313 | [-0.004575, 0.003297] |

Dropping each writing block in turn gave G5 minus G1 changes in A from −0.007521 to −0.006993. Dropping each month in turn gave −0.007855 to −0.006457. The estimated change in E reversed sign when the 30 targets were omitted. [Complete sensitivity estimates](statistics.json) include the G3 and order comparisons.

The [sample](COHORT.md) required a literal mention of protein or proteins, two eligible versions and one recognized term in each. The initial version of each target postdated the development cutoff. The data are retrospective and conditional on revision at one publisher. They cannot determine scientific validity, a benefit for researchers or the reliability of a deployment decision. The study did not alter the online policy.

[How to reproduce the calculations](README.md) · [Forecast corrections and token limits](FEEDBACK.md) · [Acceptance, refusal and return](DECISIONS.md) · [Usage](USAGE.md)
