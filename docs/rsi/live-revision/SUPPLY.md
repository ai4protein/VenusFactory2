# Can the comparison distinguish learning after protecting a stronger incumbent?

This is an exploratory response to the [attainability failure](BOUNDS.md). It reuses the four development panels and calendar. All earlier comparisons and stopping rules stand. Do not use these data to select a writer or to claim transfer. The new proposals here are statistical comparators specified by the investigators. This audit makes no model calls.

## Keep empirical Bayes on refusal

Use the same seven-day endpoint, initial periods, available past data and scoring windows. Replace q by the existing journal empirical Bayes estimate as the default. Never allocate fixed quarter shares. Evaluate a single alternative at full weight at a time. Test two sets of revisions in parallel on identical observations.

* The original pool offers q and all four original forecasters separately.
* The enriched pool adds an unpooled journal estimate with Jeffreys smoothing, a journal estimate using half the positive empirical Bayes strength, the same using twice that strength, and a model that allows stable differences between journals and a weekday effect. The latter uses the same empirical Bayes strength with the original weekday rate as the prior mean. For infinite strength return the prior. For zero strength use the journal mean when available. All predictions for unseen journals revert to their respective prior. Freeze the seven original predictions before each batch and verify their original summary. No outcome from the current window enters a prediction.

For each offer, score refusal as zero, withdrawal as b/2 and retention as (b+c)/2, with gains over empirical Bayes. Calculate the best *single* trial in hindsight, allowing refusal, across the original or expanded pool. Never use this to choose a candidate. Count waves with any beneficial choice. Summarize all alternatives, including negative returns. As a decision independent of hindsight, choose the candidate with largest positive mean of x and y and retain it only if x+y+b is positive. Break ties by the listed order.

## What the incumbent learned

Attribute the empirical Bayes advantage over q by previously observed journal sample size (0, 1, 2 to 4, at least 5) and by date interval. Use all scored records without reweighting the subgroup denominator. Attribute gains at the original equal panel and equal window weights. This is descriptive. The lag categories themselves cannot be known when making predictions. Recompute performance without the single most influential journal by removing its already scored contributions while keeping observations and forecasts fixed. This is an influence diagnostic, not retraining.

For planning require at least one positive and one negative trial return in each panel and each scored wave across panels under the simple selector, and at least one beneficial trial under the hindsight bound in three panels per scored wave. Check each pool. These are feasibility criteria for a richer decision study. They are neither statistical tests nor a route around the failed panel requirement. A higher upper bound with a lower realized score is a reason to investigate candidate choice. It is not a positive outcome for the learner.
