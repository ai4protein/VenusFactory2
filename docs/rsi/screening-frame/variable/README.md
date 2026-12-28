# How much does unequal sampling help?

The [original design](../README.md) left many papers unused to keep the
number of episodes per journal constant. Allowing each journal to supply
as many episodes as its annual counts permit increases the total from
272 to 890. It also changes which journals contribute. This alternative
can detect a sparse benefit under strong assumptions. A loss rate of 1%
per episode is enough to put 80% power out of reach for the symmetric
conditional comparisons studied below, even with independent episodes.

This [post hoc analysis](PLAN.md) uses anonymous counts. We did not
observe how often the learner improves or harms decisions. No experimental
model calls were made. We use a target mean difference of 0.02 hits per
two terminal reads and a two-sided level of 1/80 per contrast as before.

## What determines the sample size?

We retain all 123 groups supporting one or more complete episodes, with
three ordered periods per journal. All feedback articles precede all
checking articles, which precede all terminal articles. Each period costs
eight distinct articles per episode. The largest four journals supply
287 of 890 episodes. The 890 episodes use 21,360 distinct papers.
The 272-episode equal-quota maximum used just 17 groups.

Let K_j be a journal's number of episodes and D_j the average difference
in its terminal hits. The target gives each journal the same weight.
Even with independent episodes of constant variance, the effective
episode count is n^2 / sum(1/K_j), just 227.58 for n = 123. This follows
by summing the variances of the journal means with weights 1/n.
Weighting by episode instead gives the largest four journals 32.2% of
the total weight. The reciprocal sum of squared journal weights then
falls from 123 to 26.36. The two averages may answer different questions
if the size of a journal predicts the effect of a revision.

## What if all disagreements favor the learner?

When every nonzero journal difference is positive, a two-sided
sign-flip test of the journal average has p = 2^(1-b) for b positive
journals, b > 0. Only the two assignments with all signs the same
attain the observed absolute sum. Thus eight positive journals suffice.
The sign-flip null requires invariance under independent journal swaps.

Compare two possible mechanisms. Journals are independent in both.
In the first, each journal has exactly one net gain with probability
K_j/50 and otherwise ties. In the second, each episode independently
gains one hit with probability 1/50 and otherwise ties. Both have the
same expected difference per episode. Wins can recur within journals
only in the second mechanism. We calculate the probability of eight
or more positive journals from the resulting Poisson-binomial laws.

| Cap on episodes per journal | Episodes | At most one gain per journal | Independent episode gains |
|---:|---:|---:|---:|
| 12 | 500 | 80.28% | 73.48% |
| 15 | 555 | 89.00% | 82.18% |
| No cap | 890 | Undefined for K_j > 50 | 98.54% |

The first cap reaching 80% changes from 12 to 15. This comparison
addresses the probability of detecting gains under two alternative
laws. It does not establish sign symmetry under a mean-null hypothesis.

## What if a revision harms a whole journal?

Consider any test with finite-sample size at most 1/80 for zero mean
gain, allowing arbitrary dependence within a journal. Suppose journals
are independent, with a mean gain of 1/50 in **each** journal under the
alternative. Consider a population in which an occasional journal loses
one hit on every episode. For each journal independently replace its
entire data distribution with this adverse distribution with probability
1/51. The resulting mean is zero because (50/51)(1/50) - 1/51 = 0.

If this population belongs to the null class, then the chance of no
replacement, (50/51)^n, times power under the original alternative
cannot exceed 1/80. This follows by retaining just the event of no
replacement in the null rejection probability. The same calculation
uses replacement probability 1/101 for a loss of two per episode.

| Allowed persistent loss | Upper bound on power with 123 journals | Journals necessary for 80% |
|---:|---:|---:|
| One hit | 14.28% | 211 |
| Two hits | 4.25% | 418 |

These bounds apply only if the adverse distributions preserve the
design, including any fixed covariates, pairing and randomization. A
bounded endpoint alone does not ensure such distributions are possible.
This argument concerns inference across journal populations. It does
not cover a fixed roster with a narrower randomization null. The
necessary counts are not sufficient sample sizes. The sign-flip test
above need not control its size over this larger class.

## What if occasional losses occur independently?

Here all 890 episode differences are independent with values -1, 0
and +1. The probability of losing one hit is r, the probability of
gaining one is r + 0.02, and all remaining episodes tie. The mean stays
constant. We ask how much power even the best symmetric conditional test
could have if it knew this distribution.

| Probability of losing | Probability of gaining | Maximum conditional-test power averaged over active sets |
|---:|---:|---:|
| 0 | 2% | 99.89% |
| 0.1% | 2.1% | 98.58% |
| 0.5% | 2.5% | 87.14% |
| 1% | 3% | 70.95% |
| 2% | 4% | 48.04% |
| 5% | 7% | 21.82% |

Condition on which episodes have nonzero differences. Under the fair-sign
null the m active signs are independent fair coins. Require conditional
level 1/80 and invariance of rejection under reversing every sign. Power
then equals power against an equal mixture of the alternative and its
reversal. For w wins, the likelihood ratio is proportional to
p^w (1-p)^(m-w) + p^(m-w) (1-p)^w, where p = (r+0.02)/(2r+0.02).
It increases with |2w-m| for 0 < r. At r = 0 only the extremes have
positive alternative mass when m > 0. Allocating the null rejection
budget to the largest ratios first is optimal. We permit randomization
at the boundary, even if every episode ties. The table averages over
m drawn from a binomial distribution with 890 trials and event
probability 2r+0.02.

An exact reversal-symmetric journal-flip test controlling its level
within every orbit also controls level conditional on the active set.
Under independent fair signs, averaging its rejection probability over
those orbits preserves that level. The calculation therefore bounds
power in this class, although the optimizing test can use finer episode
information than a journal-flip test. It does not bound all tests of
mean improvement, asymmetric tests or power under correlated episodes.

## Implications for the next study

Whether a more generous allocation helps depends on the relative
frequency of gains and losses and their dependence within journals.
Neither quantity is available from counts. Before opening evaluation
outcomes, a separate calibration protocol should measure both, count
opportunities to accept, refuse and reverse changes, and distinguish
the target journal population from the sampled set. The present study
provides no evidence of improvement over generations.

## Reproduction

Run from this directory with Python 3.12 or later and no network access.

```text
python -B -E -S -W error -m unittest
python -B -E -S -W error sensitivity.py
```

The [calculation](sensitivity.py) verifies both pinned inputs and
reconstructs the entire strict capacity curve before comparing its
results with [the stored values](sensitivity.json). It uses integer
weights and exact rational arithmetic before final numerical conversion.
The [tests](test_sensitivity.py) independently enumerate small experiments
and verify conditional size at every active count from 0 to 890.
The expected output digest is
`3ee206cd06c8c328f1aefd4a0e8ccc8dc45a9fac16c96c74074f601c43d09369`.
