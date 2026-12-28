# Testing whether the identity of selected papers matters

This additional diagnostic was set after seeing the 40 pool counts
and before opening the annotation index. Keep the five original
[advance criteria](PROTOCOL.md) unchanged.

## Conditioning on the outcome of the decision

The centered error contrast is also a supervised association. For a
column r and binary label y, its contribution on a correctable pool is

    sum_unread y (r - mean_unread r) / number of overlooked positives
    + sum_read y (r - mean_read r) / number of admitted negatives.

Thus the reassignment in the original design removes within-set
rank-label information, some of which a generic learner can use.
A second control preserves every rank and label as well as how many
positives the parent selected. For each historical pool enumerate the
28 two-paper sets in lexicographic order, keep all sets with the parent's
actual yield (including its own) and draw one uniformly. Recompute the
same contrast relative to the simulated choice. Apply the same half-step
to the original parent. Use a single Python Random generator per history,
initialized separately at each of 32 seeds from 620000 to 620031. Repeat
the draws in chronological pool order, including uncorrectable pools.
Report the fraction of selected sets changed, changes to subsequent lists
and the gain over the mean of these controls.

This control uses labels to sample past choices and cannot be deployed.
A difference can reflect the geometry of the actual parent ranking as
well as the value of conditioning on what was selected. Also use each
of the other six parents' feedback in turn and average their performance,
in addition to retaining the specified cyclic peer.

## Limits on advancement

The feasibility screen can pass if a simple method alone beats the
strongest single ranker. Require additional evidence before a claim about
the specific value of parent feedback. Report differences against the
strongest fixed ranking, historical selector, supervised method, average
other parent and simulated choice control separately. If the editor cannot
beat these alternatives, an improvement relative to shuffled outcomes
alone provides insufficient evidence of a personal learning mechanism.
Even winning all comparisons here would only support a further experiment.
It would not establish that the method for revising a ranker has improved
over generations.
