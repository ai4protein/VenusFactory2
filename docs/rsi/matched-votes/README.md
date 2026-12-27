# Opportunities to change a mistaken decision

A revised gate can now vote on a common set of bibliographic proposals without being installed. This makes it possible to observe what a rejected rule would do next. The [Scientist module](../../../src/agent/scientist/evidence_lab/matched_votes.py) freezes early observations and votes in an immutable ballot. A separate operation binds outcomes by identity and computes terminal errors and two-period opportunity loss. The host must withhold outcomes until the vote and persist the ballot. An immutable Python object alone cannot prove when an outcome became available.

The historical bank **failed** the [development check](PLAN.md). Revisiting a rule immediately increased the number of observed decisions, yet there was still only one distinct judge path with a matched opportunity after withdrawal and one after acceptance. No fresh model request, training, assessment reuse or production change was involved.

## Evidence

[Replay](replay.py) takes the 16 aligned errors with a next-generation prompt in the [sealed experiment](../venue-editor/README.md). It gives the proposed judge and its controls the actual upgrade evidence from the other 11 paths in that next generation. A recurring error means the evaluating path's current incumbent makes the same type of mistake on a peer's inputs. A previous acceptance can change the incumbent. The original supplier's own choice, counted separately, need not agree.

| Earlier mistake | Histories | Paths with histories | Matched cases | Distinct targets in matches | Paths with opportunities | Changed votes | Errors corrected in matched cases |
|---|---:|---:|---:|---:|---:|---:|---:|
| Refusal | 9 | 7 | 19 | 8 | 7 | 7 | 5 |
| Withdrawal | 2 | 1 | 1 | 1 | 1 | 0 | 0 |
| Acceptance | 5 | 4 | 2 | 2 | 1 | 2 | 2 |

The analysis has 176 evaluation positions and 172 valid comparisons on just 35 distinct submissions. Four positions reuse a missing submission. Of the 22 repeated errors, seven were corrected on five distinct target submissions from three supplier paths. Two changes from refusal to withdrawal still left a terminal mistake. The pooled path count cannot satisfy the threshold of six paths **per error type**.

Across all valid comparisons the aligned proposals corrected 14 terminal errors of the incumbent and introduced five. They reduced the total count from 64 to 55. The independent repeat corrected 12 and introduced five. With the outer audit hidden, seven were corrected and two introduced. The mean of the aligned and repeat returns exceeded the masked return by 0.00554 Brier basis points per evaluation position. Deleting one evaluating path at a time gives a range from −0.00424 to +0.02081. The small difference is sensitive to the path mix. These comparisons share histories, target inputs and development journals. They do not demonstrate generalization or an error-specific learning effect.

## Replay and failures

Use the repository import path as in the [original reproduction instructions](../venue-editor/REPLAY.md). In this directory run `python -B replay.py` to print the [archived observations](exposure.json) and `python -B test_replay.py` to verify them. The sealed ledger is the only numerical input. The first two runs failed before producing any result because the two totals iterated over dictionary keys instead of values. Both computations were corrected before the first archive was written. A separate scalar read-through verified the exposure counts and all five judges' actions and returns.

For the component tests run `python -B -m pytest tests/rsi/test_matched_votes.py` at the repository root. They cover refusal without calling the continuation rule, immutable ballots, hidden terminal outcomes, ties, distinct identities, incomplete joins, numeric contracts and the distinction between terminal error and two-period loss.
