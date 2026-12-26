# How the new studies bear on RQ3 and RQ4

This is an internal manuscript assessment. The [previous evidence inventory](../screening-study/claims_audit.md) identifies the local LaTeX sources. A second check matched the SHA-256 digests of the main article (`1e2bb9e321de02d77a6c0469b488a88f905509e48810ebc7ac922c5d4d5161cd`) and supplement (`e8dcc9c81acd419b566778d88408c4ac9c1206998b6eda0e65425a03fdb6054a`). The submission status of any online document was outside the review.

## Keep the three questions distinct

| Question | Test and experimental unit | Limit on inference |
|---|---|---|
| Does an earlier error record improve a later decision? | [RELISH](results.md). Compare current-rule replay, permuted feedback, state alone and the empirical learner on common alternatives. Six paths cross 50 triples. | Similar prompts limit the contrast. Identical prompts cannot distinguish feedback mechanisms. |
| Does the retained search improve? | Compare actual top-ten credit on the same candidate sets. Keep the starting ranker, fixed menu and later checkpoints visible. | A gain in decision quality on common comparisons need not improve the retained ranking. Recovery within known pools measures neither literature-wide recall nor scientific utility. |
| Does the system become better at deciding whether to change itself? | [Withdrawal study](../withdrawal-study/results.md). Apply frozen decisions to common rule substitutions in 26 additional topics. Compare changes in the rate of improvement against two controls. | The six trajectories remain the same. Reusing a rule on more judgments does not create an independent learning trajectory. |

## Relationship to the existing manuscript

The existing RQ3 analysis concerns a numerical learner, with its own decision criterion and a reported failure to meet it (main lines 33, 94 and 212). The RQ4 comparison on that cohort is uncertain (lines 104 and 140). The later literature classification outcome concerns review indexing (line 143 and supplementary lines 265–279). The original reversal analysis follows individual changes within previously recorded paths (lines 152 and 219, supplementary lines 317–319). These analyses remain separate from expert relevance and two-period opportunity loss. Joining their outcomes into a single trajectory would change both the task and the scale during follow-up.

The new experiments allow an agent to supply structured parameter changes. The [method](PROTOCOL.md) fixes the retrieval components, rule family, feedback representation and available operations. A change in a cutoff demonstrates adaptation within that space. It does not establish improvement of the proposal mechanism, unconstrained method development, discovery of a biological relationship or an improvement in protein properties.

## Why early rejection needs separate evidence

The original objective prices acceptance and retention. Its loss is identical whether retention occurs before or after the second check. [Two distinct policies](../withdrawal-study/gate.md) can therefore agree on every final decision while disagreeing about which alternatives to trial. The earlier action remains visible in the ledger, but the final score alone cannot assign it value. The new transfer test charges provisional decisions. It cannot retrospectively establish that a model trained on final losses learned the cost of a trial.

A stronger experiment would compare prospective workflows under an equal reading allowance. It would record whether a reviewer found a relevant source, how many irrelevant sources were inspected and whether a changed procedure was correctly withdrawn. Before learning, ensure that the initial rule can reject, that both immediate and delayed costs are observed for the same proposal, and that the effect of stage-specific feedback can be isolated with a randomized control. Validate the learned procedure on a separate set of trajectories and independent assessors. The [closest literature](positioning.md) already distinguishes selection from proposal quality and uses conditional replay, so these design features alone cannot support a claim of general self-improvement.
