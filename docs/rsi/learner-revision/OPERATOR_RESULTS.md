# Better forecasts under compulsory use did not improve selection

We tested whether a numerical program could revise a learning procedure for other journals and judge subsequent proposals to replace itself. The first generation produced most of the changes. After that initial installation, only one path replaced its program. That replacement came in the last round. The study provides no example of a second replacement judging a third.

The [experiment](OPERATOR.md) used 360 previously examined development journals and 14,640 papers. The two predictors share all 610 blocks. The first 60 journals supplied a reference fit. Five successive sets of eight groups of six journals provided experience. The same final ten groups supplied a common diagnostic for every program. These ten groups were hidden from the writers, although investigators had examined these data before the experiment. There were three writing sequences. Within each sequence the conditions shared the first submission. The [tables](TABLES.md) report the results separately for both predictors and all conditions.

## Did the proposed revisions improve?

On the heading-adjusted predictor, the mean final benefit of compulsory use of the linked proposals increased from -1.6453 to -1.2568 to -0.9188 Brier basis points at generations 1, 3 and 5. This remained below the unchanged learner at -0.3734 and the strong ridge comparator at -0.8308. The corresponding title scores increased from 5.6381 to 5.7688 to 5.9247, also below the unchanged learner at 6.0485. One basis point corresponds to a reduction of 0.0001 in mean squared probability error.

With admission and continuation decisions enforced, the incremental benefit over the unchanged learner varied as follows. Each entry is the average over the same three linked sequences. A submitted program is scored even if the parent declined it. Installed scores use only the program left in place after the vote.

| Predictor and checkpoint | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|
| Heading adjusted, submitted | 0.3096 | -0.0148 | -0.0038 | 0.1962 | 0.1166 |
| Heading adjusted, installed | 0.3096 | 0.3096 | 0.3096 | 0.3096 | 0.2710 |
| Title, submitted | 0.3200 | 0.1789 | 0.1575 | 0.2408 | 0.2112 |
| Title, installed | 0.3200 | 0.3200 | 0.3200 | 0.3200 | 0.3169 |

The largest decline in submitted returns occurred between the first two generations. There was no shared onset at generation 3. The installed procedures remained unchanged through generation 4. At generation 5 linked proposals exceeded those written with reassigned feedback but fell below masked proposals on both predictors. The masked means were 0.2920 and 0.3580. Masking withheld the reports while preserving the incumbent and the previous disposition. Matching source evidence also failed to improve over both cyclic shifts on both predictors.

In the [fresh-start sensitivity analysis](PRECISION.md), each group began with empty lower history. For submitted proposals the heading-adjusted change from generation 3 to 5 switched from +0.1204 with continuing history to -0.1047 with fresh histories. Omitting any one writing sequence gave fresh-start changes from -0.1467 to -0.0664. The title change remained positive at +0.0858. A benefit conditional on accumulated experience cannot by itself establish a better starting method.

### Separating three changes after examining the results

To understand the drop we [crossed the update, entry and continuation expressions](decompose.py) between generations in each linked sequence. We replayed all eight combinations on the same ten groups, allowing each to acquire its own history. For each component we averaged its marginal contribution over all six substitution orders. The three contributions add to the change in realized benefit. The [calculations](decomposition.json) contain all adjacent transitions and the longer intervals. Two implementations agreed on both predictor scores for all 132 distinct combinations. This analysis describes the roles of the expressions on these data. It cannot identify what prompted the writer to produce them.

| Submitted changes | Update | Entry | Continuation | Total |
|---|---:|---:|---:|---:|
| Heading adjusted, G1 to G3 | -0.1691 | +0.0336 | -0.1778 | -0.3134 |
| Heading adjusted, G3 to G5 | -0.0631 | -0.0469 | +0.2304 | +0.1204 |
| Heading adjusted, G1 to G5 | -0.1816 | -0.0069 | -0.0045 | -0.1930 |
| Title, G1 to G3 | -0.1513 | +0.0086 | -0.0199 | -0.1626 |
| Title, G3 to G5 | +0.0502 | -0.0236 | +0.0271 | +0.0537 |
| Title, G1 to G5 | -0.0936 | -0.0062 | -0.0091 | -0.1089 |

For the adjusted predictor, better continuation decisions accounted for the recovery from the third to the fifth generation. Changes to the update expression reduced benefit over this interval. For both predictors the difference between the first and last generations was dominated by the change in the update expression.

## Did later versions make better replacement decisions?

Among the 39 physical slots there were 22 refusals, 12 withdrawals after trial, four acceptances and one invalid program. Counting the shared initial submissions separately in each path produces 45 rows and ten acceptances. Of 35 valid offers after the first installations, 11 had an action with positive two-period benefit. Six of those offers were refused, four were withdrawn and one was accepted. Two of the four withdrawals earned positive trial returns.

The only subsequent installation, on linked sequence 0 at generation 5, earned +0.003578 points when selected. In the ten-group diagnostic, the change relative to its actual parent was -0.115544 on the adjusted predictor and -0.009380 on the title predictor. Selection used different journals from the diagnostic.

In the [matched comparison](SUCCESSORS.md) each judge faced the same proposals and parents from the other two sequences. Immediate regret for installed linked judges fell from 0.233171 at generations 1 and 3 to 0.216543 at generation 5. All three changes in action were between refusal and withdrawal. No acceptance changed. The difference in subsequent installation value relative to the initial judge stayed exactly constant on each predictor. Resetting the judge's history for every offer gave regret of 0.317335 at all three checkpoints. For submitted judges the corresponding continuing-history figures were 0.233171, 0.195883 and 0.216566. Lower immediate regret can coexist with unchanged selection of successors.

## Did feedback improve restoration?

The [restoration experiment](RESTORATION.md) tested a separate online rule in offline replay. For each distinct offer, the next two groups supplied a monitoring observation and a later check. The rule could restore the displaced parent after the new version ran. Among 38 distinct delivered opportunities, 26 had earlier outcomes in the same monitoring stratum. Only one of the four installations had such observations. On the same offers, using history changed ten shadow decisions relative to the current observation alone. All ten concerned programs that were never installed, eight refusals and two withdrawals. Five changes helped, four hurt and one tied.

The history-dependent monitor, current-only rule and sign-reversed control made identical choices on the four actual installations. Two early installations with negative follow-up benefit were kept. The only restoration came after the final linked installation. The monitoring difference averaged -0.56433 points. Follow-up favored the new version by 0.03711 on the adjusted predictor and favored the parent by 0.01243 on the title predictor. The average favored the new version by 0.01234. Under the specified joint criterion the restoration therefore lost value. In sequential replay those three policies again chose the same active versions. No later proposal could test the effect of this last restoration on future writing.

## Exposure, costs and evidence limits

The writer reports changed under reassignment for all 14 valid submissions on those paths. Eleven such reports preceded a further request. No linked and reassigned writer inputs within the same sequence and generation were identical from generation 2 onward. The reassignment retains the middle target after ordering on preliminary evidence and preserves each group's total trial and audit values. These controls test correspondence between observations and targets. They do not remove all information about previous performance.

The client requested `gpt-6.3-astra` with `ultra` reasoning through local Codex. Every call had a 720-second limit and an 8,000-character response limit. The 39 receipts reported 624,181 input and 230,423 output tokens, totaling 854,604. Cached input of 152,448 and reasoning output of 214,312 are subsets. There were 156 reconnect warnings and 39 HTTPS fallback flags. No receipt supplied a served model identity or price. The run matched request opportunities, timeouts and response limits. Actual token use differed across conditions.

The reassigned submission on sequence 0 in generation 4 failed the numeric constant range check. Its 26,057 tokens count toward the allocation. It supplied no decision feedback and was never resampled. Under the declared fallback the parent remained in place.

The [offline reconstruction](REPLAY.md) reproduces the numerical results. Both [new sampling efforts](ERA_RESULTS.md) stopped before outcome scoring. There is no independent effect estimate from those efforts. These results distinguish better forecasts under compulsory use, lower cost during trial and improvements in the choice of the next learning procedure. They provide no evidence of sustained improvement in that last ability on independent tasks.
