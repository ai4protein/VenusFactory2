# Can a correction help without the four outcomes?

A revision can add a constant, shrink a forecast towards a fitted rate or react to the kinds of papers in its observation set. A lower loss after the correction therefore need not mean the program learned from the observed **outcomes**. We separate these contributions for the standalone forecast. This diagnostic was specified during G3, after two writing rounds and before making forecasts for any later target. It does not alter the [primary comparisons](HYPOTHESES.md), writing procedure, sample or decision criteria.

## Same papers, different observations

Use the same four completed cases, their initial information, order and dates. Keep the same target inputs, fitted rates and program. Replace only the four earlier binary outcomes. For each of the 180 writing opportunities on each of the 230 later manuscripts, compute the corrected forecast for every one of the 16 possible binary vectors. Use the original [fallback](WRITING.md) at failed slots. For the vector that occurred, the forecast must match the committed D forecast exactly. Check the cold forecast as well.

Construct two forecasts that do not require the four outcomes. Each averages the **probabilities** from those 16 calculations. Averaging losses would also penalize variation between hypothetical samples.

- **Position.** Give observation i probability p_i of a change, using its own position-specific estimate B learned from the 82 fitting manuscripts. Give vector z weight equal to the product of p_i when z_i is 1 and 1 − p_i otherwise.
- **Uniform.** Give every vector weight 1/16. This is a sensitivity check, with no fitted probability in the weights.

Within each average, keep the program's rounding and clipping for all forecast calls. Use exact integer weights and round only the final average to thousandths, with halves rounded up. The independence assumption defines the weights for this calculation. The four observations may be dependent in practice. Neither weighting is asserted to give their true conditional distribution.

For each average record the fraction of cases in which it differs from the actual corrected forecast. Record the range of the 16 probabilities, how often that range is positive and how often each outcome bit could affect a forecast. For the last count, compare all eight pairs of vectors differing only at that position. Count the position once if any pair differs. This measures sensitivity to the bit somewhere in the set, even when both variants are unlikely.

## Decomposing the gain

Let B0 denote the loss of the averaged probability under one of the two weightings. C and D are the cold and corrected losses of that same program. The original gain decomposes exactly.

```text
A = C − D = (C − B0) + (B0 − D).
```

The first component is available without seeing the four outcomes. The second measures the advantage of using their actual values over this specific average. Its value can be negative even when forecasts are sensitive to the bits. A program insensitive to every bit must have zero second component for both weightings.

Show the two components at every unique history and checkpoint. For each component compare paired G5 with paired G1 and G3, displaced G5 and withheld G5. Also report paired G5 on its own. Keep both weightings, including any discordance. Use the original 50,000 paired resamples of writing blocks and first-publication months, with pointwise two-sided 95% percentile intervals. Keep the weights, observed library and trained programs fixed across draws. Repeated use of an observation does not add an independent paper. A contrast between histories includes all their writing differences.

This comparison concerns the value of observing four outcomes at forecast time. It does not remove the information used to fit the baseline, choose similar manuscripts or write the program. It cannot establish the effect of a hypothetical retraining run, a change in the upgrade decisions or a benefit to researchers.

## Audit

Before computing any later change, compare the 16 probabilities from the Scientist forecaster with a second interpreter, verify each weighted average with a separate calculation and seal the projections. Check a digest of all probabilities, including those that never appear in the public tables. Retain only aggregate sensitivities in the public commitment. After scoring, check that both decompositions recover the original A in every month and writing block. Release the grouped sums and the summary intervals so that readers can repeat the arithmetic without manuscript data or a model call.
