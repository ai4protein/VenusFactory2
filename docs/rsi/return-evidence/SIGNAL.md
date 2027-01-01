# Can the short check reveal a poor decision?

In the [earlier indexing study](../curation-adaptation/RESULTS.md), the delayed check flagged 21 of 1,363 and 40 of 1,412 ranking errors in the two assessments under paired feedback. None of the 13 harmful returns received a flag. A tie for best counted as optimal, so the cross-tabulation alone cannot distinguish ties from conflicting preferences.

This supplementary analysis was specified after those findings and after the [new sample](SAMPLE.md) and its numerical features had been checked. No editing response or assessment score from the new sample was available. It describes the [registered decisions](SCORING.md) without modifying the menus, providing information to a writer or adding a success criterion. It applies only if the writing and assessment stages finish. A stop at enrollment leaves this comparison unmeasured.

## Compare the same alternatives

For a recorded ranking decision, a candidate has two scores. The delayed check counts marked positions among two picks from a fresh block of eight on the first article. The target counts marked positions among sixteen picks on the second article. Each grade uses the legal alternatives for the decision actually taken. The delayed check comes after this choice. It can inform a later choice only.

Call a decision an error when some alternative strictly improves its target score. Use the four existing error classes. A missed opportunity is a refusal when a better option was available. A harmful installation or a harmful return lost to keeping. The remaining errors involved a change that was at least as good as keeping but worse than another option. Retain the optimal decisions including ties.

Split each of these five classes by the following delayed grades.

| Delayed grade | Meaning |
| --- | --- |
| Only option | No other action was legal. |
| All tied | Two or more legal options, all with the same delayed count. |
| Tied for first | The choice and another action shared the maximum and a third action scored lower. |
| Strictly first | The choice alone had the largest count among at least two legal options. |
| Flagged | At least one other action had more delayed hits than the choice. |

For each class, report the number of choices and how many hits were lost relative to the best legal target score. The share of target errors that received a flag uses all target errors as denominator. The share of flags that were target errors uses all flagged actions as denominator. Leave a rate undefined if its denominator is zero. Keep single-option turns separate from ties.

## Disagreement even with favorable tie breaking

On each legal menu, consider all options with the highest delayed score. Select the one with the highest target score among these and subtract its target score from the highest target score on the entire menu. This nonnegative difference is the smallest loss possible when a decision must maximize the delayed score. It is positive exactly when the two sets of best options do not overlap. Also calculate the loss under the least favorable resolution of a tie among delayed maxima. If the delayed scores are all equal, favorable tie breaking has zero loss by construction.

These bounds use both scores after the fact. They describe the information in a particular menu. They cannot be used to choose a proposal prospectively. They do not bound the performance of a rule that can ignore the delayed evidence. They also do not establish whether a larger check on the first article would improve decisions on the second.

## Reporting and verification

Give counts and summed losses for both reference types, the full and author-restricted samples, all nine selectors, every turn of the active ranking and both edits on common menus with and without memory. Evaluate review authority on its four actionable turns using each reviewer's vote on the next observed ranking menu. For common menus, agreement of the two sets of best options must be independent of selector, edit and access to history.

These counts describe repeated writer–pair decisions. They give each decision equal weight. Use the original paired comparisons with journal weights for all claims about improvement. Reconstruct both marginal error tables for every selector on the complete sample. Check the readback against the original decisions and confirm counts and bounds with a second calculation. No reference words, masks, identities or complete article histories enter the public tables.
