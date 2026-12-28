# Calibration of reversible decisions in expert document screening

This is a new calibration study following the [sample inventory](../screening-frame/README.md)
and the [analysis of variable journal sizes](../screening-frame/variable/README.md).
The question is how often selection decisions can help or hurt, including
decisions that reverse an earlier installation. A second question is
whether actual mistakes can inform later revisions of the decision rule.
This study cannot confirm transfer on the reserved evaluation journals.

## Selection before any review outcomes

Use the [public fourth supplement](https://doi.org/10.1186/1471-2105-12-482)
only for the human binary document eligibility judgment. Keep the original
missingness and exclusions. Do not retrieve downstream levels, subject
annotations, other supplements, or the original authors' test data.

1. Check the original pinned workbook, old document exclusions, all 218
   blinded bibliographic projections and all four membership digests.
   The projections contain no judgments. Reconstruct the roster in memory.
   Stop on any discrepancy. Treat the old evaluation role as forbidden
   for title requests, fitting, ranking, reading judgments or forming tasks.
   Check before each access. The workbook library may decode unrelated
   cells in memory. This is a logical access boundary, not physical
   separation or a claim that the source labels are secret.
2. Use all fit articles in deterministic digest order. For development
   and calibration separately, retain every journal with strict capacity
   K >= 1. For its maximum K complete episodes, finish each period at
   the earliest year that contains at least 8K articles since the end
   of the previous period. Select the first 8K in independent hash order
   within each period. Split each into K ordered pools of eight, pairing
   pools at the same index. No article reuse. The three periods provide
   feedback, checking and terminal application. Time orders articles
   within a journal. Training on other journals is retrospective.
3. Request the titles of just these articles from Europe PMC, verifying
   each against the original title digest. No abstracts, biological
   features, target-specific queries or downstream decisions. Use the
   earlier request limits, delays and failure logging. Do not silently
   replace or discard missing records. Do not distribute intermediate
   text features, identifiers or per-record hashes.
4. Inspect the column name and coding only in fit first. Establish an
   unambiguous positive class before building any ranking task. Estimate
   four separate title rankings from fit alone, using word, adjacent word
   pair and character trigram associations, and a regularized linear
   logistic word model. Ties follow slot order. Release anonymous rankings
   and binary decisions in local pool order for development and calibration
   after the corresponding analysis rules have been fixed. Never send
   document identifiers, text or test judgments to an agent.

## Cost and estimands

Each procedure can use all eight reviewed articles in each of the two
support pools. It chooses just two terminal articles before scoring.
A separate evaluator uses all eight terminal judgments for the paired
audit. Subsequent development waves may use earlier terminal audits
only if the same amount of supervision is available to every matched
learning control. Count all 24 judgments per episode, distinguish the
two terminal choices from the six extra judgments and report unique
article costs separately from counterfactual scoring.

First quantify disagreement, both directions of change and individual
error opportunities. Give each journal equal weight, use every feasible
episode and compare with the fixed rules on identical pools. Preserve
the 0.02-hit improvement target and the four-contrast family from the
planning study. Keep the observed and expected outcomes distinct.
Count actual rollbacks only when restoring a previously installed version.
Distinguish reversal of a document ranking from rewriting the decision
program itself. No inference from repeated model seeds as independent
journals. No change to production settings. No evaluation release based
on the outcome of this calibration exercise.

The data contract precedes all judgment reads. A separate decision
protocol must precede any development or calibration judgment access.
The calibration audit can begin only after development policies are
locked. Do not tune them after observing calibration outcomes.
