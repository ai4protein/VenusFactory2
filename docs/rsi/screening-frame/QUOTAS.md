# Are the four quotas responsible for the shortfall?

This is a post hoc sensitivity analysis of the available evaluation
journals. The [initial report](capacity.json) and [four scenarios](resolution.json)
were computed before this extension. No article outcomes are used.

Keep the fixed journal assignment, three stages of eight articles, one
terminal pair per episode, target gain 1/50 per pair, family of four
contrasts and equal journal weights. Vary the common positive integer
number K of episodes over all feasible values. Tally both the size-only
and the strict calendar counts. Intervals for feedback, checking and
terminal use must be disjoint in publication year in the strict case.
In each group take all eligible journals. These are planning counts,
not a selection based on efficacy.

For K up to 50 the [sparse distribution](RESOLUTION.md) still defines
a valid example with exactly K/50 probability of one net win per journal.
Independently reproduce its power by counting the binomial lower tail
and by probability recursion. For the same per-journal expectations,
without independence, the probability of reaching eight nonzero journals
is at most min(1, n K / 400) by Markov's inequality. This bound only
concerns the specified one-win-or-tie marginal distributions.

For K greater than 50 this example is undefined. Report availability
without extrapolating it. With fewer than eight units even perfectly
aligned wins cannot reach the specified two-sided sign-flip threshold
regardless of magnitude. This restriction concerns the sign-flip design,
not all valid tests or endpoints. Keep the originally planned results
separate. Scanning additional quotas cannot supply confirmatory evidence.
