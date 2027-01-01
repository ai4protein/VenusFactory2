# How often do different selectors give a writer the same information?

The [teaching sample](SAMPLE.md) supplied 384 pairs from 205 journal groups in the first wave. Under the twelve proposed orders, the [training screen](training.json) identified all seven classes required for editing. A favorable offer occurred in 326 pairs and an unfavorable offer in 329. Returning to the previous ranking could improve 214 pairs and worsen 298. Actual missed improvements, harmful installations and harmful returns occurred in 304, 223 and 51 pairs, drawn from 193, 155 and 45 journal groups, respectively. The categories overlap.

The [comparison of selectors](comparisons.json) counts only the six alternatives selected for disclosure per writing block. One pair can contribute at most one comparison per block and selector. The table gives numbers of examples among the 72 for each selector. The final column counts blocks containing at least one example of a harmful return.

| First-round selector | Missed improvement | Harmful installation | Harmful return | Other | Blocks with a harmful return |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 20 | 32 | 7 | 13 | 5 |
| Shared G1 | 26 | 26 | 10 | 10 | 8 |
| Paired G2 | 24 | 26 | 14 | 8 | 9 |
| Paired G3 | 26 | 20 | 13 | 13 | 9 |
| Paired G4 | 30 | 22 | 12 | 8 | 8 |
| Paired G5 | 23 | 25 | 17 | 7 | 9 |
| Displaced G5 | 31 | 18 | 13 | 10 | 8 |
| Withheld G5 | 33 | 23 | 7 | 9 | 5 |
| Fixed regret | 20 | 32 | 7 | 13 | 5 |

With paired feedback, the examples changed in 10, 9, 8 and 8 of twelve blocks at successive transitions from G1 to G5. At least two of six examples differed between G1 and G5 in eight blocks, including four of the final six. At least two examples differed from G5 in seven blocks for displaced feedback, eight for withheld feedback and seven each for the original selector and fixed regret. This clears the [minimum separation](SELECTION.md). Some histories still yield the same examples.

## Identical input as a check on variation between calls

In all twelve blocks, the original selector and the fixed regret rule chose the same ordered numerical examples for the first edit. The fixed regret rule takes the largest foregone gains or realized losses. The original rule scores the squared error indicator and squared advantage with equal weights. Their rankings need not agree in every pool. At the first edit everything except the examples is identical within a block. The [message commitments](messages_one.lock) confirm identical requests in all twelve comparisons. Across the 108 assignments, 72 requests were distinct. The G1 and G5 requests matched in two blocks. Each condition keeps its own reserved call, including when another call has identical input.

The following summaries were specified after observing the selections and before requesting any edit. Follow the [original analysis](../common-edit/OUTCOMES.md) for every decision about improvement. In each sample, compare all twelve first edits from the original selector and fixed regret, then compare the shared G1 and paired G5 selectors on the same twelve blocks. Use differences from the former to the latter in each comparison. Count different ranking formulas and different review functions among paired valid outputs. Count a review change when the installation, restoration, credit or authority formula differs. Report the example selector separately. Report missing assignments separately and keep the specified carry-forward convention for their scores.

For each of D, J and L at edit one, give the mean signed difference and the mean absolute difference between the two journal averages within a block. Report how many blocks produced a larger absolute difference between G1 and G5 than between two calls with the same input. Treat differences between absolute effects within 10⁻¹³ on the original scale as ties for numerical precision. Also retain the comparison for the subset with identical G1 and G5 requests. If both G1 and G5 examples are the same but their order differs, keep that distinction. Do not weight a block by its number of repeated prompts.

These comparisons describe variation on this specific set of requests. The second call can depend on the output of the first, including through new example selection. Treat comparisons of later drafts and active scores as consequences of the full path, even when the two initial messages were identical. Differences between calls can also reflect execution order and service conditions. The repeated first requests provide neither a universal noise threshold nor additional independent writing blocks.
