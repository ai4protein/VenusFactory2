# Is there a repeatable opportunity to edit another rule?

This development diagnostic is separate from the [paired revision study](../sibling-study/PROTOCOL.md). It does not use the new proposals, the 2020 or 2021 results, any category transfer labels, or the reserved expert assessments. No model is fitted to the evaluation block. There is no new claim of replication. Its purpose is to identify a strong, inexpensive driver before spending a further proposal budget.

## Data

Use only the previously analysed 2022 through 2025 numerical citation recovery panels. For each year order the groups of six review queries using the existing operator split. Use its first 17 groups for the common prior. Use its ten adaptation groups as block zero, and divide its 60 training groups into five consecutive blocks of twelve groups. Ignore unused groups. Each annual ordering is deterministic, not a publication timeline. In each query assign all 16 rankers to eight directed pairs by ascending SHA-256 digest of ASCII vf-editor-support|YEAR|GROUP|QUERY|RANKER. Use original one-based group IDs, zero-based queries and rankers, and the odd position in each consecutive pair as the incumbent, counting positions from one.

One unit is one more top-ten hit by the alternative. Let g be the mean hit difference over the 918 prior pools. Let a be the mean on pools 1–5 of this query and d the mean on pools 1–7. Let B and C be sums over pools 6–7 and 8–9 respectively. The offer enters if

    p g + (1-p) a + r |g-a| > 0.

It remains in use after trial if

    p g + (1-p) d > 0.

A refusal earns 0, a withdrawal earns B and continued use earns B+C. Score mean gain per period in percentage points of top-ten credit. Use exact integer comparisons including ties. No day or month ordering is inferred within a bibliography.

## A deliberately strong simple comparison

Use five targets (p,r) = (1,0), (0,0), (1/2,0), (1/2,1/2), (1/2,−1/2). These encode reliance on the global ranking, current review, both, liberal entry or conservative entry. All use the same observations. A coarse family of methods can use p = j/20 for j in 0…20 and r = k/4 for k in −4…4. This grid is a control for a future open editor, not a restriction on what an editor must propose.

For each consecutive pair of blocks, fit on the earlier one. Score one change on the later block from each unchanged target. Targets always restart. Fit the following drivers by maximum sum of realized return. Break ties by least Manhattan displacement in coefficient values from the target, then smaller j, then smaller k.

- Vary j only, keeping the target's k.
- Vary j and k.
- Vary both with terminal feedback reassigned within each review group and action of the target. Use a one-place cyclic shift in query and pair order, sending the next value to each position. This preserves terminal errors within each target action. A singleton remains unchanged.
- For a descriptive ceiling inside the grid only, pick the best j,k on the scoring block itself. Never credit the ceiling as an achieved score.

Also compare always using the alternative, always refusing, all five fixed policies, and the best single grid point in hindsight on all five scoring blocks within each year. Report results by year, block, target and driver, with ties, counts and returns. Count changes in decisions, gains and losses, and terminal errors by action. Compare the unedited target to each revised rule, separately from the simple global baseline. Every budget comparison here is an enumeration, not a model call.

## Decision before considering a new model study

A repeatable effect of assigned terminal outcomes in this simple driver would require positive mean full minus rotated return, full minus one-axis return, and full minus each of the five fixed controls in every year. The mean over the five starting targets defines the driver result. A gain on easy starting rules alone is weak evidence. If the conditions fail, retain the failure and identify whether the observed ceiling, variation across years, adoption of the same maximizers or generalization to subsequent blocks limits this design. A failed screen says nothing definitive about drivers outside this family.

All blocks are historical. Adjacent pairs share a block. The eight choices in a query share a bibliography. Multiple targets share the same proposed rankings. No independent sampling claim, confidence bound or test of recursive improvement is attached to this diagnostic.
