# Can a learned rule judge a change to another rule?

This secondary test uses the same historical replacements for every arm. The [primary analysis](PROTOCOL.md) asks which ranking to adopt. Here the agent judges a proposed change to the ranking admission rule itself. We specified this comparison while collecting development decisions, before scoring the external panel.

## Fixed historical sample

Take the six linked feedback paths from [the earlier experiment](../attribution-study/results.md). Use G2 through G4 in generation order, then chain order. Each slot supplies its recorded parent and proposed replacement, even when the original decision retained the parent. In the original study eight were accepted, eight reversed and two rejected. All 18 returned a valid proposal. The 17 distinct proposals correspond to 17 distinct ordered changes. Path 5 proposed the same change at G2 and G3. Both opportunities remain. A failed slot would retain the parent and count as a zero-gain change.

The [implementation](../../../scripts/evidence_lab/memory_challenge.py) checks the following SHA-256 digests after normalizing line endings to LF.

| Historical file | SHA-256 |
|---|---|
| [Decisions](../attribution-study/decisions.json) | `610c0b48ed881fadb7842345c08bf42c8c561e89b3cf4f89e146c1b317dd1b50` |
| [Dispatch](../attribution-study/dispatch.json) | `e8fb448ba5dae220c85a9d4838efaa14aa092c05da7e1d1dd3a4680e048ce059` |
| [Lock](../attribution-study/locked.json) | `312faf1fd165d777310d358b9c507af5353136aa75898024b05a8d1cd7339a42` |

## From ranking choices to rule choices

1. Use the graded expert credits and the exact external family triples of the primary study. Within each of 50 triples, evaluate the parent and proposed rules on the same 15 challengers to the reference and all six assignments of the three families to the first check, second check and outcome. For each of the 18 proposals, subtract its mean regret from the parent's mean regret over those 90 comparisons. Round each difference once to integer basis points, with ties to even. Positive values indicate that the replacement reduced regret.
2. In the fixed evaluation order combine three successive triples into one group, without overlap. The first 48 triples give 16 groups. Store the last two triples' gains for coverage and leave them out of the comparison. Each group contains nine connected families. The primary analysis already set aside one additional unpaired family.
3. For each historical slot, use the gains on three triples in all six assignments to signals *x*, *y* and outcome *z*. Apply the admission rule retained by each arm and chain at G0 through G5 to the same *x* and *y*. The score of an accepted change is the magnitude of a negative *z*, or zero otherwise. A rejection or reversal costs the positive part of *z*. Report these three contributions separately. Lower mean regret is better. One percentage point corresponds to 100 basis points of the underlying graded top-ten utility.
4. Evaluate constant retention, unconditional replacement and acceptance on positive mean gain using the same comparisons. Constant retention is coded as rejection. The mean rule records non-positive means as reversals. This convention affects the error labels but leaves total regret unchanged. These checks do not modify subsequent policies.

Each arm contributes 6 paths × 16 groups × 18 slots × 6 assignments, or 10,368 actions per checkpoint. Each fixed control contributes 1,728 actions. Report counts of groups with at least one positive or negative outcome and the sign frequencies of the 864 triple-by-slot gains used, before repeating role assignments.

At G5 compare recorded memory against current-rule replay, permuted feedback, state, empirical learning and its own G1. Report the comparator's mean regret minus that of recorded memory. Positive differences favour recorded memory. Drop each group of nine families in turn, removing every associated path, slot and role assignment. Report the minimum and maximum of the 16 remaining-sample differences.

## Limits and reproduction

Repeated decisions share families, language-model paths, rankings, and historical rule proposals. There are only 16 disjoint groups. The deletion ranges are descriptive sensitivity checks. They supply neither confidence intervals nor independent replication of the primary result. The historical proposals were generated in a previous study and may differ from the replacements an agent would produce here. The earlier BioASQ questions also contributed to current development. This test measures judgment of a fixed historical menu on a different literature source. It cannot estimate the effect of generating better proposals or of following an alternative multigeneration trajectory.

The scoring command requires sealed development receipts and completed primary results. It verifies the history and reconstructs the graded estimates before computing the secondary score. It makes no new model calls and never replaces an existing result.

```sh
python -B -S -m scripts.evidence_lab.memory_challenge --write
python -B -S -m scripts.evidence_lab.memory_challenge
```

The first invocation creates `challenge.json` if absent. The second verifies it. Each output records the 50-by-18 gain matrix in the slot order above and uses zero-based triple indices. [Synthetic tests](../../../tests/rsi/test_memory_challenge.py) check rounding, repeated and failed proposals, grading, grouping, error accounting, pairing and the write boundary.
