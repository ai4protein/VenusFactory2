# Could the forecasts distinguish the strategies?

A writer can change all six equations and leave the same program in charge. A failure to distinguish two procedures can reflect their very similar predictions. This diagnostic asks whether the **fixed predictions** allow enough separation for the [planned comparisons](HYPOTHESES.md), before using any change on the 230 later manuscripts. It also asks whether two requirements that could each be met separately can be met together on the same manuscripts.

The diagnostic was specified during the second writing round. It extends [the earlier journal analysis](../evidence-availability/ATTAINABLE.md). It cannot change the writing schedule, analysis, thresholds, decisions, sample or service. Run it after [prediction replay](EVALUATION.md) and before computing changes on the later manuscripts. Publish aggregate bounds only. Score every comparison even if its criterion is impossible.

## One outcome per manuscript

For each of the 50 tests in the learning, decision, full procedure, credit and order families, compute the numerator for each manuscript and writing block twice. Evaluate the loss for an unchanged term and for a changed term. Both calculations use the already committed probabilities. One assessment applies to every procedure, block and comparison on that manuscript. Sum across all 12 writing blocks first. For a single contrast, the greatest possible estimate uses the larger of the two sums for each manuscript. The smallest uses the lesser. Divide both by 230 and 12 and convert to Brier units. The resulting endpoints are exact under unrestricted binary outcomes. No assignment of actual assessment terms is inferred. Record separately the number of manuscripts on which the summed contribution depends on the outcome.

Repeat the calculation for each of the original 50,000 paired draws of blocks and months. Give each sampled block its multiplicity before finding extrema. Multiply the extremes for each manuscript by its month's multiplicity, then divide by the actual number of sampled manuscripts and by 12. The percentile of the draw maxima bounds the actual percentile from above. The percentile of the minima bounds it from below. Use the linear percentile and confidence level of that comparison. Report both bounds for both endpoints. These bounds can be loose because the outcomes that yield the maximum may differ between draws.

A margin test is impossible if the maximum point estimate is below 0.002, or if the upper bound on its lower confidence endpoint is at most zero. For a positive endpoint use the latter check alone. For preservation the endpoint must exceed −0.002. For order, apply the margin and endpoint checks in both directions and require at least one common direction at both checkpoints. Test the boundaries before rounding. A possible result does not imply sufficient precision. The bounds concern this sample and the written procedures alone.

## Can two margins be met together?

Let X and Z be two gains on the same 230 outcomes. For a weight w between zero and one,

```text
min(X, Z) ≤ wX + (1 − w)Z.
```

For each weight the right side has an exact maximum obtained manuscript by manuscript. If that maximum is below 0.002, no single set of outcomes can give both gains the required margin. Minimize the maximum over the weight. This is a sum of maxima of pairs of straight lines. Its slope increases at the weights where the two conditional contributions for a manuscript cross. The minimum occurs at an endpoint or a crossing. Locate it by following the slopes in rational arithmetic. Verify the result by checking the value and the two one-sided slopes directly. This is a necessary condition. No claim of sufficiency follows from the absence of an obstruction.

Check every pair among the tests that require positive margins within each family. Also check all pairs among the union of the learning, decision and procedure margins. For order check the two checkpoints with both gains oriented toward the original order, then with both signs reversed. Report the number of pairs, the number ruled out and the tightest bound in each set. Use lexical order of the comparison names to resolve ties. Retain the exact weight and rational bound. Joint feasibility of a larger set, simultaneous confidence coverage and the probability of passing are separate questions.

## Verification

Check each manuscript's two hypothetical score tables with the second scoring implementation. Re-expand every contrast independently. Check the resampling calculation against a separate implementation using a common draw stream, and test the exact point and pair bounds on small exhaustive examples. Commit the ranges and their input digests before computing the actual later outcomes. After scoring, check that the observed estimates, confidence endpoints and conclusions respect the bounds. The private numerical ledger is required to regenerate the ranges. Public tables allow checks of consistency with observed results.
