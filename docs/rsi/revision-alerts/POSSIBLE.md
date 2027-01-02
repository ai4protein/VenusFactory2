# Could the forecasts reach the required margin?

This is a supplementary diagnostic for the [predefined comparisons](HYPOTHESES.md).
We specify it before writing the first proposal. It does not change a
comparison, a cutoff, the eligibility decision or any rule for stopping.
Run it on the frozen, independently replayed forecasts before computing
the outcomes of the evaluation targets. Score every prespecified comparison
even if a required margin is out of reach.

An equation can change without changing a decision. A different decision
can give the same forecast. Even when two forecasts differ, the change in
loss can be too small to meet a prespecified margin under *either* outcome.
These cases matter when interpreting a failure to detect improvement.

## Range for one comparison

Consider the 50 comparisons with a point threshold of 0.002 in each field.
These include 12 for learning (RQ3), eight for decision quality (RQ4),
two for credit, nine comparisons with fixed forecasts and 19 for succession.
Only the point threshold is considered here. Other requirements include
confidence bounds, slopes and changes between successive drafts.

For target i, evaluate the signed contrast under both possible labels.
Use the same label for the paper in all nine writing blocks and all arms.
First sum the nine differences in integer millionths to get `a_i` for
label zero and `b_i` for label one. The smallest and largest possible
estimates on n papers are

```text
lower = sum_i min(a_i, b_i) / (9 n 1,000,000)
upper = sum_i max(a_i, b_i) / (9 n 1,000,000)
```

Each endpoint is attainable for this one estimate if any assignment of
binary labels is permitted. Each paper may take whichever label achieves
that endpoint. Allowing a different label for each writer would exaggerate
the possible range. As a second check, write the loss difference for two
forecasts p and q as (p − q)(p + q − 2y), with 0 ≤ p, q ≤ 1. A single
paper contributes a constant plus a coefficient times y. Add the negative
coefficients to the sum of constants for the lower bound and the positive
coefficients for the upper bound. For A and T subtract the respective loss
differences. Verify the two calculations agree in integer units.

Report how many papers have the same contribution under both labels, how many
contribute zero under both labels, and how often the compared probabilities agree. For A compare both C and D, and
for T both K and D. Equality of the two gains on average need not imply
identical forecasts in every writing block. For the 50 comparisons, report
the pair counts across blocks separately from the paper counts.

## Interpretation

When the largest possible estimate is below 0.002, no assignment of
outcomes on the same papers can make this comparison pass. Use integer
units, retaining equality at the threshold. Otherwise the point margin is
attainable in isolation. Attainability does not imply that the observed
labels favor the change, that all comparisons can succeed together, or
that any uncertainty criterion is met. The range depends on these fixed
forecasts and these papers. It is neither a confidence interval nor a
limit on the capacity of a model in a future study.

Record the ranges before releasing the outcomes. Then check that every
reported point estimate lies in its own range. Keep all failed comparisons
and all uninformative pairs in the denominators.
