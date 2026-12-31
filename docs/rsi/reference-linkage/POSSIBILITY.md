# Necessary conditions before opening the answers

This diagnostic extends the [earlier support check](../adaptive-audit/SUPPORT_LIMITS.md) to the crossed design. It was specified after the review population, capacity and support allocation were known. It uses no terminal questions or model-generated programs when specifying what to measure. It cannot remove a contrast, change a threshold, add a revision, select a controller or stop scoring.

## Cancellation within topics

A ranking polynomial induces a fixed ordered list for each terminal question. Dropping an additive constant and dividing the nonconstant coefficients by their positive greatest common divisor leaves the order unchanged. Combine only polynomials equivalent by this test. Further exact or approximate equivalences among rankings would make our upper limits more permissive.

For each writer and support history, take the six placements and five choices in each. For a single installed ranker, count its selection 30 times. Apply the signed coefficients of each [prespecified difference](ANALYSIS.md) to these counts. Keep the immediate tie comparison as a known difference in counts. It is measured directly on support.

Let c(r) be a signed count for ranking function r, after adding the histories of one topic using any nonnegative integer weights. Let f be the weighted difference of known tie counts. Each terminal journal in the topic is shared by every history and writer. Thus the same mean utility u(r) applies to each occurrence of the function, even after resampling journals. The numerator before normalizing by 30 times the total cell weight is

```
f + sum_r c(r) u(r).
```

All signed counts sum to zero across functions. No reciprocal rank can be smaller than 1/12 or larger than 1. A necessary upper bound is therefore

```
f + (11/12) sum_r max(c(r),0).
```

Cancel the signed counts before maximization. For instance, if two different histories exchange the same two rankers under equal weights, the net difference is exactly zero for every possible journal sample in this topic. Combining independent maxima per history would miss this constraint.

## Applying the criteria

Compute this bound separately within the two topics and combine by equal weights. Repeat after omitting each writer jointly across topics and each support history within one topic. The ceiling after deleting a terminal journal is unchanged because the remaining unknown utilities are still in the same interval. On each of the 50,000 specified draws, combine the signed counts under the sampled writer and history multiplicities. The journal sample cannot raise the ceiling. The writer-only and writer-plus-journal bounds are therefore identical, and the journal-only bound equals the pooled point ceiling.

Every realized difference must be no greater than its bound on the same draw. Thus the lower order statistic of those differences cannot exceed the lower order statistic of their bounds. Apply the original sign, omission and magnitude requirements without relaxation. Failure means no assignment of remaining labels could meet all the criteria. Passing gives no evidence of a gain and is not a power calculation. The arithmetic permits values that may be incompatible across functions, topics, draws and contrasts.

## Records

After all actions have been verified, run `possibility.py --record EVALUATION_SHA256` and `--verify` with the same hash in a fresh process. Commit `coefficients.json` and `possibility.json` before any endpoint access. The former stores sparse integer counts and known tie counts. All indices start at zero. The latter stores exact rational point ceilings and lower-tail ceilings in common integer units. Check all 34 comparisons against the observed scores after opening the evaluation panel.
