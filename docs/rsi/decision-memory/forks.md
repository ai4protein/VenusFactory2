# Holding the parent fixed

The main trajectories answer what happens when feedback can influence future decisions and hence future inputs. Once trajectories diverge, a difference between arms also reflects the different parents that they reach. This supplementary comparison isolates one proposed update from a common parent. We specified it during collection, after observing early development decisions and before calculating any expert outcomes.

## Matched continuations

Take every parent on the record path immediately before G2 through G5, in all six chains. There are 24 parents. Make two additional requests per parent. Each sees exactly the same incumbent ranking, decision rule, reference, challenger bank, generation and chain.

* The record request sees error attribution under each earlier incumbent.
* The replay request recomputes actions and costs for the same earlier signals under the current policy.

Do not resample a parent, including when the two prompts are identical. Alternate the first position within each pair by generation and chain. Use the same model request, tool restrictions, response limit and timeout as in the main study. A failed attempt counts and leaves the parent unchanged. The 48 new attempts are accounted for separately. They never update a subsequent parent. The driver verifies the main seal before creating the fork manifest. No fork is collected from a tree containing the scored transfer panel.

For each branch submit the proposed changes to the exact admission checks used at that historical step. Use the original development blocks and the same incumbent in both branches. This measures the immediate decision. It does not infer the counterfactual history that a different rule or ranking might have caused.

## Analysis

Compare mean regret on the same reference and 15 challengers, and top-ten credit for the ranker, on the common 50 triples of external families. Evaluate each proposal before admission and each resulting state after admission. Treat the parent as the proposed state in a failed slot and count failures. A positive paired difference favours recorded experience. Describe the full 24-pair sample first. Then separate pairs with different prompt text from pairs with identical text. Even identical requests may produce different parameters. Identical inputs cannot identify an effect of memory. Different inputs arise from past policy changes, so the two strata are not exchangeable.

Report path and triple sensitivity descriptively. Continuations along the same path share earlier evidence. The six chains also reuse development families and a common evaluation panel. No result here adds independent external annotations or alters the eight primary comparisons. The prompts do not contain expert labels and no rule can inspect outcomes from RELISH.

## Evidence

[Collection and replay](../../../scripts/evidence_lab/memory_forks.py) · [Paired scorer](../../../scripts/evidence_lab/score_forks.py) · [Independent checks](../../../scripts/evidence_lab/check_memory_forks.py) · [Requests](forks/calls/) · [Usage and branches](forks/decisions.json) · [Estimates](forks/results.json)
