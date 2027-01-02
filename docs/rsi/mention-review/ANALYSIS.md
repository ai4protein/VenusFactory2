# Do correction and review rules transfer to a different decision?

We test whether a strategy written for [preprint revisions](../revision-transfer/README.md)
works on [a new task](SAMPLE.md) without edits. A writer that learns
to accept changes in one setting may rely on the particular error
distribution of its training sample. Comparing frozen drafts on a second
decision separates this dependence from a portable change in strategy.
The receiving task uses identity annotations from two sources. Exclude
any cases linked to the source study by the specified identity checks.

The two questions concern the value of observed flags (RQ3) and
the choice among proposed changes (RQ4). The tests are conditional
on the original writing histories. There are no additional requests
to tune the rules to these articles. This is a transfer test, not an
independent replication of the writing process.

## What is fixed

Require an independently replayed set of all five generations of the
[writing experiment](../revision-alerts/WRITING.md) on the new
[calendar](../revision-transfer/SAMPLING.md). Use its nine blocks,
shared first generation, matched, ordinary, displaced and withheld
histories, valid drafts and failed slots under their original fallback
rule. Use every checkpoint irrespective of any result on the source
task. Count the original charges once. No outcome on these new articles
can affect a subsequent draft.

Transfer four expressions from each effective draft exactly. The
correction uses errors on completed observations. Install and restore
score two alternatives to keeping a forecast. Update assigns credit
after observing the consequences of earlier decisions. Retain the
original clipping, rounding, option order for ties and treatment of
missing actions. Omit the source-specific initial forecast expression
and the selection of examples for the next writing request. Neither
has an equivalent role here. The starting forecast is shared. We do
not test succession or transfer of the entire forecasting system.

## Common forecasts

Normalize mention text with Unicode NFKC and case folding. Keep only
alphanumeric characters, omitting punctuation and whitespace. Use the following covariates at position j, from 2 through
6, without seeing any annotation identifier.

- e indicates an exact normalized string match at an earlier position.
- Compare that string with every earlier one. Represent a string by
  the set of adjacent character pairs after adding one start marker
  and one end marker distinct from all letters and digits. The Dice
  similarity of two sets is twice the intersection size divided by
  the sum of their sizes. Let f be twice the highest similarity minus one.
- Let g = (j − 4)/2. It represents the number of previous mentions.
- h through l are f², g², ef, eg and fg in that order. Round e, f and g
  before computing products. Use signed thousandths, nearest with ties
  away from zero.

Use all five positions of every retained fitting article at equal weight.
Fit the [two penalized logistic models](../revision-transfer/ADMISSION.md)
with e and f for L and all eight covariates for R. Use the same pooled
rate P and stratum estimate B. There are six strata, indexed by 3e plus
zero for positions 2–3, one for position 4 and two for positions 5–6.
Check all reference probabilities independently. Round to thousandths
and clip probabilities to [0.01, 0.99]. Never refit in a receiving sample.

For every draft set the cold forecast Q to L. In the
[conditional correction](../revision-alerts/writer.md), compute past
residuals relative to L and define the high group by L ≥ P as in the
original task. The four flags refer to the current paper. Let D denote
the Brier loss after the correction. C is the loss of L. A = C − D.
K is the loss of the average forecast over all 16 possible flag
patterns under the product of the four fitted B probabilities. T = K − D.
Average probabilities before computing loss. The product distribution
removes the observed flags while keeping covariates fixed. It need not
be realistic for dependent mentions in a paper.

Compare D separately with L, R, P, B, the fast and slow updates in
[the reference procedure](../revision-transfer/ADMISSION.md), the
average of L, R and B, the rate among the four observations with one
success and one failure added, and direct string matching (0.99 for
a repeat and 0.01 otherwise). Check A and T after each prefix of one
to four observations for matched G1 and G5 as a descriptive comparison.

## Decisions on common options

Within each evaluation source order articles by the SHA-256 digest
of the ASCII string `mention39/` followed by the canonical decimal
PubMed identifier. Use this order for all methods and for resampling.
Begin each paper with L. Offer R, B, fast and slow updates, rotated
to the left by the zero-based article index modulo four. Earlier
forecasts can use only flags available when issued. Make one choice
after each of the four observations. The fourth choice applies to the
sixth mention.

The common history takes the option with the lowest loss so far. Break
ties in order of keeping, installing, then returning. This fixes the
options for every reviewer, whose own actions update its credit after
each of the first three choices. Measure the terminal choice by Brier
loss J. Compare it with keeping, installing, returning when available
and otherwise keeping, and the common selector. Recompute advice with
credit fixed to zero (M) and with the G1 update (H). Use the
[original error definitions](../revision-alerts/HYPOTHESES.md),
including the 0.001 loss difference, the union of missed changes and
the availability of each action. Report gains and losses for changes
from G1 and G3 to G5. Never add costs of overlapping misses.

## Decision criteria and uncertainty

Evaluate the two receiving sources separately. Reuse the
[point margins, direction and interval requirements](../revision-alerts/HYPOTHESES.md)
for A, T, −D and −J. Retain all four adjacent changes, the five-step
slope, G5 versus G3, G5 versus G1 and G5 versus each of the three
controls. Require the two positive terminal gains and the bound on
cold loss for RQ3. Since C is held fixed, the cold comparison is an
identity and the A changes duplicate the savings on D. Show them
without counting them as independent confirmations. Require all four
common reference comparisons for RQ4. Use the same separate criteria
for superiority to fixed forecasts, credit and action-specific
changes. Exclude succession from all claims.

For each question, a transfer claim requires every corresponding
criterion on both receiving samples. A claim covering both tasks
would additionally require support in both original revision fields.
Do not pool the corpora, select an arm or drop failures. A favourable
single step or a comparison with a weak reference cannot establish
continuing improvement.

Average equally over papers in each corpus and over all nine writing
blocks. Use 50,000 paired bootstrap draws with NumPy PCG64 seeded
391701. First draw an array of shape (50000, 9) of zero-based writing
block indices with replacement, then independent arrays of shape
(50000, n) of article indices, first for NLM-Gene and then MedMentions.
Use int64 in row-major order. Share the blocks between sources and all
indices between methods on the same source. Cross the two sets of
weights in each draw. Report linear 2.5th and 97.5th percentiles.
These intervals condition on one training fit and one set of writing
histories. They cannot resolve systematic differences in annotation.

For −D, T and −J also report [early and late gains](../revision-transfer/PACE.md)
and the differences in these gains with the same 24 simultaneous
bands using the draws above. Retain the same conditions for any claim
of acceleration. For interpretability, report sample counts and
G1 and G5 mean C, D, T and J separately for previously seen and new
spellings, and for the official MedMentions test subset. Leave empty
strata undefined. These summaries cannot rescue a failed comparison.
