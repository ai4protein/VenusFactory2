# Can explicit credit for earlier mistakes change a later decision?

**Exploratory development analysis.** The absence of a difference between adaptive and fixed decisions through G3 motivated this diagnostic. It was designed while G4 calls were in progress, before opening the independent years. It is separate from the two specified assessments. It does not alter any proposal, prompt, primary criterion or deployed rule.

The comparison addresses a limitation of the earlier histories. A language model can offer a different vector of coefficients even if it makes the same choices as before. An alternative approach searches for a gate that would have reduced the cost of actual past mistakes. We evaluate this alternative on the next ranking upgrade at G4 and G5, using only the previously recorded adaptive histories. Both the historical parent and the current offer remain fixed. Decisions by the alternative gate never enter the following prompt. This is a test of one-step choices conditional on recorded proposals. It cannot estimate the effect of installing this gate across generations.

## Proposal algorithm

For each path and generation start with the gate that actually judges the recorded offer. Use that path's completed ranking upgrades from G2 to the preceding generation. Exclude failed deliveries from training and retain them as zero-gain slots in assessment. G1 was a forced initialization. Do not use examples from another path or the overlapping windows used for gate development. With fewer than two valid earlier upgrades retain the original gate.

Use the same family of 201 × 101 × 201 integer gates and strict tests as in the [protocol](../PROTOCOL.md). For one earlier upgrade the payoff of refusal is zero, the payoff of withdrawal is the sum of trial gains, and the payoff of continuation adds the sum of the final gains. Reevaluate the current gate on each completed example. A new gate is eligible only if its payoff on each example is at least as high as that of the current gate on that example. Select the gate that maximizes total earlier payoff. Resolve ties by the smallest maximum absolute parameter change, then the smallest sum of absolute changes, then the lexicographically smallest (u,w,v). The incumbent therefore wins when no improvement is possible.

A control rotates the final gain vectors among eligible earlier examples by one position, pairing each trial with the next example's final vector and the last with the first. Repeat the same search. This preserves marginal terminal outcomes and changes which trial they are associated with. It is an artificial control and can break other associations with time or program identity.

## Evaluation

For each G4 and G5 adaptive offer, compare the original gate, the original fixed gate, the proposal based on matched earlier outcomes and the proposal based on rotated outcomes. Decide with A then B. C is reserved for evaluation. Count changes to the rule, changes to the action and changes in whether a different ranking procedure would be retained. For each branch report terminal disagreements, costs and savings on the same offers. Use the mean across both periods, 16 groups and all 12 paths. Show both generations and all paths including ties. Report costs of the observed withdrawal trial even when cancellation prevented further damage. Distinguish past payoff improvements from gains on later observations.

The number of examples per path is small. Paths share development material, proposals can be identical, and a proposed correction can fail on a later task. Results here are descriptive. The outcome cannot support a claim of replication, independent validation, or improved downstream descendants. No new model requests or edits to the main experiment are allowed by this analysis.
