# Can Scientist learn when to try and when to withdraw an upgrade?

An adaptive supervisor earned more than the fixed supervisor on inherited proposals and less on both comparison histories. In the inherited condition, the gain disappeared when one of the four paths was omitted. Exhaustive reassignment of terminal feedback showed that this intervention could not change a single decision to try an upgrade. These results limit what the experiment can tell us about learning from correctly matched outcomes.

## What the supervisor learns

The [five-generation development study](../action-credit/README.md) recorded the payoff of trying an upgrade and the payoff of continuing with it. A fixed rule had originally decided which proposals to install. The present [replay](PROTOCOL.md) changes the decision rule while holding each submitted upgrade and its incumbent fixed. We had already inspected the historical results. No new proposal, model request or manuscript assessment enters this analysis.

The [supervisor](learning.py) starts with the fixed rule. It learns two quantities from completed generations. The first is the value of trying a proposal given the continuation decision that would have been made at the time. The second is the additional value of keeping it after observing a trial. The first calculation distinguishes positive and nonpositive initial evidence. The second also distinguishes positive and nonpositive trial returns. Each represented generation in a group contributes one average. These averages and one current estimate receive equal weight. A positive updated estimate triggers the corresponding action.

All four paths decide before any terminal results from that generation enter the state. A refused proposal still has a recorded trial and terminal outcome in the underlying offline evaluation. This allows a forced prediction of continuation and measurement of missed benefits. A timeout has neither outcome. It contributes zero realized gain per scheduled position and no feedback or regret label. A real service that observes only outcomes for accepted proposals would lack these counterfactual records.

G1 contributes four shared deliveries. G2–G5 contribute 48 more positions across three conditions. The [ledger](../action-credit/ledger.json) records 45 valid proposals and seven failures in those 52 physical requests. Eight extra G5 draws, including four other failures, were never eligible for installation. The 540 replay rows count three conditions, nine supervisors, five generations and four paths. They reuse those same observations. These diagnostic calculations used no additional model tokens. The original token and failure audit remains part of the [preceding study](../action-credit/README.md#execution-and-audit).

## Benefit on identical offers

Mean two-period return over the 16 scheduled positions in G2–G5, in Brier basis points. All policies earn zero when a delivery is missing. A trial followed by withdrawal earns half the trial return. Retention earns half the sum of trial and terminal returns. Refusal earns zero. Figures are rounded after subtraction.

| Supervisor | Inherited | Reassigned prompts | Restart |
|---|---:|---:|---:|
| Fixed | +0.004844 | −0.005107 | −0.021139 |
| Both decisions updated | +0.009650 | −0.011056 | −0.026649 |
| **Both updated minus fixed** | **+0.004806** | **−0.005950** | **−0.005509** |
| Entry updated | +0.003813 | −0.012764 | −0.026649 |
| Continuation updated | +0.010538 | −0.003868 | −0.021139 |
| Both updated with rotated outcomes | +0.009650 | −0.006087 | −0.026649 |
| Preceding generation only | +0.010473 | +0.001101 | −0.021139 |
| Always refuse | 0 | 0 | 0 |
| Always try and withdraw | +0.014465 | −0.006557 | −0.026365 |
| Always retain | +0.006150 | −0.016401 | −0.051937 |

In the inherited condition the four path differences were +0.020473, −0.002175, +0.003361 and −0.002436. Averaging the other three path differences while holding the decisions fixed gives −0.000417. The generation differences from G1 through G5 were 0, +0.024952, −0.003567, +0.008343 and −0.010505. The joint rule trailed the best constant chosen in hindsight in each condition. Neither the path comparison nor the sequence supports sustained improvement.

From G2 onward the joint supervisor tried all 13 delivered inherited proposals, withdrew nine and kept four. The fixed rule refused seven and kept six. On this history, removing missed entry and reducing losses from keeping proposals came with new costs from harmful trials and premature withdrawal. In the restart condition the two changes were both refusals turned into trials followed by withdrawal in G5. Both trials cost more than refusing them. A withdrawal does not refund an earlier trial loss. See the [full cost breakdown](results.json).

## Removing a path from the learning history

The four paths share earlier feedback within each condition. In a [post hoc check](influence.py) we first left one path out of the average while holding all decisions fixed. We then removed that path from all five rounds of supervision and recomputed the decisions on the other three paths. Both calculations keep the originally offered proposals and incumbent rules. Neither regenerates descendants.

For inherited proposals, both procedures gave −0.000417 when excluding path 0. For reassigned prompts, excluding path 3 from scoring gave −0.001167, whereas removing its feedback as well gave +0.008417. For restart the corresponding contrast changed from −0.004241 to zero. This dependence limits what a comparison across paths can establish.

## Which history comparisons can distinguish the policies?

The three columns differ in how the proposals were generated. Independently, the supervisor can receive reassigned terminal outcomes when learning from those offers. A single forward rotation left the inherited and restart decisions unchanged. We then [specified](PERMUTATIONS.md) an exploratory enumeration of every allowed reassignment of G1–G4 terminal outcomes within generation and initial evidence stratum. Every assignment is evaluated on the original payoffs. Reassignment after G5 cannot affect any recorded decision.

| Proposal history | Assignments | Different action sequences | Assignments matching all linked actions | Entry decisions ever changed |
|---|---:|---:|---:|---:|
| Inherited | 1,728 | 1 | 1,728 | 0 |
| Reassigned prompts | 6,912 | 2 | 1,728 | 0 |
| Restart | 82,944 | 1 | 82,944 | 0 |

These counts describe possible interventions on fixed histories. They convey no sampling precision. Reassignments preserve each initial stratum's mean terminal return. If every forced continuation decision in that stratum agrees, the entry feedback for that generation is identical. If trial signs also agree, continuation feedback is identical as well. Group means can change without crossing a decision threshold.

A [post hoc localization](localize.py) found that only the reassigned-prompt condition had two possible trajectories. In G2, path 3 was the only path with a nonpositive trial gain and the only one with a positive terminal gain. Keeping that terminal value on its own path reproduced the linked trajectory under every allowed assignment of the other generations. All other assignments replaced three acceptances with withdrawals. The terminal gain was zero on G4 path 0, −0.16238403 on G4 path 3 and +0.003354125 on G5 path 1. The mean return therefore increased by 0.004970. One avoided loss explains the positive contribution. This pattern does not show that reassignment generally helps.

## Reproduction and scope

Run these commands from this directory with Python 3.12 or later. They use only the standard library and the public numerical ledger. No model, private receipt, evaluation label or service is required.

```sh
python -B -S replay.py
python -B -S check.py results.json
python -B -S permutations.py
python -B -S check_permutations.py permutations.json
python -B -S localize.py
python -B -S influence.py
python -B -S -m unittest discover
```

The [independent decision calculation](check.py) reconstructs the recorded allocations, actions, continuation predictions, gains and regret using rational arithmetic. The [independent enumeration](check_permutations.py) reconstructs all [trajectory multiplicities](permutations.json) by pooling histories with identical accumulated evidence and choices.

This small statistical learner updates its decisions from earlier errors using a specified formula. The formula itself was designed for this replay. The underlying model generated the original proposals, and their descendants followed the original installation policy. A stronger test would independently vary supervision during generation, check on separate pilot material that the feedback intervention can change decisions, and assess later descendants on common new tasks. This implementation changes no production default.
