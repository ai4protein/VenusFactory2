# Can this design distinguish a useful change?

A small advantage of intact over shuffled feedback was compatible with a reduction in actual policy return. In the first historical panel the conditional rule lost 0.0444 Brier basis points against its starting rule with intact feedback and lost 0.0517 with shuffled feedback. It therefore gained 0.0073 by linking consequences correctly while still doing worse than the rule it replaced.

[Planning rules](PRECISION.md) were committed at `d721559` before running these controls. Both panels were constructed from the **old development** sample only. No held-out data, new articles or provider calls enter this analysis. The comparisons concern a single update by a fixed algorithm. They do not estimate a difference between generations.

## Scale and uncertainty

A Brier basis point is 0.0001 in squared probability loss. U is the gain in two-period return after the update, relative to the reference. P uses reassigned terminal outcomes. D is U minus P. Missing feedback returned the reference in all cases. The last column is the half-width of the approximate 95% interval adjusted for the three planned contrasts within that panel. Intervals are descriptive diagnostics.

| Historical panel | Procedure | U | P | D | Contrast | Half-width |
|---|---|---:|---:|---:|---|---:|
| One | Pooled | −0.08647 | −0.08647 | 0 | U | 0.51446 |
| One | Conditional | −0.04441 | −0.05169 | +0.00728 | U | 0.19663 |
| One | Conditional | | | | D | 0.08205 |
| Two | Pooled | −0.00254 | −0.00254 | 0 | U | 0.46339 |
| Two | Conditional | +0.00503 | −0.00032 | +0.00535 | U | 0.16116 |
| Two | Conditional | | | | D | 0.03908 |

Mean reference regret was 1.07425 and 1.37849 basis points, so the prespecified practical scale was 0.10 in each panel. For the conditional control, uncertainty in U exceeded that scale by factors of 1.97 and 1.61. Every interval included zero. The sign of conditional D changed in both panels on deleting one feedback source. Even in the second panel, where conditional U was positive, it reversed sign under at least one deletion on every axis. See [complete numerical output](precision_exact.json) for all ranges.

The reference sometimes missed a positive final gain. Altering its choices also incurred new losses. The conditional control corrected 0.04893 and 0.02895 basis points of missed terminal gain after reference refusals. It introduced 0.08185 and 0.04801 of terminal loss among cases where the reference accepted. Corrections and new losses are grouped by the original decision and averaged over all cases. The trial term is separate, so individual terminal contributions cannot be interpreted as net two-period returns.

## What is independent?

The offer bank contained 78 valid feedback changes and 82 and 75 scoring changes. The nine original failures remain excluded with their [receipts](../venue-editor/ledger.json). All twelve proposing paths started with the same default. The twelve initial child programs were distinct and no exact parent or child program among the 235 changes was shared across the three source partitions. Distinct code does not establish distinct behavior or remove ancestry through the common default. Both panels also use the same four feedback paths. The two panels have disjoint journal groups and scoring offers. Over sixteen permutations per feedback group, 14,752 and 14,704 of the 14,976 terminal sums changed.

Each of 30,000 draws per panel resampled whole paths supplying feedback, feedback groups, scoring groups and scoring paths. Scores were paired within draws and procedures refitted for each distinct combination of source multiplicities. The design has few clusters. Even a precise estimate for a single control could not certify precision for an interaction across generations and lineages.

## Reproduction and numerical incident

The [initial run](precision.json), committed at `0aa1d19`, averaged each predictor first. Its pooled U in the first panel differed by about 6.13 × 10⁻¹⁰ basis points from the independent scalar result. Among 84,600 offer and journal combinations, 7,135 exact means were halfway between integers. In eight cases rounding the two intermediate floating-point means moved the result to a neighboring integer. The [corrected calculation](precision.py) adds integer terms across both predictors and blocks and rounds the single rational mean to the nearest even integer on ties. The archive records the eight changes including both integer values. The direction of every comparison was unchanged.

Run `python -B precision.py` for the full crossed analysis and `python -B -S check_precision.py` for the separate scalar calculation of the points. Use the repository root and its `src` on `PYTHONPATH`. The [tests](test_precision.py) compare both point calculations to twelve decimal places and rerun the interval calculations. The scalar check does not verify the bootstrap independently. The [first output](precision.json) is preserved for comparison and superseded by [precision_exact.json](precision_exact.json). The earlier seven-year study is unchanged.
