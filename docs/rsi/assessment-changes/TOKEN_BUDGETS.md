# What could a reader use at a common token budget?

The [writing protocol](WRITING.md) gives the authors the same number of calls and the same limits. It does not fix the number of tokens used. For example, by the end of G2 all three conditions had made 12 new calls each. G2 alone used 418,542 total tokens with paired feedback, 367,186 with displaced feedback and 353,749 with feedback withheld.

We specified this descriptive comparison during G3, after observing spending in G1 and G2 and before evaluating any later manuscript. It makes no change to the [primary contrasts and decision criteria](HYPOTHESES.md). It asks which completed version was affordable at a common recorded token count. We cannot know what an author would have written if given a smaller limit.

## Which version is available?

Start from the same G1 in each of 12 writing blocks. Consider paired, displaced and withheld feedback. The separate change of order shares its first three versions with the paired path and is outside this comparison. For each path count the **additional** tokens for G2 through G5, including every failed attempt. Report G1 costs separately in the study accounting. The common starting version costs the same within each block.

Measure tokens in two ways. The first counter uses total tokens from the receipts. The second uses output tokens alone, which removes direct differences in the length of the input. Never add cached input to input or reasoning output to output. If a relevant count is missing, omit that entire counter and report the omission. Neither counter measures price, time or hardware work.

For a given counter let `c(g)` be the cumulative additional cost through generation `g`, with `c(1) = 0`. Define `H` as the maximum of `c(5)` across all 36 paths. For an integer allowance `t` between 0 and H, use the last checkpoint whose cost is at most t. Count a checkpoint at exactly its completion cost. With equal costs use the later checkpoint. The original fallback applies to an invalid submission. The procedure never skips an expensive attempt to reach a later one. It makes no use of a partial answer or any outcome in selecting a checkpoint.

The table `budget_curve.csv` uses inclusive ranges of t. Within each range it gives the number of blocks at each checkpoint, the total additional tokens in the completed prefixes across blocks, and mean C, D, A, J and E over the 12 blocks and 230 manuscripts. Unused tokens stay unused. At H all conditions must recover their published G5 results.

## Averaging across possible budgets

The uniform average gives each integer allowance in this observed range the same weight. It describes the entire curve for a specified range, without estimating the distribution of readers' budgets. A slow, expensive last draft can set the endpoint. We publish every step so that the dependence on this choice is visible.

For each block the weights of G1 through G4 are `c(g+1) − c(g)`. The weight of G5 is `H + 1 − c(5)`. Divide by `H + 1`. An independent calculation sums the widths of intervals of constant decisions. The methods must agree exactly before division.

In `budget_gains.csv`, compare the paired path with each control and separately with the starting version kept throughout. Positive values favor paired feedback. Subtract its loss from the reference loss for **C** (before correction), **D** (after correction), **J** (advice on common options) and **E** (succession). For **A**, subtract the reference adaptation gain from the paired gain. Since A equals C minus D, the improvement in D minus the improvement in C must recover the difference in A. Count the blocks with a positive average and the allowances for which the mean difference is positive, zero or negative.

Use the same 50,000 paired draws of writing blocks and first-publication months as in the [main analysis](HYPOTHESES.md). Keep costs, assignments and H fixed. Recompute the denominator from the number of manuscripts in resampled months. Report pointwise 95% percentile intervals on the averages. Each curve reuses the same forecasts. Allowances are not independent observations. The observed cost of writing a revision can itself depend on feedback, and equal ceilings leave different amounts unused. This comparison cannot identify a causal effect holding realized computation constant.
