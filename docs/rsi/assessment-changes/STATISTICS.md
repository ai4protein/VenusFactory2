# Reading the monthly decision counts

The [comparison plan](HYPOTHESES.md) fixes the estimands and intervals. The inputs to the public calculation are sums by initial publication month and writing history. The months are ordered from 0 to 21, without actual dates. One additional group labeled `reduced` omits every manuscript whose four earlier cases include the most frequently reused one. Do not include that group in the main average. The same 230 targets are assessed by every writing history.

## Reading the files

| File | Contents |
| --- | --- |
| `cells.csv` | Sums for one reference row and 180 writing histories per month, plus the reduced sample |
| `transitions.json` | Counts and gain sums by earlier and later action, with a separate table of who reviewed and who forecast the final manuscript |
| `trajectories.json` | Generation means, error counts and conditional rates. Shared versions appear on each relevant path |
| `scores.csv` | The 15 distinct combinations of feedback history and generation, including a single G1 |
| `estimates.csv` | All linear contrasts with bounds, the count of positive writing blocks and, where applicable, a criterion |
| `actions.csv` | Counts and changes in mean loss by action transition |
| `statistics.json` | Criterion decisions, uncertainty, sensitivity, error-specific checks and independent replay counts |

`cells.csv` uses one row called `fixed` for the basic and richer regressions, position and pooled rates, persistence, average, fast and slow updates and the four-observation estimate. This row also stores costs for keeping, installing, returning if possible, selecting on the prefix and the hindsight best available option. On program rows the number between `edition33-` and the history is the zero-based writing block. `shared` denotes the first proposal. `swapped` starts at the fourth draft. Blank cells mean the field is not applicable. Observed counts of zero are written explicitly.

The unit of a loss, realized gain or regret in the monthly table is one millionth of a Brier unit. A, the reduction in loss after seeing the observations, can be negative. The suffixes 35 and 53 on J indicate the generations supplying the choice and credit rules in that order. The counts with prefixes `J_` or `E_` record terminal use of an action, availability, opportunities to improve or worsen the loss, and realized errors. Only those with `cost_` or `regret` measure loss. A cost column accumulates excess loss on the indicated error event. Each manuscript outside that event contributes zero. Missed installations and missed returns can overlap. Wrong keeps count their union. Report counts and rates with their own denominators. The numerator of a conditional error rate is zero when the action is absent, and the rate itself is undefined.

For example, the primary change in J is the sum of common-choice losses at G1 minus the corresponding sum for paired G5, divided by 2,760,000,000. This converts 230 manuscripts, 12 writing blocks and millionths into a mean gain per manuscript. The primary A comparison uses G5 minus G1. In `actions.csv` the mean for a transition divides its gain by that transition's count, while the contribution divides by the number of all paired evaluations. A transition with no observations has no conditional mean. Matrices in `transitions.json` place earlier choices in rows and later choices in columns. In the version matrices rows indicate the incumbent at the final choice and columns identify the installed forecaster after the choice. The first slot can stand for the expert fallback if G1 failed.

## Reproduction

Use the repository environment with NumPy from this directory. The simulation tests can be run without a provider, XML or real trial outcomes.

```sh
python -B -m unittest -q test_monthly test_public_scores
```

For a completed series, compute the SHA-256 of `statistics.lock` from this checkout and use it to verify the archived public analyses.

```sh
python -B report_scores.py --public "$STATISTICS_SHA256"
```

The [main calculation](crossed_intervals.py) weights a block and month by how many times each was sampled. The [second calculation](recompute_intervals.py) expands every comparison independently and samples the rows and columns with duplicates. Both use the prescribed PCG64 streams. Pairing must be preserved across arms and generations. Both methods use all manuscripts in a sampled month, including in repeated months. The secondary circular sample draws eight three-month runs with replacement and truncates the concatenated sequence at 22 months. All point estimates, interval bounds, sensitivity analyses and decisions must agree within the specified checks. The reporting layer rounds numbers to 12 decimal places after testing. Changing the number of displayed decimals cannot change the criterion decisions.

With the original private archive, `python -B report_scores.py --check "$ANALYSIS_SHA256" "$OUTCOMES_SHA256"` also rebuilds the tables from the individually committed forecasts and binary outcomes. The public aggregates allow the resampling and decision criteria to be recomputed without those private files. They permit checks of transition margins and total contributions. They do not independently reconstruct the identities or the exact matching of two actions within one article. Months can be small. These aggregates should not be interpreted as providing a formal privacy guarantee.
