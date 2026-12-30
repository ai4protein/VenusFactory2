# Replaying the controller on new journals

[Source study](../adaptive-audit/WRITERS.md) programs are immutable. The writer archive, its contracts, metering, the 12 common first drafts and the three ordered series per block must match the original commitments. No LLM calls occur here. The original public replay is required before transferring the programs. A failed writing attempt is present in all applicable histories. Sharing a first draft does not multiply its cost.

Use the [assigned support](support.lock) and the [position-balanced comparison](METHOD_ORDER.md) for each of the 12 blocks and the two topics. Reconstruct fitted priors and method weights exclusively from the committed fit questions in the source study. Cross-check those priors with an independent solver. Recreate the option ranks by a separate pairwise comparison routine.

## Order of operations

1. With `policy_flow.py --plan ARCHIVE_SHA256`, bind the original writer archive, fit panel, support panel, controller code, method order, analysis plans and author overlap flags in `policy.lock`.
2. In a separate process with `--choose POLICY_SHA256`, replay support questions for each writer block and each topic. Save all 24 decision records and their uncompressed checksums, then `routes.lock`. This process has no access to the new evaluation questions or the original evaluation records.
3. In another process with `--repeat POLICY_SHA256`, rebuild the histories one at a time with the [scalar controller](../adaptive-audit/reference_walk.py). Require exact agreement with the [batch controller](../adaptive-audit/batch_walk.py) at every one of the 14 fields including the queried position, action, alternatives, immediate and delayed ranks and both memory values. The receipt `routes_verified.lock` commits to the decision ledger. A later `--check POLICY_SHA256` reruns this comparison without writing.
4. Commit all these decisions to version control before using the verification receipt to generate evaluation questions under [the projection protocol](PROJECTION.md). Open no model credentials or model sessions in the analysis.

A record has six series in cyclic order including offset zero. Decoding each recovers 156 controller settings by support history by five turns by 14 signed integers. The 156 settings are a factorial comparison of replay conditions. They are distinct from the number of model requests, which also happens to be 156. The common-choice rows vary by offset. The succession rows must be invariant. Report actual decisions only once.

The replay code checks Python file opens and rejects network and process calls after initialization. These barriers catch accidental reads. They make no claim about a hostile machine operator.
