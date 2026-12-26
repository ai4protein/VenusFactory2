# When should a system change its own admission rule?

The preceding screening study showed a gap between proposal quality and admission. This follow-up was designed after viewing those results. It reuses the 38 development families and their recorded proposals. No previous SYNERGY+ test family is used to train a rule. Previously published CLEF results are public. The two new directed cohorts have already been constructed by a separate process. Only their file digest and coverage have been used in designing the comparison. The decision results on those cohorts will be computed after all model attempts are sealed. Local hashes do not establish external blinding.

## Identical candidate streams

Use the 24 observed parent-to-candidate transitions from the original history arm and one direction for each pair of seven simple rankers. For ranker indices i < j swap if the first byte of SHA-256 of `vf-dir|i|j` is odd. Hold these 45 changes fixed across both arms and four rounds. Outcomes and contrasts can be dependent. The 24 changes were originally generated using development feedback, so these are retrospective training examples.

Sort development families by SHA-256 of `vf-block|family` and deal into eight blocks in rotation. Use two new blocks per round. Within each block evaluate the incumbent and proposed admission rule on every ordered triple of distinct families, taking the first two as sequential checks on the ranker and measuring regret on the third. Regret is missed positive gain or the loss from an accepted change, averaged across the triples and candidate transitions.

## Recursive decision

A proposal specifies integer gate and audit thresholds in basis points, first-stage weight c in percent and signed disagreement penalty p in percent. With first and second gains x and y in basis points, reject when x is at or below the gate. Otherwise accept only if (cx + (100 − c)y − p|x − y|)/100 exceeds the audit threshold. Roll back otherwise. Start with all parameters zero. The incumbent applies this same decision to the two block-level reductions in regret, incumbent minus proposal. Only acceptance changes the next rule. The proposal has no authority to approve itself. An invalid slot retains the prior state. No threshold enters production.

Run six paired chains with one shared first request per chain, then one call per chain per arm each round. The history arm sees earlier false acceptance, false rejection and false rollback costs for incumbent and proposal in each block. The state arm sees only the current rule, which may indirectly encode past decisions. Both use the same proposals to be judged, panel and reading budgets. Forty-two unique desktop requests use the same model request and 360 s limit as the screening trial. Preserve every failed slot without replacement. Slots are matched, token totals may differ.

## External endpoints

Use the previously defined [directed cohorts](../external/PROTOCOL.md) at 20% screening cost. This evaluates transfer of upgrade decisions across historical ranking systems. It does not measure the discovery of new ranking programs. For each year report the mean regret of G0 through G4 over the same ordered triples and the effects of removing each family in all three roles. At G4 the three primary comparisons are history against initial, state and immediate adoption of that round's proposal from the same history. Direct adoption is a one-step counterfactual conditional on the recorded path. Compare descriptively with an equal-weight combination of the two gains (gate −10000, audit 0), unconditional retention and unconditional replacement.

Use crossed family and chain jackknives with t critical values on five degrees of freedom as in the preceding study. Apply Bonferroni adjustment over three contrasts and two years. The two annual samples share connected families. Do not pool them. Report each adjacent improvement in regret and the late minus early reduction (2R2 − R0 − R4). Sustained gains would require positive adjacent changes, an advantage over matched controls and new replications. These descriptive experiments cannot establish that condition on their own.
