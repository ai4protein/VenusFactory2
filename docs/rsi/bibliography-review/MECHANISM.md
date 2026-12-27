# Reconstructing the cost of a changed decision

This analysis was added after inspecting the first two development panels. Its purpose is to explain how the fitted review policy changes decisions. The descriptive comparison is conditional on the offers, evidence and earlier decisions already observed. It supplies no additional independent evidence for the [checkpoint tests](CHECKPOINTS.md).

## Which error was corrected?

For every lower episode with a delivered ranking, preserve its four differences in hits, starting rule and prefix of completed episodes. For every upper offer preserve the proposed strategy, its incumbent and all previously completed offers in that line and branch. Apply four rules at each of these opportunities.

| Policy | Rule used on this opportunity |
|---|---|
| actual | Calibrate the applicable prior on earlier complete comparisons |
| prior | Use the same applicable prior without recalibration |
| fixed | Use the initial default with no recalibration |
| adaptive | Calibrate the initial default on the same earlier comparisons |

At the upper level the applicable prior belongs to the last retained strategy. At the lower level it belongs to the submitted program and starts anew in each panel. These are immediate policy comparisons. The three alternative judgments do not replace the incumbent, alter the next question or refit the ranking. Complete the rejected proposals off the assigned path in all cases. A future evaluation of policies making their own series of installations needs different histories.

Given the observed proposed-minus-incumbent hit differences a, b, c and d for the preliminary, trial, monitoring and follow-up windows, the admissible returns are 0, b, b+c and b+c+d. The first window uses the incumbent in every case. Define the retrospective upper bound as the largest admissible return. For the first vote, entering has value b+max(0,c+max(0,d)). For the second, installing has value c+max(0,d). At the last decision the value of keeping is d. At a reached decision the loss is the absolute value of a missed positive or accepted negative option. Use zero for a tie.

Hence the sum of six decision costs plus observed return equals the upper bound on each offer. The change in hits due to fitting equals the sum of the six prior costs minus the sum of the six fitted costs. Report all changes of final action, including those with unchanged payoff. A reduction in one cost can accompany an increase elsewhere. A policy that refuses early has fewer opportunities to reverse. Always report the number reaching each vote.

## Numerical tables

With the [environment](README.md) configured and a verified numerical archive available, run the following from the root.

```sh
python -B docs/rsi/bibliography-review/audit_tables.py /path/to/numeric-archive /path/to/new-folder
```

The output includes an index with a digest for each CSV. The writer refuses to replace a changed table. Missing entries are empty. Every development table counts shared G1 once. Lines and positions are zero based, generations and episodes one based.

| File | Unit and interpretation |
|---|---|
| requests.csv | One scheduled request. Count total input and output once. Cached and reasoning entries are subsets. Unknown model or effort is indicated by a zero observation flag. |
| baselines.csv | One comparison per year and fixed ranker, with hits, slots, reachable references, recall, fifth-place ties and expected hits from uniformly sampled lists. |
| histories.csv | One assignment. Forced hits use each proposed ranking on all blocks. Reviewed hits follow its lower decisions. Incumbent hits include its own lower decisions. Assigned hits follow the additional upper decisions. The change is assigned minus incumbent. |
| votes.csv | One decision path under one policy. Stage differences, six losses and realized differences are integer hits. Each stage has the same number of slots within a comparison. An unoffered upper opportunity has blank gains and action. |
| checkpoints.csv | Mean outcomes per hundred scheduled slots at the frozen checkpoints. Profile is the main specification. All other variants are sensitivities. |
| contrasts.csv | Each of the 28 [directional differences](PRECISION.md) by variant of the bank and source of the program, with ranges after removal of a line or one evaluation block. These ranges use fixed predictions. |
| factorial.csv | Eight combinations of the ranking, weight update and review rule, in that order. A one selects the later version of a module, zero its initial version. Effects use the initial cell as reference. |

Never sum the votes across the four policy rows, or count shadow decisions as independent outcomes. For a comparison across years convert the annual total to hits per hundred scheduled slots, including the preliminary windows and unfilled slots. Pooling all hits gives the earliest year ten times the weight of the last. Upper gain measures replacement of a specific incumbent. It cannot establish better ranking against the common reference. The absolute comparison on identical test questions addresses that distinct issue.
