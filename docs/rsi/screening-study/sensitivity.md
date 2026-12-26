# How often does feedback point in the wrong direction?

This **post hoc analysis** examines the 24 proposals in the feedback arm, including the six shared first proposals. It holds each proposal and its original parent fixed. It uses the [paired family gains](diagnostic.json) to ask how often a small group of families and the remaining families would favour different procedures. No rules, proposals or primary estimates were revised.

## Comparisons

The test set comprises 54 reviews in 25 families. Each family contributes its mean difference in recall between a proposal and its parent. For each proposal, we evaluated every subset of *k* families without replacement. We compared the mean gain in that subset with the mean in the other 25 − *k* families. The two means can have opposite signs, the same nonzero sign, or a tie on either side. An absolute mean gain below 10⁻¹² counts as a tie.

We matched *k* to the number of development feedback families in each generation and repeated the calculation with six families. We used the same subset for all six proposals in a generation. Each proposal receives equal weight, regardless of the number of subsets.

For a diagnostic decision, replace the parent only when the subset mean is positive. If the remaining families have mean gain *d*, the cost of retaining the parent is max(0, *d*) and the cost of replacement is max(0, −*d*). Each cost below averages **all** partitions, including zero-cost choices. Units are percentage points of recall. This simple decision isolates the information in a single feedback block. The trial itself used separate gate and audit cohorts for admission.

| Generation | Families | Subsets | Opposite (%) | Same (%) | Tie (%) | Mean cost | Cost from opposite signs alone |
|---|---:|---:|---:|---:|---:|---:|---:|
| G1 | 4 | 12,650 | 27.54 | 72.00 | 0.46 | 0.970 | 0.953 |
| G1 | 6 | 177,100 | 26.04 | 73.91 | 0.05 | 0.913 | 0.911 |
| G2 | 3 | 2,300 | 42.36 | 39.49 | 18.15 | 0.563 | 0.426 |
| G2 | 6 | 177,100 | 49.04 | 47.89 | 3.07 | 0.541 | 0.506 |
| G3 | 2 | 300 | 26.00 | 52.17 | 21.83 | 1.269 | 0.754 |
| G3 | 6 | 177,100 | 22.51 | 76.79 | 0.70 | 0.713 | 0.693 |
| G4 | 3 | 2,300 | 25.26 | 31.67 | 43.07 | 0.178 | 0.152 |
| G4 | 6 | 177,100 | 38.38 | 40.08 | 21.54 | 0.251 | 0.237 |
| All | Matched | — | 30.29 | 48.83 | 20.88 | 0.745 | 0.571 |
| All | 6 | — | 33.99 | 59.67 | 6.34 | 0.604 | 0.587 |

## Interpretation

The larger subsets yielded fewer ties. Across the 24 proposals, both agreement and disagreement became more frequent. Mean cost decreased in 13 of the 24 comparisons. The overall cost reduction came from fewer missed gains after ties. The contribution from strictly opposite signs increased slightly. Giving each procedure an equal chance after a tie instead of keeping the parent changed the overall mean costs to 0.682 and 0.602 points, respectively.

At G3 the cost fell by 0.556 points. About 89% of this difference came from the reduced cost of retaining the parent after a tie. For one of the six G3 proposals, the frequency of opposite signs rose from 24.00% to 38.80%. The effect of a larger group depends on the proposal.

In the original G3 comparison, five proposals lost recall on the two development feedback families and gained recall on the test families. The sixth tied on development. Among the 300 two-family subsets of the test set, 20 produced opposite signs for at least five of the six proposals at once. The original development families were **outside** this set of 25. The fraction 20/300 describes the fixed test pool. It is neither a significance test nor an estimate of the probability of the original outcome.

The units available for assessing transfer are 25 family groups and six proposal chains. The same families recur across all chains and generations. Within each generation the chains share one development feedback block. The number of partitions adds no independent observations. Increasing *k* also reduces the size of the comparison group. These results demonstrate sensitivity to the choice of families. They cannot isolate sampling variation from changes in review topics, proposal quality or the sequence of earlier decisions.

The [numerical supplement](sensitivity.json) contains each proposal's costs and direction counts, with ties separated by side. The joint count at index *j* is the number of subsets yielding opposite signs for exactly *j* chains. Run `python -B -m scripts.evidence_lab.screen_sensitivity` to verify both local locks, replay the archived diagnostic and check the saved enumeration.
