# Resolution of an application endpoint

This addendum follows the [sampling plan](PLAN.md). The article-number
inventory and prior matches are known. Bibliographic retrieval is still
in progress. No journal capacity or screening outcomes have been examined.
Keep the four quotas and all originally specified precision scenarios.
The purpose of this calculation is to identify implausibly small dispersion
assumptions before planning an experiment.

## A constraint from counting hits

Suppose a journal contributes exactly K disjoint episodes of 24 papers.
Each episode includes one terminal selection of two from eight per
procedure, scored once. Define D as the difference in total terminal
hits between two procedures divided by K. Journals have equal weight.
The target population mean difference is d = 0.02 hits per terminal
pair. The integer L = K D satisfies L(L-1) >= 0 for every possible
outcome including losses. Taking expectations therefore gives

    Var(D) >= d / K - d^2.

For the four quotas, d lies strictly between 0 and 1/K. Equality is
attained if a journal contributes exactly one net win with probability
K d and otherwise ties. This lower bound on the marginal population
variance does not assume independent episodes within a journal. It uses
the single-score design, equal K, and a population with the target mean.
It need not apply to conditional expectations, averages over repeated
random runs, continuous scores, or a design with unequal K. Averaging
runs does not create independent journals.

For each original SD scenario report whether it can describe the target
population under these assumptions. Substitute the lower bound into
the original Gaussian approximation as an additional scenario. This
does not give a universal bound on statistical power.

## A sparse example without a normal approximation

As one sensitivity analysis let journals be independent and identically
distributed with the equality distribution above. Consider a two-sided
paired sign-flip test under a null invariant to independently swapping
the two procedures within any journal. With r nonzero effects of common
positive magnitude, the exact fraction at least as extreme in absolute
value is min(1, 2/2^r). Four Bonferroni-adjusted comparisons use a
per-test cutoff of 1/80. This requires at least eight nonzero journals.
The marginal probability of reaching the threshold in this example is

    Pr(Binomial(n, K d) >= 8).

Calculate the smallest n giving at least 80% using exact arithmetic, along
with this probability at each observed count. Independently recompute
the probabilities. This is a specified example, not an optimality theorem,
a proposed test of a weak mean null without exchangeability, or a power
estimate for the realized articles. If the example does poorly, do not
count two observations from one journal as two independent replications.
