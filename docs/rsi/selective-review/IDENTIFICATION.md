# When can a small audit measure a decision error?

Consider comparing two **fixed** lists of the same length in each pool.
Hold the previous history, ranks and both lists fixed. Regard all binary
labels on the differing positions as unrestricted, with no side information
that reveals an unread value. In pool j let m_j be the number of articles
on the alternative list alone. The lists differ in 2 m_j positions. Write
m for the sum of m_j. Let D be the total hits on the alternative lists
minus those on the retained lists. A loss relative to this particular
alternative is max(D, 0).

### A bound for fixed budgets

When m is positive, an estimator unbiased for this loss for **every**
label assignment must have a way to inspect every differing position
on one execution. In particular, a hard cap of two readings per pool
precludes such an estimator as soon as any two lists are disjoint in
a pool with two positions per list. This restriction applies to signed
as well as nonnegative estimates. It does not preclude estimating D.

To see why, retain labels at the alternative-only positions and complement
the labels at the other differing positions. Let z denote the resulting
2 m bits. The loss as a function of z becomes

    h(sum z),  h(s) = max(s - m, 0).

For a function on binary vectors take the sum over all vectors with sign
(-1) raised to the number of zero bits. Any function missing one bit has
zero signed sum by pairing the two values of that bit. For a reader with
fixed internal randomness, each leaf of its decision tree contributes
its value times an indicator for that leaf. If the path omits a
differing position, this term has zero signed sum. This remains true
after summing over leaves and averaging over randomness, including for
adaptive reading with finite expected absolute output.

In contrast, the signed sum for the loss is the difference of order
2 m of h at zero. Its second forward difference is one at m - 1 and
zero elsewhere. Thus its signed sum is

    (-1)^(m - 1) binom(2 m - 2, m - 1).

Consequently, if every leaf misses a differing bit, some assignment
has absolute bias at least binom(2 m - 2, m - 1) / 2^(2 m). This bound
is for **total** loss. Divide it by the number of pools for mean loss.
It is a worst-case bound, not an estimate of bias on the observed corpus.
For zero differences the loss is identically zero.

Under the two-per-pool cap there is a simpler uniform lower bound if any
pool has four differing positions. Vary those four bits and fix the others
to have exactly m - 2 ones. The resulting function is max(sum z_free - 2, 0).
Its fourth difference is -2. The estimate has zero fourth difference on
that face of the cube, so the worst absolute bias in total hits is at
least 2/16 = 1/8. This need not hold on a typical assignment.

The argument uses the decision-tree polynomial method. Related work on
[query complexity in expectation](https://arxiv.org/abs/1411.7280)
studies nonnegative outputs. The direct calculation here concerns the
particular loss and separate caps on pools. It makes no priority claim.

### What is measurable in this design?

For the independent, label-independent proposal draws used here, let p
be the known probability of covering all differences. If p is positive, an
unbiased estimate returns the observed loss divided by p on complete
draws and zero otherwise. Conditioning on the earlier state is essential.
The variance is loss squared times (1/p - 1). It can be large. With a
single replacement in each of two pools and uniform draws, p is 1/784.
A deliberate choice of the two differing positions in each of those
pools would reveal the exact comparison but sacrifice random coverage for
estimating arbitrary other rankings.

If any pool has two replacements, p is zero under the two-per-pool cap.
Some such comparisons could be fully observed by reallocating the four
reads across pools. When there are more than four differing positions,
a fixed **total** cap of four also rules out an unbiased estimator for all
assignments. These limits concern conditional, assumption-free estimation.
They do not rule out useful predictions with modeling assumptions,
partial identification, or sampling plans with a different budget.

### Diagnostics in this study

[alarm.py](alarm.py) records the number of nontrivial comparisons,
those precluded by the per-pool cap, the subset that four flexible
readings could cover, actual complete draws and the sum of their
probabilities in millionths. The latter two exclude identical lists.
The bound is about designs. Sharp intervals conditional on a particular
draw and the bias of the particular clipped estimator are separate
calculations in the [scoring plan](SCORING.md). A draw can certify the
sign without revealing the exact loss. An alarm that occurs on a draw
with ambiguous sign may still turn out to be correct.

The two lists in this diagnostic correspond to one prior choice and
one counterfactual. In particular a hold is compared with the declined
proposal alone. This differs from the terminal regret among up to three
actions. The audit cannot establish that the earlier choice would have
been inferior on the terminal test articles.
