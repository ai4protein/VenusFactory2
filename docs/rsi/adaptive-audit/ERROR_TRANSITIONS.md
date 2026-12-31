# Do revisions correct previous mistakes?

The same net retrieval change can reflect different learning histories. A revised controller might fix earlier errors but introduce equally many new ones. A delayed observation might also suggest a different correction from the one favored by the terminal panel. This descriptive analysis was specified during source collection and before any writer saw a study report. It preserves all [primary comparisons](ANALYSIS.md) and uses no additional observations.

## Paired choices

For the five [common decisions](CONTROL.md), the scheduled alternatives within a journal and turn stay fixed across revisions. Compare the actions of each pair of adjacent drafts from G0 through G5. Also compare G1 with G5, using the last valid draft if an offer failed. Run all comparisons for each writing history and each source of delayed evidence (aligned, shifted and memory disabled). Require identical menus and identical terminal values within every pair. A different draft can select a different immediate question.

For every decision, use the first applicable row.

| Code | Condition |
|---|---|
| best | The action attains the maximum held-out mean reciprocal rank across all legal actions, including a tie for best |
| miss_both | The controller keeps the incumbent and both changes would improve on it |
| miss_offer | The controller keeps the incumbent and only installing the offer would improve on it |
| miss_restore | The controller keeps the incumbent and only restoring the predecessor would improve on it |
| harm_accept | Installing the offer scores below retention |
| harm_restore | Restoring the predecessor scores below retention |
| other_accept | Installation matches or improves on retention but restoration scores higher |
| other_restore | Restoration matches or improves on retention but installation scores higher |

Count all 64 state pairs, including empty cells. A correction changes a below-best decision to a best decision. A new error changes a best decision to a below-best decision. A different mistake counts as a persistent error. Record the sum of the earlier and later shortfalls from the best score in each cell. The difference between those sums must recover the improvement in the controller score. Report counts and paired utility changes by writer as well as totals across writers. The denominator for correction is the number of earlier errors. The denominator for new errors is the number of earlier best decisions. A zero denominator leaves a rate undefined.

G1 is shared across writing histories within a block. In the G1 to G5 comparison, the earlier choices and error categories must be identical across the three histories for a given delayed condition. This permits direct comparison on the same starting decisions. Later revisions have different starting decisions. Never feed the held outcomes back to any writer. A correction here describes a transfer to unseen questions. It does not imply that the writer observed the evaluation error.

## Evidence on mistakes

The variable e in the [update rule](../../../src/agent/scientist/evidence_lab/audit_policy.py) flags a loss relative to retention when a change was made. For a change not made it flags a better outcome than the action actually chosen. Evaluate this flag separately on the single delayed observation and on the twelve held questions. Tabulate the four combinations of their binary indicators separately by action type, whether that change was chosen, turn, writing history, evaluation condition, and controller revision. Include only available alternatives. Two alternatives can generate two records at the same decision, so their counts must never be treated as a number of decisions.

Use both the scheduled comparisons and the active succession paths. Under succession the available options depend on earlier choices. Do not compare successive native turns as though they offered the same options. The memory-disabled condition still records its delayed evidence. The fifth observation has no later decision in its trajectory. Neither case supports an effect of subsequent learning. Compare observed flags with the held judgments without assuming that either is an infallible estimate of a population effect.

## Reconstruction

Use the original [verified traces](REPLAY.md) and require exact agreement with each recorded controller or active score. Shortfalls use integer units of 1/332,640 for a single decision. Divide summed shortfalls by this factor and the number of comparisons to obtain a change in mean reciprocal rank. The [script](corrections.py) verifies the committed plan and outcome file hashes. It runs only after the primary results are available. A separate process reproduces the full tables and their digest. These tables add no hypothesis tests.
