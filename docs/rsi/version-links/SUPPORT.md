# Which decisions could the new rules change?

The [decision language](revision.txt) conditions on the sign of the early signal, and on trial sign at continuation. An empty history or an entirely zero outcome group forces the fixed choice. Otherwise the largest allowed correction has magnitude four after scaling by the mean absolute outcome. If the unscaled current estimate exceeds four times the scale, admission or continuation is inevitable. If it is at most minus four times the scale, the answer must be no. Inside those bounds, constant corrections of opposite sign can realize both decisions. A changed decision can still earn the same payoff.

These [calculations](support.py) use the original fixed histories in the [historical development ledger](../action-credit/ledger.json). Each later offer gets a separate upper bound. In particular, there need not be one program that could achieve all of these changes at once.

| G2–G5 | Inherited offers | Reassigned prompts | Restart offers |
|---|---:|---:|---:|
| Scheduled | 16 | 16 | 16 |
| Delivered | 13 | 14 | 14 |
| Entry choice can vary | 13 | 14 | 14 |
| Forced continuation can vary | 9 | 8 | 7 |
| Continuation can change payoff after original entry | 4 | 4 | 5 |
| At least one action can change payoff | 11 | 12 | 14 |

In G3 ten of eleven delivered offers lacked a continuation observation in their group. The remaining estimate was at or below the negative threshold. None of the eleven forced continuation predictions could change on this fixed history. Even a fully revised expression could not improve that stage there. This finding concerns the bounded rule family and these histories. The earlier [credit perturbations](CREDIT_RESULTS.md) used a different learner.

## What the comparisons estimate

Each of the [revision branches](REVISION.md) pools summaries from three sources to write a single rule, while keeping its stage observations separate by source. The sources do not constitute independent training runs. Reset removes access to the installed program when writing its successor. It retains the decisions made by that program. Reassignment changes both the stored evidence and the summaries shown to the model. Differences among these branches include the consequences of subsequent changes to history and model sampling.

The four error summaries sent to the model can overlap. For instance, a trial paying 1 followed by retention paying −3 earns −1 after dividing by two. Trying that offer conditional on retention costs 1, and keeping it costs 1.5. Adding these two diagnostics would count part of the loss twice. The reported regret uses the best feasible action with both outcomes known. It is 1.5 in this example, entirely due to retention. The [numerical comparison](outcomes.py) uses that additive decomposition. Its initial interface test exposed a missing flag for historical controls. Those controls use their original paired outcomes throughout.

A valid generated rule is installed automatically in this development exercise. The rule decides whether to try, withdraw or keep an underlying historical proposal. Its own installation has no learned gate. Comparing revisions on identical new episodes, resetting once per episode and supplying the same earlier observations, is necessary to assess improvements in the decision rule itself. The within-wave variable `last` depends on path order. The order diagnostic allows permutations of simultaneous paths while keeping all historical actions fixed.

Reproduce the fixed-history counts with `python -B -S support.py`. The [independent check](check_revision.py) uses neither the decision interpreter nor the original learner. It reconstructs choices, trial reassignment, training summaries and program inheritance separately.
