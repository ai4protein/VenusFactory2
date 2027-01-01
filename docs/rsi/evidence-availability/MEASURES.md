# Reading the numerical tables

Each assessment file concerns either supplements or text. Use [the same sample](SAMPLE.md) for every generation. Separate projections for the two tasks preserve the grouping by journal and the pairing of programs. See [the analysis plan](COMPARISONS.md) for which estimates are required for each claim.

## Cells

The `cells` file contains one row for each journal position, writing block, continuation and checkpoint. Generations run from 1 to 5. G1 is shared and repeated for matching. The three copies represent one written program. The `own` indicator notes any byline key shared between the earlier and later citations of the journal. The `previous` indicator notes any match with the development groups. Both use the original name-string comparison.

Divide all score columns by **16,000,000**. For a terminal score this is four times the sum of the four squared probability errors in millionths, divided by 16,000,000. For a score across the four decisions this is the sum of four single-decision costs divided by 16,000,000. At each of the first three choices the single-decision cost is four times the squared probability error in millionths. At the last choice it is the sum over the four later articles. The common denominator makes the mean loss exact without floating-point rounding in the released cells.

| Columns | Meaning |
| --- | --- |
| C, D, A | Initial and conditional terminal losses of the latest available draft, then C minus D. |
| J, J_zero, J_blind | Mean decision loss on identical menus under ordinary review, without any credit and without the four realized outcome fields in the credit update. |
| J_best, J_keep, J_prefix | Lowest available loss after seeing the outcome, always keeping, and selecting by completed support losses on the common menus. |
| J_regret | J minus J_best. |
| E, F, P | Terminal cost with active succession, review by G1 throughout, and selection by completed support losses. |
| E_zero, E_blind, E_cold | Terminal cost without any credit, without the four realized outcome fields in the credit update, and without the conditional forecast correction. Each intervention is made separately. |
| E_steps, E_regret | Mean decision loss over the four actual steps under succession and mean excess over the least costly available action at those steps. |
| basic, rich, binned, pooled | Terminal costs of the four fixed forecasts. |
| K, B | Terminal costs after updating the pooled probability with prior size two and with the fitted prior size. |

A missing proposal is absent from the chronological list of offers. C and D use the latest valid proposal, falling back to the reference. The existing reviewer may also decide to return when a new proposal is absent. A return does not bring back a version that the reviewer declined.

## Actions and changed choices

Each row of the `actions` table sums across journal groups and writing blocks. Turn zero pools the four steps. Counts of groups use distinct journals within a row, so summing across turns or arms does not give a count of different journals. Exposure to an alternative is counted even when its predictions match those of keeping. The cost and gain columns are sums in units of **1/4,000,000** per choice. Divide first by 4,000,000 and then by the relevant count. For `cost_install`, `gain_install` and `regret_install` use the count of enacted installations. Returns and keeps follow the same convention. For `best_change` use `has_change`. This column allows a negative value when all available changes were harmful. Regret is relative to the hindsight choice including keeping.

The `active` rows evaluate each action on its immediate outcome. The `terminal` rows at G5 compare the same recorded choices with forcing a single change and continuing to the final four articles as [specified earlier](HORIZON.md). Their four decision costs refer to the same four terminal predictions. Use mean regret per decision. The four decisions do not supply four independent observations.

The `changes` table compares original common-menu choices with those made under the indicated intervention or earlier checkpoint. A positive gain means lower cost under the original reviewer at the displayed checkpoint. Improved and worsened count strict changes in realized cost. Corrected and introduced count transitions into and out of the set of best realized actions. A tie between actions can yield a change with no gain. Counts of wrong installations, wrong returns, false refusals and missed returns in `actions` use the separate 0.001 threshold. Neither successful corrections nor strictly positive regret use a threshold.

The `horizons` table classifies immediate and terminal gains against keeping in that order. The nine columns cross harm at or below −0.001, an intermediate range and help at or above 0.001. The available set counts every applicable change. The enacted set counts the changes chosen on the actual path. For each set divide both gain sums by 4,000,000 and then by its size. A return can first be available at the second comparison. A denominator of zero has no estimated rate.

These cost decompositions are descriptive. A useful change can be missed by a good reviewer because later outcomes are uncertain. The [primary contrasts](COMPARISONS.md) rely on paired costs and variation across both journals and writing blocks.
