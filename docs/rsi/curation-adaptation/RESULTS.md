# Did better drafts lead to better decisions?

With paired feedback, the precision of the latest draft rose between G1 and G5 from 18.20% to 19.76% on ProGene plus DrugProt and from 22.31% to 23.91% on GENIA. The final rankings chosen by the system lagged behind those drafts by 0.689 and 0.644 percentage points, respectively. Correctly paired feedback showed no consistent advantage over displaced feedback in selecting the next reviewer. **Neither collection established sustained improvement in the ability to revise a decision rule.**

## Evidence and cost

The [sample](COMBINED.md) included 301 pairs of distinct abstracts from 161 journal groups. Fifteen pairs determined the fitted controls and four waves of 15 pairs supplied training feedback. The pooled evaluation combined ProGene (21 pairs) and DrugProt (87 pairs) across 49 journal groups. The second evaluation used GENIA (118 pairs from 55 groups). The [original ProGene allocation](LIMITS.md) fell short of the minimum. The pooled study preserved those assignments. A sensitivity analysis omits 15 and five evaluation pairs, respectively, that shared an author key with learning.

On the first article in each pair, every proposal selects two of eight positions for an immediate check and two of eight other positions for a delayed check. Five rounds cover 80 positions. The delayed scores become available after each choice. On the second article, precision is the proportion of 16 positions selected from 80 that overlap a gene or protein annotation. Each position has [twelve numerical features](STUDY.md). The reference depends on the [source convention](ANNOTATION.md). These scores measure agreement with the indexing annotations. They do not establish whether an article's biological findings are correct.

Within each of twelve writing blocks the same initial draft, or the same missing offer, entered all three conditions. Over four subsequent generations, writers received paired feedback, feedback with both articles’ labels drawn from the next pair in the same wave, or no feedback values. All conditions retained their own earlier programs. Each revision could change how the program ranked words, considered new offers, returned to earlier rules, updated memory, selected examples or delegated decisions. The [writing protocol](FEEDBACK.md) used equal numbers of opportunities and equal limits per opportunity. The amount of information and realized token counts could differ.

Each opportunity allowed 1,200 seconds, up to 24,000 ASCII input bytes and at most 8,000 response characters for validation. All 156 opportunities counted against the budget. Three G1 responses in blocks 00, 03 and 04 were excluded after [unexpected client events](TOOL_EVENTS.md). No offer was substituted. The client restrictions were tightened after the first six opportunities. All 144 requests from G2 through G5 used the tighter settings. Comparisons with G1 include that change for the first six blocks. The last six blocks had consistent settings and are reported separately.

| Writing condition | Opportunities | Valid drafts | Input tokens | Output tokens | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared first generation | 12 | 9 | 206,760 | 68,419 | 275,179 |
| Correct pairing | 48 | 48 | 613,562 | 251,656 | 865,218 |
| Displaced feedback | 48 | 48 | 613,729 | 255,694 | 869,423 |
| Feedback withheld | 48 | 48 | 558,729 | 221,481 | 780,210 |

The three failed deliveries consumed 116,900 tokens. The two conditions receiving numerical feedback differed by 167 input tokens across 48 calls. Withholding feedback reduced the input by 54,833 tokens relative to the paired condition. The [ledger](usage.json) records 1,992,780 input and 797,250 output tokens, totaling 2,790,030. The 167,913 cached input tokens and 761,771 reasoning tokens are subsets. The local client recorded 624 reconnections and 30,436.122 seconds summed across concurrent calls. This sum exceeds the elapsed duration. The CLI identified itself as `codex-cli 0.180.0-alpha.5.1`. Every request specified `gpt-6.3-astra` at `ultra` effort. No receipt independently confirmed the serving model, reasoning effort or price. The [records](CLIENTS.md) include failed deliveries in all totals.

## Separating proposals from decisions

The [experiment](DECISIONS.md) kept two histories for each pair of articles. One held the active ranking and its predecessors. The other determined which program would judge the next proposed change. A reviewer could keep, install or restore a ranking, and could pass control to a different reviewer independently. Returning to a predecessor removed the most recent item. A change of reviewer after the fifth decision had no further effect.

The latest valid draft (D) and the active ranking (N) follow the actual sequence. To evaluate succession (S), we changed only the rule that assigns review authority and replayed the same five offers, including any empty slot. For a fixed reviewer (F), one revision made every ranking decision. We then repeated that experiment with past delayed observations and memory removed (Z). The difference L = F − Z measures the value of that history under this intervention. S, F, Z and L use the last four turns averaged over the three proposal sequences. Both decisions and later alternatives can differ between restarts.

The [analysis](ANALYSIS.md) averaged article pairs within journal groups, then gave equal weight to groups and writers. We express precision as a percentage and differences in percentage points. A change of 0.5 percentage points represents 0.08 additional marked positions per list of 16. We required at least this change in S, F and L from G1 to G5 and in N from G0 to G5. Other contrasts required a positive estimate. The [64 comparisons](contrasts.csv) retain individual 95% intervals from 50,000 paired resamples of writers and journals, three adjusted lower bounds, every single omission, the author sensitivity estimate and two client cohorts. Claims require all specified tests in both collections. Individual intervals alone cannot establish any of the four claims.

## Results on the two assessments

Of 32 estimates in each collection, 19 favored the stated direction, 12 opposed it and one was zero. None met all its criteria. The tests did not establish improved succession, better use of history, sustained gains or superior overall performance. The table shows paired differences and individual 95% intervals in percentage points. The last eight rows compare the active ranking under paired feedback with alternatives at G5.

| Comparison | ProGene and DrugProt | GENIA |
| --- | ---: | ---: |
| Succession rule, G5 minus G1 | +0.256 [−0.254, +0.825] | +0.348 [−0.054, +0.759] |
| Change in succession relative to displaced feedback | −0.006 [−0.111, +0.099] | −0.038 [−0.159, +0.053] |
| Fixed reviewer, G5 minus G1 | +0.047 [−0.140, +0.237] | +0.045 [−0.116, +0.244] |
| Value of history, G5 minus G1 | +0.030 [−0.019, +0.103] | −0.024 [−0.081, +0.017] |
| Value of history at G5 | −0.060 [−0.159, −0.002] | −0.053 [−0.141, +0.001] |
| Active ranking at G5 versus G0 | +0.172 [−0.073, +0.502] | +0.288 [−0.075, +0.755] |
| G5 versus displaced feedback | +0.135 [−0.028, +0.444] | +0.114 [−0.155, +0.454] |
| G5 versus withheld feedback | +0.173 [−0.065, +0.484] | +0.316 [−0.010, +0.763] |
| G5 versus taking each valid offer | −0.689 [−1.654, +0.192] | −0.644 [−1.440, +0.130] |
| G5 versus forbidding ranking returns | −0.085 [−0.255, 0] | −0.006 [−0.024, +0.003] |
| G5 versus forbidding reviewer returns | 0 [0, 0] | 0 [0, 0] |
| G5 versus linear regression | −0.592 [−1.615, +0.351] | −1.024 [−2.178, +0.254] |
| G5 versus quadratic regression | −0.798 [−1.994, +0.251] | −1.690 [−2.773, −0.670] |

The latest proposal outperformed the active ranking in all 12 writing blocks on the pooled sample and nine on GENIA. The quadratic fit outperformed the active ranking in all 12 blocks on GENIA. These are comparisons of journal means within blocks. Uncertainty over new journals is appreciable even when block estimates agree in direction.

Before grading, the [lists selected by the reviewers](BEFORE_SCORING.md) already ruled out a 0.5 point increase in L. With one common set of annotations per article, even the most favorable labels allow changes of at most 0.3305 and 0.3404 points. This is a limit on these decisions and proposals. It cannot bound the value of delayed evidence in a different task. At G5 the estimated value of history was negative in every pooled block and in 11 GENIA blocks, with one tie.

## When did the performance diverge?

The [trajectories](generation_means.csv) below use paired writing feedback. D, N and S are percentages. L is a difference in percentage points. A G0 restart uses the original reviewer or succession rule on the complete sequence. Its score can differ from the initial ranking.

| Generation | Pooled D | Pooled N | Pooled S | Pooled L | GENIA D | GENIA N | GENIA S | GENIA L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G0 | 18.8996 | 18.8996 | 18.9957 | −0.0361 | 22.9744 | 22.9744 | 23.0560 | +0.0348 |
| G1 | 18.2026 | 18.8956 | 18.9984 | −0.0905 | 22.3132 | 22.9776 | 23.0563 | −0.0298 |
| G2 | 18.9024 | 18.9580 | 19.0487 | −0.0874 | 22.9007 | 22.9989 | 23.0910 | −0.0735 |
| G3 | 19.2522 | 19.0697 | 19.2273 | −0.1042 | 23.5089 | 23.2066 | 23.3642 | −0.0734 |
| G4 | 19.5121 | 19.1565 | 19.1847 | −0.1112 | 23.6635 | 23.2230 | 23.3052 | −0.0694 |
| G5 | 19.7610 | 19.0716 | 19.2542 | −0.0602 | 23.9068 | 23.2625 | 23.4040 | −0.0534 |

From G2 to G3, the mean draft score rose by 0.3498 points on the pooled sample and 0.6082 on GENIA. The active ranking gained 0.1116 and 0.2077 points. The [source breakdown](source_means.csv) shows a small loss for the active ranking in DrugProt, which accounted for 33 of the 49 journals in the pooled analysis. These three estimates share the same writers.

| Source | Journals | Change in D, points | G2 N, % | G3 N, % | Change in N, points |
| --- | ---: | ---: | ---: | ---: | ---: |
| ProGene | 16 | +0.5534 | 22.0052 | 22.3958 | +0.3906 |
| DrugProt | 33 | +0.2512 | 17.4806 | 17.4570 | −0.0236 |
| GENIA | 55 | +0.6082 | 22.9989 | 23.2066 | +0.2077 |

In the [earlier retrieval study](../feedback-influence/RESULTS.md), G3 raised the mean reciprocal rank of submitted programs on subject headings and citations by 0.001869 and 0.000264. Active performance rose by 0.002567 on headings and fell by 0.003976 on citations. Those tasks use a different metric. The direction of the G3 change in the active program varies by source across the two studies.

The succession score rose at G3 and fell at G4 in both assessments. Of the G3 gains of 0.1786 and 0.2732 points, 0.1394 and 0.2036 arose when the two replays already had different ranking histories available immediately before the choice. The corresponding contributions to the G4 losses of 0.0426 and 0.0590 were 0.0320 and 0.0428. The [decomposition](REVISION_STEPS.md) shows how earlier choices change the alternatives encountered later. An improvement on these paths need not imply better judgment on identical alternatives.

## Refusals, installations and returns

For a ranking decision, a missed opportunity means keeping the current ranking when at least one legal alternative scored higher. A harmful installation or return scored below keeping. Other suboptimal actions are reported [separately](DECISION_ERRORS.md). A flat check gives all the alternatives the same hit count. Here every decision had a current offer. The two contribution columns give the signed changes in active precision in percentage points across all decisions, with journal weights.

| Assessment | Turn | Decisions | Flat delayed | Flat target | Missed / kept | Harmful / installed | Harmful / returned | Install effect | Return effect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pooled | G3 | 1,296 | 1,226 | 776 | 267 / 1,154 | 25 / 141 | 0 / 1 | +0.11163 | 0 |
| Pooled | G5 | 1,296 | 1,219 | 778 | 294 / 1,199 | 9 / 82 | 7 / 15 | +0.00018 | −0.08503 |
| GENIA | G3 | 1,416 | 1,298 | 835 | 287 / 1,209 | 14 / 195 | 0 / 12 | +0.20770 | 0 |
| GENIA | G5 | 1,416 | 1,321 | 819 | 314 / 1,295 | 19 / 115 | 2 / 6 | +0.04427 | −0.00473 |

At G3, 30 installations improved the pooled lists, 25 made them worse and 86 left the number of hits unchanged. GENIA had 68 gains, 14 losses and 113 ties. No return changed a hit count. At G5 the latest draft improved by 0.2489 points on the pooled sample while the active ranking fell by 0.0849 points. Seven of the 15 returns lost hits and the other eight tied. In GENIA, gains from installations exceeded the losses from returns at G5. Counts refer to writer–pair instances and give each instance equal weight. They need not have the same balance as weighted effects.

Eliminating a return throughout a sequence can also change later opportunities. Preventing returns of review authority left all 2,712 final lists unchanged under paired feedback. Before the last turn there were no actual returns of authority in this condition. Preventing returns of rankings changed 18 final lists in each collection. The [sequence contrast](contrasts.csv) therefore answers a different question from the [one-step contribution](revision_effects.csv) at G5.

### Did the delayed check flag the losses?

We compared the grades of the same ranking decision on both articles. A flag means that another legal option had more hits on the delayed block. The check follows the action and can inform later choices only. A tie for best receives no flag. The opportunity count excludes single-option turns. Such turns cannot have a flag or an error. The [paired grades](delayed_checks.csv) summarize the [scheduled cross-tabulations](diagnostics.json). The fraction of errors flagged is a descriptive analysis added after grading.

| Assessment | Feedback | Decisions with options | Flat delayed | Target errors | Flags | Both | Errors flagged |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pooled | Paired | 6,156 | 5,847 | 1,363 | 143 | 21 | 1.54% |
| Pooled | Displaced | 6,156 | 5,877 | 1,283 | 123 | 11 | 0.86% |
| Pooled | Withheld | 6,156 | 5,829 | 1,333 | 136 | 6 | 0.45% |
| GENIA | Paired | 6,726 | 6,255 | 1,412 | 228 | 40 | 2.83% |
| GENIA | Displaced | 6,726 | 6,316 | 1,458 | 202 | 39 | 2.67% |
| GENIA | Withheld | 6,726 | 6,193 | 1,397 | 242 | 71 | 5.08% |

Across the five turns with paired feedback, the delayed grade missed 1,289 of 1,309 missed opportunities, 38 of 39 harmful installations and all eight harmful returns on the pooled assessment. The corresponding counts for GENIA were 1,287 of 1,325, 71 of 73 and five of five. The delayed check ranks two picks on a small sample of the first article. The target grades 16 picks on a different article. Both limited variation and poor transfer can produce disagreement. The design cannot separate those explanations.

### Correcting errors under controlled restarts

Each change compares G5 with G1 on the same sequence of proposals. Review authority is graded on the next decision after turns one through four. Ranking errors here use all five turns under a fixed reviewer. The last three columns restrict comparisons to the same available alternatives. Prior observations may still differ.

| Decision | Assessment | Total | Corrected | Introduced | Same menu | Corrected | Introduced |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Review authority | Pooled | 15,552 | 1,724 | 480 | 6,358 | 416 | 294 |
| Review authority | GENIA | 16,992 | 1,815 | 519 | 7,165 | 438 | 287 |
| Ranking | Pooled | 19,440 | 748 | 679 | 15,700 | 321 | 273 |
| Ranking | GENIA | 21,240 | 752 | 698 | 17,242 | 329 | 283 |

The difference between corrections and new errors for review authority fell from 1,244 to 122 and from 1,296 to 151 when restricted to the same menus. This subset changes the denominator and selects paths that continued to offer comparable alternatives. It cannot estimate how many changes were caused by better judgment. The [transition table](transition_summary.csv) retains each comparison including ties and moves between error classes.

## Sensitivity to the client and author overlap

The following G5 minus G2 differences in percentage points use all 12 writing blocks and only rounds written with the tighter client settings. Earlier drafts may still affect these rounds. The [complete table](contrasts.csv) also gives all 32 comparisons per sample for blocks 00–05 and 06–11 separately.

| Feedback | Pooled S | Pooled F | Pooled L | GENIA S | GENIA F | GENIA L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Paired | +0.2054 | +0.0196 | +0.0272 | +0.3130 | +0.0053 | +0.0202 |
| Displaced | +0.2142 | −0.0053 | −0.0456 | +0.3458 | +0.0213 | −0.0241 |
| Withheld | +0.0451 | −0.0110 | +0.0018 | +0.0770 | −0.0225 | +0.0004 |

In blocks 06–11, which used the same settings throughout, G5 minus G1 changes in S were +0.2759 and +0.4525 points. The corresponding changes in L were +0.0589 and +0.0095. Restricting the evaluation to articles without a learning-author match left 93 pairs in 45 journal groups and 113 in 54. The estimates for change in S were +0.1752 and +0.3141 points. Three pooled estimates changed sign, for succession relative to displaced feedback, change in L at G4 and final performance relative to greedy choice. The active comparison with cumulative transfer became zero. No GENIA estimate changed sign. The comparison with reviewer returns disabled remained zero in both.

## What the experiment establishes

The five rounds generated better late proposals on average. The evidence for learning when to adopt them is weaker. The writing intervention, replay on a fixed sequence and removal of past evidence answer different questions. The observed decisions left little room to measure an increase in the value of history. The delayed check itself seldom distinguished alternatives. To test whether a changing example selector improves a later edit, its effect must be isolated from changes in the initial program, menus, number of examples and writing budget.

## Reproduction

See the [public table guide](READBACK.md), [client checks](CLIENTS.md) and [limits](BEFORE_SCORING.md). The [outcome record](results.lock) has SHA-256 `5606188275a837d3785a9c94ac820a865a6485090f2ae17d6dd965f38ba4d8d4`. In this directory the following commands check the numerical results without fetching papers or requesting another draft. Only the last command requires NumPy.

```sh
python -B -S analysis_tables.py --check 5606188275a837d3785a9c94ac820a865a6485090f2ae17d6dd965f38ba4d8d4
python -B -S verify_steps.py 5606188275a837d3785a9c94ac820a865a6485090f2ae17d6dd965f38ba4d8d4
python -B -S delayed_checks.py --check 5606188275a837d3785a9c94ac820a865a6485090f2ae17d6dd965f38ba4d8d4
python -B verify_inference.py 5606188275a837d3785a9c94ac820a865a6485090f2ae17d6dd965f38ba4d8d4
```
