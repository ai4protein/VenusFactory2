# Follow-up analyses before evaluation

The primary comparison and generation schedule were fixed in `9f276afea0bc1419d96cc6d741aa5be8754243a6`. The additional checks below were specified while model requests were in progress. We had seen aggregate inventory and development decisions. We had not calculated the later decision scores. The score table of nine rankings already existed locally.

## Admission errors

Two decisions can fail at different levels. A rule can accept an inferior ranking on a triple. The rule governing upgrades can also accept a replacement rule whose expected loss is higher. The primary table counts the first kind. The separate [upgrade analysis](../../../scripts/evidence_lab/attribute_upgrades.py) measures the second. It applies each proposed rule and its own recorded parent to the same evaluation triples. A tie is distinguished from an improvement. Multiple labels can lead to the same retained ranking.

For a given round let d be the reduction in later regret under a proposed rule relative to its actual parent. Let a indicate whether the proposal was accepted. For any proposal, the following identity holds.

    a d = max(d, 0) − (1 − a) max(d, 0) − a max(−d, 0)

Averaging yields realized gain as potential gain less the value of rejected or reversed improvements and losses on harmful accepted changes. Failed slots contribute zero realized gain and no observed proposal. The value of an unobserved candidate is unknown. Applying the calculation to archived proposals measures the immediate consequence of each admission on the recorded path. It does not re-simulate a different path.

The linked arm also replays earlier observations under each successive incumbent. Count how often this current-rule diagnostic differs from applying the incumbent that existed when each block arrived. These are reconstructed decisions across all candidate changes. The model never receives an action-by-action transcript.

## Signal and article controls

The [control diagnostic](../../../scripts/evidence_lab/stress_attribution.py) compares the true and shuffled gains within each triple after subtracting their common mean. Measure the correlation over all earlier blocks available to each final prompt. Identical gains can remain in the same positions. For a uniformly random single cycle on ten positions, the expected centered donor for a given slot is the negative of that slot's centered value divided by nine. The deterministic shuffle is a comparison with misattributed evidence, not independent noise.

The [overlap analysis](overlap.md) removes candidate positions that can be linked directly to development articles before repeating the evaluation. This was added after observing shared non-reference identifiers. It preserves the reference lists, question families and ranking comparisons. These are sensitivity estimates. No additional model request is made and no rule is refitted.

Report exact mean reference recovery for each method and for the evaluated policies on the third families. Average first over questions within families. Average the conditional policy outcomes over fixed changes and paths as well. These descriptive percentages have no rounding of individual changes before scoring. They can differ slightly from differences of rounded regret estimates. The oracle chooses between two rankings using the third family's outcome and serves only as a descriptive upper bound for that pair.
