# What can a reviewer learn about an upgrade?

The outcome is 1 for a change in the strength term between two [eligible assessments](COHORT.md), and 0 for no change. Temporal ordering and the entire article selection precede this definition. The endpoint and the following rules must be locked before a tabulation of outcome values on the development set. This is a retrospective pilot. There is no claim to estimate a benefit for researchers or a population of publishers.

## Historical signals

Encode the initial strength term as one of six ordered positions, numbered 0 to 5 from inadequate to exceptional, with incomplete, solid, convincing and compelling between them. The order follows the [publisher](https://elifesciences.org/about/elife-assessments). The category numbers are covariates, not measurements on an interval scale. Use the first version alone to make the following eight features. Round halfway cases away from zero, express values in thousandths and clip the numerical signals to [−1, 1].

| Signal | Definition |
| --- | --- |
| e | (2 × initial position − 5) / 5 |
| f | e squared |
| g | (number of referee reports − 3) / 3 |
| h | One for an author comment, otherwise zero |
| i | (number of title words − 15) / 15 |
| j | (number of primary abstract words − 150) / 150 |
| k | One if the title passes the topic screen, zero if only the abstract does |
| l | Original publication year minus 2024 |

Count words using the same alphanumeric rule as for the topic screen. Count referee reports by sub-article role. No named entity, author characteristic, date of revision, elapsed time to revision, review prose or technical text enters the forecast. The title and abstract are used only to count tokens and determine topic membership.

## Predictions from previously completed cases

Fit all four fixed estimates to the 82 fitting observations. Use the penalized logistic procedure in the [forecast module](../evidence-availability/access_forecast.py), checked by a [separate fit](../evidence-availability/verify_forecasts.py). The objective is the sum of negative log likelihoods plus twice the sum of squared non-intercept coefficients. A basic logistic regression uses e and f. A richer regression uses all eight features. Fit a pooled estimate P = (S + 1)/(N + 2) from the total changed count S in N articles. For each initial position fit (s + 4P)/(n + 4) from its own counts. Include the simple forecast that the rating will stay the same. For all numerical probability comparisons use nearest thousandths, bounded to [0.01, 0.99]. A probability of 0.01 is used for the persistence forecast. Separately report the fraction of unchanged terms.

Each manuscript receives a sequence of four earlier observations, one per completion day. For historical teaching targets use the development library alone. For a target after the cutoff use only manuscripts from the pending library with strictly earlier second dates. Give priority to small absolute differences in initial positions. Within a difference, order candidates by SHA-256 of a compact JSON array containing the constant `edition33`, the word `neighbour` and the anonymous keys of target and candidate. These keys depend on article position, not the second judgement. On a tie use the candidate key. Take the first four different completion dates and reveal these observations in order of completion. Reuse between targets is allowed and must be measured. All versions, writers and controls see identical observations per target.

Two baseline updates start at the position-specific probability G in thousandths. After t observations with s changed ratings they use (1,000s + kG)/(t + k) in thousandths with k = 2 or 16. These are forecasts, not classifiers of individual research validity. Also include the average forecast of the two regressions and the position-specific estimate. No coefficients may be refitted to the assessment targets.

## Four choices

Each episode contains four previously completed observations and a single evaluation target. At turns 1 to 3 the next observation is the object of the decision. At turn 4 the target is the object. The evaluator can compare all interventions on the same recorded outcome because the probability forecast cannot change that outcome. There are two uses of the observations.

- **Common alternatives.** Start with the basic regression. Offer the richer regression, the position-specific estimate, the update with k = 2 and the update with k = 16. Rotate the four offers by the zero-based target position within its role, modulo four. In each role order by anonymous target key. Form the common path by picking the lowest sum of squared errors on the observations completed so far, breaking ties in order of keeping, installing, then returning. Only the previous installed version may return. The advising reviewer sees the same alternatives whatever its earlier advice, while its credit can reflect the consequences of its own earlier recommendations.
- **Generated alternatives.** The scientist may propose a new forecast formula and a new rule for learning from mistakes. Installing a full version changes who reviews the next offer. Returning restores the previous installed version. Measure the procedure on the single target separately from advice on the common path.

For a support observation, score an option's forecast made before seeing that observation, rebuilding it from the shorter prefix when necessary. The fourth choice uses four support outcomes. Score the post-choice forecast only once on the target. The three earlier realized costs are training signals for this review. They do not create three further evaluation cases. On common menus retain the losses from always keeping, always installing when offered, returning when possible, selecting by prefix loss and the best available choice in hindsight. The latter is an oracle for measuring regret and is unavailable at decision time.

## Feasibility before writing

All calculations in this step use only 82 fitting observations, 38 development library observations and the four teaching waves. Verify forecasts and initial opportunities two ways. The score is squared probability error. Count a change with a gain or harm of at least 0.001 relative to keeping as a separate opportunity. For installing and for returning, report the count that could improve the result and the count that could worsen it. Each target contributes at most once per alternative, in its terminal comparison. The two alternatives may overlap. Count actual mistakes of the prefix-loss decision separately. Do not select targets for the experiment by the direction of a difference.

Require at least 16 examples of each outcome in fitting, at least 6 of each outcome per teaching wave, and for each of the four directions at least 12 distinct teaching targets spread over at least three waves. This asks whether an author could encounter both gains and harms above rounding noise in several batches. It does not guarantee a precise estimate or require that a specific reviewer made all four kinds of errors. A failure closes this authoring experiment without model calls. Do not reorder offers to produce extra returns, substitute a different reference or draw a new sample. Retain the original allocation and every failure record. No revised judgement on the 239 later manuscripts can be used for admission.

## Revisions if feasible

Use a common first draft within a writing block. Successive reports may preserve the correct pairing between choices and observed outcomes, displace those outcomes across targets within each wave, or withhold the report. A fourth continuation branches from the same third-generation draft as the correctly paired history, reversing the order of the final two teaching waves. It receives one opportunity per wave. Freeze the full generation schedule, input limits, ordinal comparisons and treatment of uncertainty before any model call. No arm may see final outcomes before a versioned numerical commitment has frozen all terminal predictions and a second implementation has agreed.
