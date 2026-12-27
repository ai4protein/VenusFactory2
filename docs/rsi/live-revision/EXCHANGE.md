# After the first installation, was there a better successor?

This analysis starts after observing the [five rounds of replacement decisions](README.md). In the 24 decisions made after a first installation, the actual proposals never offered a positive return under any action. This could reflect the specific parent and child pairing, the programs the model wrote, or the comparisons themselves. We test these explanations on the same historical data. This is a diagnostic and cannot establish improvement on new searches. No model call, change to a deployed rule or new record is needed.

## Comparisons

For each of the 45 scheduled decisions, hold fixed the actual incumbent, its prior observations and its evaluation group. Compute the four differences in mean return for each alternative on that group. Start each lower level evaluation with empty history and update it at wave boundaries. The first two differences are preliminary measurements. Write the last two as b and c. The maximum incremental value of that proposal is max(0,b,b+c)/2. For the incumbent's decision, use only the original prefix. Do not carry any hypothetical action or outcome into later observations.

* Reconstruct the actual proposal, action, and gain.
* Exchange every proposal made in that round across paths. Retain all three common calls in round one and all nine separate calls per later round. This is an availability check. It does not give the original writer nine trials. Report the mean gain on all such pairings under the actual rule and under the starting adaptive rule given the same prefix.
* Compare all earlier and current proposals, inclusive. Also compare all 39 irrespective of date. The latter is a deliberately optimistic retrospective check. Later writers may have seen earlier outcomes.
* Compare the unchanged starting and preliminary-only rules, always refuse, always withdraw, and always retain. They are single fixed programs applied throughout a group.
* Bound any possible improvement by allowing perfect knowledge of the best legal decision for each of the four underlying offers in each wave. This includes behavior that cannot be implemented with the actual evidence. For a wave the bound is the mean of the four best payoffs. Subtract the incumbent's mean for that wave. Use the last two differences in the formula above. This gives a bound on the value of replacing the supervisor for these downstream opportunities only.

Count opportunities with positive potential, and those with negative trial or negative continuation value. Keep the means over actual assignments separate from the best return computed with hindsight. Report distinct sets of four measurements and the number of different sets of lower decisions for each round. Compare results before and after the first installation. Do not count the crossed comparisons as new observations. Report the score gap between reachable proposals and full information without attributing all of that gap to the writer.

## Checks

The original evaluation must agree exactly with the factual replay. A separate implementation using the application module must reproduce each program's decisions and each crossed comparison of same-round proposals. Test that no future measurement can change entry, the final measurement cannot change retention, duplicate proposals cannot raise a maximum, and each relaxation is a valid bound. A negative or inconclusive result remains in the report.
