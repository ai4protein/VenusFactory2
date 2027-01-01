# Could the chosen forecasts ever meet the planned criteria?

Two reviewers can use different equations yet almost always make the same
choice. Even the most favorable observations might then be insufficient to
separate them by the [specified margin](COMPARISONS.md). We check the size
of the possible contrast before using the final four flags in each journal.

This diagnostic was specified during G2, before any G3 request and before
opening the assessment data. It applies to all 37 primary contrasts in each
of the two Europe PMC tasks. It does not extend the external protocol.
Retain every contrast and apply every original test, including tests known
to be unattainable. No estimate may change the writing budget, the result
of a decision or the standard of evidence.

## Exact range of a point estimate

Condition on all written programs, support observations and decisions.
The last four forecasts are fixed at the fourth decision. A Brier cost
for probability p and an unknown binary flag y is

```text
(p − y)² = p² + (1 − 2p)y.
```

The first three decisions have known costs. Each term in a contrast of
average losses is therefore a constant plus a linear combination of the
four unknown flags in its journal. Calculate these expressions using the
same integers as in the [score tables](MEASURES.md), including the factor
of ten for contrasts and the different weighting of decision and terminal
costs. Check the expression independently on every one of the 16 possible
ordered sets of flags, using the recorded action and prediction at each step.

All arms, blocks, generations and repeated uses of a journal share the
same four flags. For a given contrast, sum the coefficients across all
12 blocks **before** maximizing or minimizing in that journal. Add the
positive coefficients to the constant for the maximum, or the negative
coefficients for the minimum. Sum over journals and divide by the original
denominator. Both endpoints are attainable if any binary flags are possible.
A maximizing assignment for one contrast may not maximize any other.

## Upper bound on a lower confidence endpoint

Use the original 50,000 paired block and journal draws, in their original
order. For each draw, sum over the sampled blocks with multiplicities
and maximize separately for each journal as above. Include every copy of
a sampled journal with the same maximizing flags. Each draw's true contrast
is bounded above by that draw's maximum. The 2.5th percentile of these
maxima therefore bounds the original lower endpoint from above, by
monotonicity of the ordered observations and linear interpolation. Unlike
the exact point range, this bound may be loose because the most favorable
flags can differ between draws.

A required gain of at least 0.002 cannot be achieved if the largest possible
point estimate is below 0.002. A strictly positive lower endpoint is ruled
out if the bound is at most zero. For noninferiority the corresponding
boundary is −0.002. Use the exact integer and rational values, without
rounding at a threshold. A single impossible requirement precludes its
entire family. The reverse implication does not hold.

Once both numerical implementations agree, record the ranges and bounds
before releasing the terminal observations. After grading, check that
each actual estimate and lower endpoint obey its bounds. Report the
results alongside the original comparisons. A narrow range characterizes
the forecasts made in this run on these journals. It does not show that
other programs or tasks could never improve.
