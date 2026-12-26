# Decision learning from delayed evidence

This internal plan precedes the new model calls. It follows an earlier experiment in which a strict uncertainty filter retained no change. We ask whether learning from errors improves admission decisions and, separately, whether later generations grow better at improving a search procedure. All tasks concern bibliographic indexing at the retrieval date. No molecular property or intervention is assessed.

## Cohorts and temporal separation

Draw 100 eligible MED articles per query per year. A and B each contain three new protein-related queries, sampled for 2011–2025. Each panel supplies two tasks, predicting a PDF flag (hasPDF) and at least five recorded citations (citedByCount). Count citations at retrieval. These are retrospective classifications of database records by publication year, not predictions based on historical database snapshots. Older papers have more time to accumulate citations. Exclude previous samples by PMID, available DOI and normalized title. Retain all coverage failures. Any coverage-only amendments must be recorded before evaluating outcomes.

Fit the rate model on all available years before the calibration year. Calibrate on the year preceding the evaluation year. Use the original four partition searches and a constant. For each generation compare the candidate and the parent on a gate, an audit and a subsequent feedback cohort, each refitted independently. The four triples are 2013–15, 2016–18, 2019–21 and 2022–24. Only gate and audit determine the current action. The third year measures the error of that action, including rejected proposals. A whole batch must mature before the next update. Hold out 2025 until all paths are locked.

## Paired allocation

Each of the four tasks receives three model draws. Draws use three different emphases held constant across arms. Both arms receive their own past trials, matured effects, active parent and the same type of pre-gate summaries. Neither receives an arm label, other tasks' responses or a numerical state vector. The comparison intervenes on the update to admission decisions. It does not test the value of showing history to a model.

G1 shares one request per task and draw. G2–G4 use separate requests, alternating order by task and generation. Learning pools the four outcomes of its own draw after each round. The frozen arm always uses the initial rule. This gives 12 shared and 36 requests per arm after the fork, 84 in total. Realized histories and token use may diverge. The common model request is gpt-6.3-astra with ultra effort from the local Codex CLI, one 360-second request per slot, the same schema, size constraints, scoring opportunities and search budget. No redraws for failures or duplicate policies. Record a failed slot as unchanged performance, keep the parent and exclude the slot from supervised updates. Record every receipt and all failures. Retain transport notices separately from new requests. No target token count, identical hardware time or identical realized usage is assumed.

## Updating the decision rule

Gain is parent minus candidate Brier loss. Define s(g,e) = g/(|g|+e+10⁻¹²), with values at |g| ≤ 10⁻¹² set to zero. Here e is the paired standard error clustered by journal. At each stage the adjustment is a shared offset plus one of two offsets according to whether the two searches select different partitions in that year. All offsets and their sum are bounded to [−0.35, 0.35]. All begin at zero.

Reject unless the gate signal plus its adjustment exceeds t/(1+t), with t inherited from the parent. Provisionally admit otherwise. Roll back unless the audit signal plus its adjustment is positive and at least one raw gain is above the floor. Accept otherwise. An accepted threshold applies only in later generations. Rollback restores the exact private parent.

On the feedback cohort count a beneficial rejection as a false rejection and a beneficial rollback as a false rollback. Count a harmful acceptance as a false acceptance. These labels describe one later cohort. Equal losses are ties. Update only the gate for a false rejection, only the audit for a false rollback, and both for a false acceptance. For each error add 0.5 times the signed feedback signal, divided equally across affected stages and then across the shared and matching partition offset. Average increments across all valid slots in the batch before clipping. Do not adjust with a later test result. No update changes model weights.

## Independent decision tasks

Collect C and D separately, excluding all prior samples including A and B, using three new queries per panel for 2021–25. Use both endpoints and all three emphases for each panel. Twelve fresh calls start from the founder and see no error history. They use 2021–22 summaries, 2023 gate and 2024 audit. Each model call is made once. Replay the frozen rule and each of the three learning trajectories at G0 through G4 on every one of these same proposals. Reserve 2025 as the feedback cohort for scoring only. This yields 12 decision opportunities per checkpoint, not 36 independent trials. The articles and prompts are separate. The years, provider and database are shared.

## Outcomes and limitations

Primary decision outcome is the reduction in mean avoidable Brier loss on the independent decisions from G0 to G4. For each opportunity, regret is max(0, feedback gain) minus the gain from the action actually taken. Also report each error type and the fraction correct among non-ties. Inspect every adjacent generation, G4 minus G2, task directions and draw variability. A change from rejection to rollback alone earns no gain. If no consequential decision changes, the contrast is structurally zero. Report valid decisions separately from failed calls.

The live search outcome is frozen minus learning Brier loss on the same 2025 A and B articles at each generation. Report G4 and the change from G2 to G4. Also compare proposal gains relative to each arm's own parent before filtering, realized gains, and regret on the successive feedback cohorts. Replay frozen decisions on the learning arm's actual proposals for a paired diagnostic. These shadow choices cannot reconstruct other paths. A worsening parent can make proposals look better. Improvement against G0 alone is insufficient evidence of a growing capacity to improve.

Use separate averages by task and draw, averaging repeated contributions per article before estimating journal-clustered standard errors for paired effects. For the independent decisions the oracle cancels in differences in regret. Uncertainty is conditional on the fitted proposals. The small number of draws, related tasks and shared journals limit generalization. Require a positive final contrast and consistent gains across generations and tasks to describe improvement as sustained. A negative, flat or inconsistent result remains part of the record. No production policy will be promoted on the basis of these samples.
