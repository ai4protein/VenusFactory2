# Did the adjustment get larger, or less useful?

This is an exploratory analysis of the [published forecasts](../RESULTS.md).
We knew the outcome totals, the five trajectories and the decline in
adaptation gain before designing it. The 230 manuscripts, 12 writing blocks,
options, programs and 50 original criteria remain fixed. No new writer,
outcome or assessment sample enters this analysis.

## A comparison of two probabilities

For the same outcome y, let b be the starting probability, p the alternative,
d = p − b and e = y − b. Average over the same manuscripts and writing blocks.
Use four quantities.

| Symbol | Calculation | Interpretation |
| --- | --- | --- |
| s | √mean(e²) | Root mean squared error before the change |
| m | √mean(d²) | Root mean squared change in probability |
| a | mean(ed) / (s m) | Alignment of the changes with the errors |
| G | mean((y − b)²) − mean((y − p)²) | Reduction in Brier loss |

Expanding the two squares gives

**G = 2 s m a − m².**

An adjustment can point towards the outcome on average and still be too large.
For m > 0, improvement requires a > m / (2s). Alignment is an uncentred
cosine. It accounts for direction and relative weighting across cases. It
is neither a fraction of correct signs nor a correlation of centred values.
The magnitude m is in probability units. A difference of 0.01 in m is one
percentage point of root mean squared movement.

For C to D and the two comparisons with an average forecast, also evaluate
the arithmetic midpoint (b + p)/2 without rounding. Its gain over b is
G/2 + m²/4. This single scale illustrates the role of magnitude. The
comparison became of interest after seeing the original results. It does
not establish an optimal scale or a new policy. For discrete choices a
midpoint need not be available and we give no such estimate.

## Pairs and histories

| From | To | What differs |
| --- | --- | --- |
| C | D | The entire correction after four observations |
| position | D | The observed outcomes versus averaging over the 16 patterns with position weights |
| uniform | D | The same comparison with equal weights |
| prefix | J | The adviser versus choosing by the lowest earlier loss on the same menu |
| M | J | The adviser's full memory versus setting both credit values to zero throughout |
| H | J | The new credit rule versus the first draft's rule with current choice scores |
| D | E | Transferring control versus directly using the latest adjusted draft |
| F | E | Transferring control versus leaving the G1 reviewer in charge |
| N | E | The active reviewer's memory versus zero credit throughout succession |

Here `position` and `uniform` refer to the [averages of forecasts](../OBSERVATIONS.md).
In particular, `position` is **not** the single position-specific baseline
in the original comparison. [Review paths](../HYPOTHESES.md) reuse the
same offers and terminal outcomes. A changed action can have an identical
probability. This analysis measures probability changes, not action counts.
A full change of review procedure can affect subsequent options as well as
the last decision.

Show the 15 distinct generation and feedback combinations. For each pair
compare successive generations on the correctly paired path, G5 against
G1 and G3, and paired G5 against displaced, withheld and exchanged-order
G5. Use later minus earlier gains, or paired minus comparator gains. G1
is shared across paths.

## Accounting for a difference in gain

Consider f(s, m, a) = 2 s m a − m². Start at the reference triple and
substitute the three new values one at a time. Average the increments for
each variable over all six substitution orders. The three contributions
add to the observed difference in gain. The calculation divides interactions
equally among the variables involved. We also compute the contributions
directly by expanding the product. For the contribution of s this gives

2 Δs [m₀ a₀ + (m₀ Δa + a₀ Δm)/2 + Δm Δa/3].

Use the same expression with the roles exchanged for the other two
variables, subtracting Δ(m²) from the contribution of m. These hypothetical
substitutions are arithmetic. The three quantities can change together
when a writer edits a single function. They cannot identify which part of
the code caused the change or why an author chose it.

If there is no movement, G and m are zero and a is undefined. Keep the
gain and report the absence of a decomposition. Do not turn an undefined
alignment into zero. Report how many resamples have zero movement in
either group. Suppress a factor interval if any draw has undefined alignment.

## Data and uncertainty

The [released monthly losses](../cells.csv) and [average-forecast losses](../response_cells.csv)
give both losses for every pair. Only the sum of squared probability
differences is added for each month and writing history. Compute these
sums from the already committed forecasts using their original integer
thousandths. No individual outcome enters that calculation. Use only the
three original records for the calendar, terminal probabilities and
probabilities averaged over earlier outcomes. Verify their digests and
the exact assignment and order of the 230 manuscripts. Retain the same
month indices, including the last group of one, as in the [public release](../README.md).
For a group of one, the two published losses already determine the squared
distance between its probabilities for a binary outcome.

For each cell verify nonnegative integer totals in the feasible range,
the parity of the reconstructed inner product and the Cauchy–Schwarz bound.
For each pair recompute s, m and a **after pooling** the sums. The residual
inner product in millionths is half the sum of the reduction in loss and
the squared movement. Do not average cell cosines.

Repeat the [original crossed resampling](../HYPOTHESES.md) of writing
blocks and first-publication months with 50,000 paired draws, seed 331701.
Use a second calculation with the same writer draws across comparisons
within each draw and runs of three observed months, seed 331702.
Report two-sided 95% pointwise percentile intervals for gain differences
and their three components. Include levels of the gain, movement,
alignment and, where defined, midpoint gain. Retain the original order
test's 97.5% intervals in its own report. These descriptive intervals
do not replace those tests. Multiple comparisons share the same
manuscripts, a single source and a common observation library.
