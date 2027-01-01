# Does the last recorded error affect the next decision?

On the same observations, does an explicit indication of error change a reviewer's advice? Does that advice help on the next paper? These questions differ from whether correct feedback helped the author write a better program. The [primary comparison](HYPOTHESES.md) already compares whole credit functions. This descriptive analysis examines individual inputs to the last update. It was specified during the second writing round. It uses the original programs, data, criteria and budgets.

## Compare two versions of the same review

After choice three, observation four reveals the cost of the preceding action. Choice four then concerns the later manuscript. Consider the advice on the common options and the sequence with transfer of authority separately. Use all generations and histories, counting the shared early versions once. For each available proposal or return, compute the loss of keeping minus the loss of that alternative at choice three. Use an absolute difference of at least 0.001. Smaller differences stay in the primary analysis.

| Earlier action | Alternative | Positive gain | Negative gain |
| --- | --- | --- | --- |
| Installed | New proposal | Helpful installation | Harmful installation |
| Returned | Previous version | Helpful return | Harmful return |
| Kept | New proposal | Missed installation | Harmful installation avoided |
| Kept | Previous version | Missed return | Harmful return avoided |

A refusal can enter the last two rows on one paper. Count how often this happens. Keep the two observations separate. When one alternative is accepted, the unchosen alternative does not count as a refusal. The denominator for an alternative is the number of qualifying events, including those with unchanged advice. Report the number of distinct target manuscripts and writing blocks. Repeated use of an earlier paper does not supply an additional independent observation.

Apply the two changes in [the earlier study](../evidence-availability/ERRORS.md) to the most recent update for just that alternative.

1. Remove the explicit error code `e`. The value is −1 for a harmful action taken and +1 for a forgone gain after keeping. The four favorable cases have code zero and must give identical decisions.
2. Remove all four outcome terms `y`, `l`, `e` and `j`. The subset includes the gain, its sign and the error code. Retain the indicator of the action taken.

Use the reviewer actually in charge at the final choice, even after an earlier transfer. Hold the action, version stack, other credit value, earlier updates, observations and all forecasts fixed. Recompute both scores and the final choice. The outcome on observation four is still visible through the prefix. This calculation identifies one route for learning from that outcome. It cannot estimate the value of all feedback or change the examples supplied to the writer.

## What to report

Reproduce the original trajectories before either change. Compare [setting signals to zero](../evidence-availability/access_error_memory.py) with [deleting terms from the equations](../evidence-availability/verify_error_memory.py). Commit a digest of the resulting events and actions before accessing the later outcomes. Retain aggregate counts of updates, changed actions and changed probabilities at that step.

After scoring, report how often ordinary credit gives a smaller, larger or equal terminal loss than the altered credit. Use the altered loss minus the ordinary loss for the gain. Give the mean over all qualifying events in the row and leave it undefined when there are none. Give the original denominators even when no decision changes. These contrasts describe a selected set of events. Apply the [opportunity requirements](HYPOTHESES.md) when interpreting installations and returns.

In a second table for the common options with correctly paired feedback, require the same event and the same third action on a given alternative, manuscript and block at G1, G3 and G5. A paper may still contribute separate events for a proposal and a return. Show each checkpoint on this common subset. Selection into it depends on the policies. Neither these comparisons nor the event totals can establish sustained learning or justify a policy change.
