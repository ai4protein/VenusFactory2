# How much can a draft learn from the first few observations?

The [primary comparison](../HYPOTHESES.md) fixes the observation count at
four. The same final loss can arise when most of the gain appears after
one observation or only after all four. This supplementary analysis asks
how the timing of the gain changes across drafts. It is specified during
metadata collection, before reading any teaching outcomes or requesting
a draft for this sample. Its results cannot change eligibility, stopping,
primary criteria or deployment.

## A fixed draft at five observation counts

Keep every eligible target, writing slot, fallback and set of assigned
support papers. Reveal the support papers in their assigned chronological
order. At each count k from zero to four, make a fresh prediction for the
**same target** using only the first k support papers and their observed
flags. No outcome, feature or flag from a later support paper goes into
the prediction. Compute the original correction with the shorter history,
including the actual argument for history size. Do not fit new weights or
request another draft.

For each count also predict under all `2^k` possible binary histories on
these k papers. Use the product of the fitted stratum probabilities for
positive flags and their complements for negative flags. Average the
probabilities before squaring the error. Retain integer thousandths,
rounding this average once, with ties upward. This conditional reference
uses the first k sets of features. It assumes the flags are independent
given the fitted rates. It can differ from a forecast based on no
observations even if the actual flags are uninformative.

At zero observations, both estimates must reproduce the initial forecast
C. At four observations, require agreement with all 16 forecasts and the
actual and integrated forecasts D and K in the [primary record](../EVALUATION.md).
For intermediate counts two interpreters must agree on each probability.
One calls the Scientist forecaster on each actual prefix and each binary
pattern. The other places the target at position k in the independent
sequential interpreter, retaining only the prediction at that position.
Any trailing entries required by its fixed input shape repeat the target
and use constant flags. They have no information about other papers.
Use separate integration algorithms. Record the predictions in a digest
before scoring the primary targets. Keep no article keys in the release.

## Estimands

Use Brier loss throughout. For each k let D(k) be the loss on the observed
prefix and K(k) the loss on the integrated forecast. Use C for the initial
loss. Report D(k), K(k), total gain A(k) = C − D(k) and gain from the
observed flags T(k) = K(k) − D(k). At zero, A and T equal zero. Retain each
target at all five counts, including forecasts unaffected by feedback.

Give equal weight to the four positive counts. For each of A, T and D
report the resulting mean, which describes a uniformly chosen budget of
one to four observations. This is a descriptive summary of four budgets.
A single average cannot establish steady improvement or explain where a
difference arises. Report the individual counts alongside it. Later papers
differ in date and their order is fixed, so a difference between adjacent
counts is not the effect of substituting a random observation.

Give the mean at every count for G1 and all four histories at G2 through G5.
For A, T and D compare matched G5 with G1, matched G3, and the ordinary,
displaced and withheld histories at G5, separately for each field. Use
the four individual positive counts and their equal-weight average. Orient
all 75 comparisons per field toward improvement by subtracting the later
loss from the comparison loss for D and the comparison gain from the later
gain for A and T. For each point report the 95% interval from the same
50,000 paired writing-block and month draws as the primary analysis.
At four observations, check all 15 matching points and intervals against
the primary table in each field. Keep the full set of comparisons regardless
of direction. The intervals are pointwise. We set no additional pass rule.

## Reconciliation

Keep anonymous monthly integer sums for counts one through three. Check
the numbers of papers against the primary monthly records, which supply
C and the four-observation results. A paper contributes once to each
history within a block, even if another target has the same support papers.
Use the same article ordering and frozen target outcomes as the primary
analysis. Stop this supplementary calculation on any mismatch and report
the reason, without altering or substituting a primary result.
