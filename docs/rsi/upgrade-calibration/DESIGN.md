# Can the upgrade rules respond to a detectable benefit?

This exploratory check follows the [external evaluation](../feedback-operator/results.md). Those two assessments are spent. No result here may be counted as independent confirmation, used to replace their endpoints, or used to select a new test set. No additional model calls are scheduled.

## Restricted input

Use only the parent and three candidate losses in packets 1–24 and columns 1–50 of each existing assessment. Materialize a separate copy of these slices and the 12 × 5 retained rules before fitting any model. Neither the comparison code nor the code that computes the diagnostics takes full matrices as input. A loss difference is the parent's raw cost minus the candidate's, divided by 160, in basis points. Use the mean over the first 20 columns rounded to nearest even for the historical feature h.

For each of the 12 parent paths, the two packets at indices p and p+12 supply six offers. The next 30 columns form ten consecutive triples (x,y,z). Exclude the entire test path and the entire test triple from each fit. This leaves 11 × 9 × 6 observations. Evaluate the six withheld offers, giving each of the 720 observations exactly one prediction per method. There are no untouched subjects here. The same candidate occurs in other triples and the same document group is seen in other paths.

## Decision and controls

Use the [same branches and units](../feedback-operator/supervision/PROTOCOL.md). For a refused trial the gain from switching is y plus z when x+y>0 and y otherwise. For a continuation it is −z and for a withdrawal it is z. Only h and x are available before trial. The two review decisions additionally observe y. A change must have strictly positive estimated net benefit after subtracting the cutoff. Unsupported cells retain the original action.

For each G1–G5 rule record predictions from the original fit, the same fit with zero cutoff, minimum support one, and both adjustments. Also replace training benefits by either +100 basis points or 100 times sign(h), holding contexts fixed. Use these two signals with original and zero cutoffs. The planted outcomes are artificial and excluded from observed gains. For a constant signal, the support requirement and the strict inequality fully determine activation.

Use a displaced outcome control on training data only. Rotate the 11 remaining paths and nine remaining triples separately by one position in ascending order with wraparound, keeping the six offers together. For each refusal transfer y,z and recompute gain using the recipient's x. For reviews transfer z only. Keep the original branch, h, x and observed review y. Apply both original and zero cutoffs. This is a fixed negative control, without a randomization P value.

Fit a branch mean and a mean by sign of h with 20 pseudo-observations at the branch mean. Add a reference using the sign of x+20h for admission and x+y+20h for retention after a trial. As for the learned procedures, a newly permitted trial uses the original continuation criterion. For each real method report the average savings over all 720 opportunities and the sum by branch, count changes by path, and compare with the expected return from switching the same number at random within that original branch. This benchmark conditions on the number of switches observed in development and is descriptive. Unsupported cells predict zero for the squared-error comparison. Include zero prediction as a reference. No comparison selects a winner for deployment.

## Stability across document groups

Regroup the 30 columns into six disjoint blocks (x,y1,z1,y2,z2). Fix the initial action using x and y1. For refusals, compute the return from a trial on each successive pair separately using the same x. For reviews compare signed z1 and z2, keeping the original branch fixed. Report pairs with matching nonzero signs, opposed signs, or either zero. Report half the mean squared difference and the population covariance. Use the odd and even columns among the first twenty to assess stability of h before rounding. These are measures of agreement across publication groups, without assumptions of independent noise.

## Interpretation

With 12 paths and 10 triples, the earlier four-standard-error lower bound cannot be positive if fewer than eight paths have nonzero changes in mean cost. For k paths and m triples with nonzero mean changes, Cauchy–Schwarz gives a squared relative standard error at least (12−k)/(11k) + (10−m)/(9m). This bound concerns these development groups alone. An upper limit calculated from it is a necessary condition, never a prediction of future significance. Report the realized lower bound as well as this structural limit against the unchanged rule. For the same comparison report the range after removing a path or triple. Shared groups, repeated paths and exploratory controls preclude confirmatory inference.
