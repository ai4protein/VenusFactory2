# Reading the public tables

The files below contain counts and paired estimates derived from grouped records. [The assessment plan](ANALYSIS.md) remains the basis for all conclusions. The [change to the local client](TOOL_EVENTS.md) motivates the two descriptive cohort columns. Analysis does not exclude failed deliveries.

## Before grading

The first four tables require the independently checked decision record. The program refuses to create them if a target release is already present. The later check can be repeated from a completed archive.

| Table | Rows | Interpretation |
| --- | ---: | --- |
| `offer_counts.csv` | 26 | Available offers and repetitions of the ranking rule, four review functions and whole program, by generation, arm and six-block cohort. A G1 draft is shared. Repetition is measured against earlier valid programs in the same history, including G0. |
| `early_agreement.csv` | 324 | Controlled restarts against G1 on the same menu. Compare ranking actions, ranker indices and lists on turns 2–5. For S, compare transfers and reviewer indices on turns 1–4 and count episodes with identical sequences. |
| `last_transfer.csv` | 6 | Final transfers on the evolving path. There is no decision remaining to be affected. |
| `early_bounds.csv` | 64 | Absolute upper limits from pairwise top-16 overlap. The minimum column identifies contrasts that need a point change of at least 0.005. All other tests still need a strictly positive change. |

Here and below, `same` is ProGene plus DrugProt and `other` is GENIA. A writer block has a shared first generation and subsequent arms with matched, displaced or withheld teaching reports. The `source` column identifies the writing history of the decision function. The `menu` column identifies the history supplying the ranking offers. A blank field means the measure is inapplicable.

## After grading

| Table | Rows | Interpretation |
| --- | ---: | --- |
| `contrasts.csv` | 64 | Paired estimates, joint 95% intervals, adjusted lower bounds for each resampling scheme, ranges for each single omission, the author sensitivity, the two client cohorts and direction counts. |
| `generation_means.csv` | 36 | All generations and changes from G1 and G2, by panel, writing arm and measure. |
| `menu_means.csv` | 144 | Controlled restarts split by offer history, including own menu, both other menus and turn five alone across all menus. |
| `choices.csv` | 324 | Counts, legal alternatives, decision errors, ties, hit changes and review votes, grading separately by delayed and target checks. |
| `transition_summary.csv` | 432 | Adjacent and G1 to G5 changes in error class in controlled restarts. The subset with the same legal menu is nested within the full comparison. |

The trajectories use fractions, with 0.01 equal to one percentage point. S varies the succession rule, F fixes the ranking reviewer, Z withholds past evidence from that reviewer and L is F minus Z. Each uses turns two through five. N is the evolving ranker in charge and D is the latest valid submitted ranker. G0 is the starting program. Absolute precision, paired effects and their limits have different meanings. The three direction counts under `pairs` count writer-by-pair instances. They do not represent independent draws. Each of the two six-block estimates gives equal weight to journals and averages over all its writers.

The `native` rows of the decision table refer to individual turns of the evolving method. Other rows refer to the revision applied to a complete restart and pool counts across menus and turns. The delayed and target rows grade the same actions. Hit changes use keeping as reference. Shortfall uses the best legal option as reference. Both use numbers of hits, with two positions per delayed check and sixteen per target list. [The error definitions](DECISION_ERRORS.md) distinguish a harmful move from one that misses a better move. A corrected error becomes optimal. A newly introduced error was previously optimal. A change of error type leaves the number of errors unchanged. The unaggregated cross-tabulations in `diagnostics.json` preserve the individual classes.

## Reproduction

Run in this directory on an unmodified checkout with LF line endings. Replace the three uppercase arguments with SHA-256 digests of `authoring.lock`, `review.lock` and `results.lock` respectively. The first three checks use the Python standard library. The final one needs NumPy. These commands neither call a model nor open a source article.

```sh
python -B -S verify_usage.py AUTHORING
python -B -S analysis_tables.py --check-scope REVIEW
python -B -S analysis_tables.py --check RESULTS
python -B verify_inference.py RESULTS
```

The [decision check](verify_decisions.py) verifies both margins of each error transition, both grading sources for each evolving choice and conservation of counts. It checks 810 agreement rows and 1,566 decision rows per panel. The [table reader](analysis_tables.py) reconstructs the 32 contrasts from 567 trajectory means for each panel and for the restricted sample. It confirms their point estimates against journal cells and checks the reported group decisions. The second implementation of inference checks the resampling calculations. None of these public checks reproduces the original model service or observes an article.

The first synthetic perturbation test tried to decrement an absent action key. Counts with zero occurrences can omit a key. The fixture now decrements an existing keep and uses zero for an absent installation. The failed test log has SHA-256 `68592f52ada9fdf5b85b38df5114238958dee9a7b7f81d3568c3d668d66d47ce`. The six subsequent readback tests passed, including a change to one writer-by-journal cell and an omitted submission. Their log has SHA-256 `1bd75818353d9832b6fa5f2526e9a961459dd827aeec5c11e983b96541ccfce4`.
