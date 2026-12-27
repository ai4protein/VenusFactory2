# Which decisions are available to the supervisor?

The preliminary development comparison on [the four dated panels](lag_panel.json) found that the empirical Bayes benchmark exceeds even the largest attainable improvement with the specified one-quarter allocations in each panel. This **post hoc** analysis asks whether changing those shares or relaxing the rule against late entry would suffice. It does not change the registered result or supply a new test population. No bound will be shown to a writer or used to choose a checkpoint.

For each scored pair of windows, compute mean squared loss, averaging the two windows equally. Use the same reference q. Compare these opportunity sets.

* **Fixed shares.** Enumerate all 81 permitted combinations of refusal, withdrawal and retention. This reproduces the protocol ceiling.
* **Single choice.** Assign all weight to one trial or to q. Permit reversion to q for the second window. The nine paths need not contain the best fixed mixture.
* **Flexible shares.** Allow any convex mixture of those nine paths. Each proposal's retained share is at most its trial share. This includes every fixed allocation and single choice.
* **Separate windows.** Allow arbitrary convex mixtures of all five predictors separately for the two windows. This relaxation can admit a new revision after seeing the trial, or increase its weight. It contains all flexible allocations.

Let H be the matrix of pairwise residual inner products in mean Brier units. The loss of a mixture w is w transposed times H times w. For a feasible weight vector, every entry of H times w must be at least the mixture loss at a minimum, with equality on the support. Moving toward a violating vertex would improve the fit. Conversely the first-order condition and the positive semidefinite quadratic give a lower bound attained at w. Save exact weights so the bounds are independently checkable. Rank-deficient supports can be skipped since a minimizer always has an affinely independent representation.

Use increments in Brier basis points relative to q. Subtract the realized gain from the fixed ceiling to measure loss due to decisions within the registered set. Subtract the fixed ceiling from the flexible one to measure the possible effect of freeing shares. Subtract the flexible ceiling from the separate-window ceiling for the timing constraint. Compare the separate-window ceiling to empirical Bayes to test whether the original candidate forecasts suffice even after both relaxations. These signed terms add exactly. They quantify available predictions and hindsight options, without identifying the gain attainable by any prospective learner.
