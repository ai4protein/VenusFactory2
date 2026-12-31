# Two early interruptions and a change in client settings

The [first review](INTERRUPTION.md) recorded a rejected delivery in the shared first generation. In the second batch, the added observer recorded one `item.completed` of type `tool_call` in each of blocks 03 and 04. Those calls stopped the trial again. The observation identifies the event class. It does not establish the tool name, arguments, whether its work succeeded or whether it accessed data. No rejected answer contributes to any program, for any condition. These records do not support a claim that the client never attempted to use a tool.

| G1 block | Input | Output | Total | Cached input | Reasoning output | Accepted for scoring |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 03 | 31,233 | 7,829 | 39,062 | 15,481 | 7,570 | No |
| 04 | 31,172 | 8,025 | 39,197 | 15,481 | 7,759 | No |
| 05 | 15,482 | 3,141 | 18,623 | 0 | 2,944 | Yes |
| Both batches, blocks 00–05 | 140,106 | 39,503 | 179,609 | 46,441 | 38,166 | 3 of 6 |

The second stop log has SHA-256 `318263d30cc817af4992d43f48b06cf0309d448069e575d95312c20758aeba73`. The new events occurred at 105.186188 and 105.185580 seconds in blocks 03 and 04, respectively. All six slots have known input and output counts. Both batches occurred before the first feedback manipulation and before any assessment annotations were released.

## Prospective restriction

These events motivated a change to the remaining 150 calls. The [original experiment](writers.lock) did not anticipate the need for this change. The original reader and ordinary recovery command still reject the interrupted history. The [new entry point](client_review.py) requires both closed batches, exact receipt hashes, the unchanged six charges, exclusion of all three failed programs, and the original binary. Keep the two sets of settings identifiable in the ledger. Never repeat a reserved opportunity.

Retain every existing option, including the read-only sandbox, fresh temporary directories, the lack of shell and multi-agent tools, and the fixed output schema. For the 150 unissued calls request disabled web search, no saved memories and no subagents. Explicitly disable applications, plugins, browsing, tool suggestions, image viewing and generation, sleep, the second multi-agent feature and shell snapshots. The [local feature and help checks](client_features.json) used no model turns. The feature listing continued to show unified execution enabled in a separate check even when asked to disable that flag. We do not count that as an effective restriction. A feature listing cannot certify the absence of client events.

The supplemental [client adapter](restricted_delivery.py) compares the actual arguments, working directory and environment with their exact permitted values. It rejects the older command. It reads output with the same reader and the same validator, recording only an enumerated event category, a recognized tool label if available, status and time for any rejected item. It retains no arguments or tool results. All previous terminal conditions still halt further dispatch. Every branch uses the same limits, request model, effort, message builder, numerical language and decision thresholds.

## Interpretation

Analyze all twelve writing blocks as assigned, including absent offers. Report the first six and second six G1 blocks separately for implementation checks. All 144 feedback-conditioned opportunities from G2 through G5 are subject to the tighter configuration. No arm receives additional calls. The six earlier assignments could still influence responses to later feedback. A contrast between G1 and G5 therefore does not isolate a generation effect from this implementation change. In addition to the required individual deletions, give descriptive point estimates for all 32 contrasts on blocks 06–11 alone, which have no exposure to the earlier configuration. Keep any failure in that subset. Also report G2 through G5 changes in S, F and L by arm on all twelve blocks. These descriptive checks cannot replace or relax the original requirements. Evidence from this amended series alone is insufficient for a confirmatory claim under one fixed client configuration.
