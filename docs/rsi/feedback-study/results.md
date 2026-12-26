# Does access to trial history improve the next search?

Direct feedback did not produce sustained improvements in this experiment. Changes in the proposed search procedures and changes in the procedures actually used for prediction gave different answers. The visible arm had a small early advantage before selection. The adaptive rule retained no proposals, leaving both arms with identical predictions. The [earlier decline](diagnosis.md), the [change in proposals here](proposal_shift.md) and the absence of change in the retained procedures are separate observations.

## Primary experiment

We sampled 6,600 Europe PMC records from 2015–2025, excluding five earlier samples. Each of six queries contributed 100 articles per year. Panel A covered protein aggregation, binding and conformation. Panel B covered protein expression, localization and phosphorylation. Each panel supplied two prediction tasks, whether the index listed references and whether it listed supplementary material at retrieval. These labels describe catalog coverage. They need not reflect the contents or quality of a publication.

Two draws on each task gave eight pairs of trajectories. Each pair shared its first proposal. Subsequent calls in one arm saw earlier proposals and evaluations. The other arm saw the current procedure and the same type of historical article summaries. Both evaluators continued to update their decision margins using prior replication failures. This comparison estimates the contribution of making trial history available to the proposer. The [plan](PROTOCOL.md) describes sampling amendments, the schedule, decision thresholds and outcomes.

An initial search procedure, G0, served as the reference. For each evaluation year, including 2025, model fitting used the articles before the preceding year. The preceding year selected among four partitions and a constant prediction. The 2025 evaluation contained 600 unique articles in 348 journals. A gain is a reduction in Brier loss. In contrasts between arms, a positive value favours visible history.

### Proposals and retained procedures

Values are in millionths of Brier loss. Parentheses give journal-clustered standard errors. The first two columns compare each proposal with its current parent before admission. A failed proposal keeps the parent, with zero gain. The last column compares the procedures that survived both checks.

| Checkpoint | Visible gain | Masked gain | Visible advantage before admission | Visible advantage after admission |
|---|---:|---:|---:|---:|
| G1, shared | −394 (687) | −394 (687) | 0 | 0 |
| G2 | 808 (1,164) | −521 (492) | 1,329 (1,139) | 0 |
| G3 | 364 (616) | −40 (596) | 404 (771) | 0 |
| G4 | −73 (639) | −97 (399) | 25 (467) | 0 |
| G4 minus G2 | −881 (1,236) | 424 (207) | −1,305 (1,234) | 0 |

The primary G4 contrast and its change from G2 were zero by construction once every path retained G0. These identical predictions cannot establish equivalence under other conditions. The early advantage in proposals narrowed at G3 as the visible arm lost ground and the masked arm improved. Five of 16 searches changed their selected partition and accounted for about 90% of the contraction. The [paired decomposition](proposal_shift.md) separates changes in partitions, title length cutoffs and smoothing. It is descriptive because both the information available and the random model responses changed between rounds.

At G4 the proposal contrasts were 0 and −862 for the two tasks in A, and +1,050 and −90 in B, in each case for references followed by supplementary material. Averaged across tasks the two draws gave +140 and −91. One masked G4 call repeated a procedure. Omitting its pair in an exploratory sensitivity analysis changed the overall proposal contrast from +25 to −45. The sign was sensitive to a single pair. See [contrasts](contrasts.csv) and [valid pairs](valid_pairs.csv).

### Consequences of rejection and rollback

The automatic evaluator rejected 30 proposals at the initial gate and provisionally installed 25. All 25 were rolled back. The remaining slot failed because the proposal repeated an earlier procedure. We evaluated each valid proposal against its actual parent on the year after the audit. The four follow-up years were 2019, 2021, 2023 and 2025. Each proposal was evaluated on 300 articles. The 55 comparisons used 2,400 unique articles across 916 journals. At the time of each decision its follow-up year was unseen. Earlier follow-up years could inform later decisions. We calculated these comparisons after all trajectories were locked.

| Adaptive decision | Count | Better if retained | Worse if retained | Tied |
|---|---:|---:|---:|---:|
| Reject | 30 | 11 | 17 | 2 |
| Roll back | 25 | 15 | 5 | 5 |
| All valid proposals | 55 | 26 | 22 | 7 |

The most costly decision pattern was a positive audit gain that fell short of the uncertainty margin. Seven of eight such proposals helped in the following year. An example was the first masked G2 proposal for supplementary material in A. Its audit gain was 0.002489. The next-year gain was 0.008215. Conversely, the second visible G4 proposal on the same task passed the earlier rule with an audit gain of 0.001212, then increased 2025 loss by 0.001336. A stricter check prevented that loss. [All decisions](decisions.csv) and [decision reasons](reasons.csv) include both types of error.

Applied to these same proposals, the original rule would have kept 13. Ten subsequently helped, one hurt and two tied. The adaptive rule's mean gain relative to the original was −430 (165) in millionths of Brier loss, compared with −436 (239) relative to accepting all and exactly zero relative to rejecting all. These estimates use one weight per valid request. They compare choices conditional on observed proposals and their original parents. They cannot predict the later proposals an alternative agent would generate.

An exploratory replay kept the estimated risk of nonreplication fixed at one half. The action label changed in five cases. Only one affected retention, with a mean adaptive advantage of −1.6 (1.9) over 55 decisions. Most of the difference from the original rule arose from the additional audit safeguards. Little of it could be attributed to updating the risk estimate. See [action counts](actions.csv), [matched comparisons](action_contrasts.csv) and [fixed risk](static_comparison.csv).

### Interpretation

The eight pairs reuse the same articles across draws and endpoints. The standard errors average repeated contributions at the article level and group them by journal. They are conditional on the fitted searches and do not cover the variation from new model draws, alternative years or sampling frames. The observations support neither a general decline beginning in generation three nor a progressive increase in the ability to self-improve. No model weights changed. No protein property, intervention or clinical outcome was evaluated.

## Exploratory follow-up with the original rule

The absence of retained changes in the primary experiment motivated a [second experiment](original/PROTOCOL.md) in which a successful proposal could pass into subsequent trials under the existing admission rule. We made one fresh paired draw on each of the four tasks and allowed the resulting trajectories to evolve for four generations. This required 28 requests. The procedure accepted six proposals, rejected 13 and rolled back eight. One masked G4 proposal repeated an earlier procedure. No proposals were retained at G3. The [decisions](original/decisions.csv) show that applying the stricter audit to the six accepted changes with the same parents would have reversed all six.

For an additional evaluation, we sampled [300 more articles](reserve/provenance.json) from 213 journals, 50 per query. These articles had distinct identifiers from all previous samples. The same dates, queries and source limit independence. The follow-up was planned after seeing the initial 600-article results. We preserved the training and calibration data and assessed both experiments on this additional sample after locking the calls.

### Feedback advantage under the original rule

Differences in millionths of Brier loss favour visible history when positive. The proposed changes are measured against each arm's own parent. The retained comparisons directly compare predictions.

| Checkpoint | Retained, initial 600 | Retained, additional 300 | Proposed, initial 600 | Proposed, additional 300 |
|---|---:|---:|---:|---:|
| G1, shared | 0 | 0 | 0 | 0 |
| G2 | −254 (545) | 725 (730) | −129 (574) | 788 (765) |
| G3 | −254 (545) | 725 (730) | 596 (398) | 129 (374) |
| G4 | −173 (545) | 818 (725) | −434 (541) | −495 (612) |
| G4 minus G2 | 81 (44) | 92 (65) | −305 (941) | −1,283 (1,205) |

The G4 contrast changed sign between samples. Almost all of that difference came from supplementary material in panel A. On that task, the masked arm gained 1,017 relative to G0 on the initial sample and lost 2,902 on the additional sample. The visible arm matched G0 on both. On the additional sample, the four task-specific G4 contrasts were 0, 2,902 (2,932), 0 and 369 (257), respectively. Averaged over the tasks, the visible arm gained 91 relative to G0 and the masked arm lost 727. The apparent advantage of 818 therefore largely reflected lower performance of the masked arm. See the [initial](original/contrasts.csv) and [additional](reserve/original_contrasts.csv) comparisons.

The small increase in the retained contrast from G2 to G4 in both samples was attributable to one task, supplementary material in B. Both reference tasks contributed zero, and the contrast for supplementary material in A did not change. Before admission the G4 proposal contrasts were negative on both samples. A single paired draw per task leaves substantial uncertainty about variation between model responses.

Replaying the primary adaptive paths on the [additional articles](reserve/adaptive_contrasts.csv) gave a retained contrast of zero throughout. The proposal contrast rose from 1,132 (1,599) at G2 to 1,324 (1,039) at G3 and fell to −762 (575) at G4. Even the timing of the apparent decline depended on the articles sampled.

Taken together, the experiments show that the system can carry forward an accepted procedure, withhold a proposed change and restore the parent after a failed audit. They do not show that access to history yields progressively better proposals or that the adaptive rule improves decisions. The original rule remains the default. The experimental rule is available only by explicit configuration in a private notebook.

## Resource use

The desktop CLI requested `gpt-6.3-astra` with `ultra` reasoning effort. Both arms had the same number of requests, a 360-second limit per request, the same response format and four candidate partitions plus a constant per search. Actual token counts differed. Common G1 requests are counted once.

| Experiment | Shared G1 | Visible G2–G4 | Masked G2–G4 | Input | Output | Total |
|---|---:|---:|---:|---:|---:|---:|
| Primary, 56 requests | 120,928 | 375,887 | 364,455 | 825,944 | 35,326 | 861,270 |
| Follow-up, 28 requests | 60,227 | 185,617 | 181,329 | 412,095 | 15,078 | 427,173 |
| Combined usage | 181,155 | 561,504 | 545,784 | 1,238,039 | 50,404 | 1,288,443 |

All 84 receipts reported token counts, including both failed proposals. The CLI reported 37,196 reasoning tokens within the output totals. It did not report a separate served model identifier or a price. The [primary](usage.csv) and [follow-up](original/usage.csv) receipts record the requested configuration, reconnection notices and elapsed times. These totals cover the two proposal experiments only.
