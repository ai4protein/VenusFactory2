# Five generations of decisions on protein literature

The editor changed its recommendations, but the two assessments do not establish sustained improvement. The only positive contrast whose simultaneous lower bound exceeded zero in both panels was a benefit of using twelve feedback articles instead of six **at generation one**. Both populations came from the same indexing service. The outcome is the prominence of an assigned subject heading.

## Design and provenance

The earlier [two-year pilot](../salience-study/README.md) did not reach its development criterion. Its assessments remained closed. The new [sampling frame](SAMPLING.md) used seven other publication years. Of 182,366 annual records, 167,949 had distinct PubMed identifiers and 45,460 papers qualified after exclusion. The [retrieval log](metadata.jsonl) contains 1,109 attempts including a 502 response and an interrupted read. Both recovered on the same request. Two independent implementations agreed on all eligible records. See the [inventory](inventory.json), [interruptions](INTERRUPTIONS.md) and [split fingerprints](roster.json).

| Partition | Journals | Articles used | Complete blocks | Journals absent from pilot fitting |
|---|---:|---:|---:|---:|
| Supervised training | 2,649 | 16,682 | — | 1,304 |
| Development | 360 | 14,640 | 610 | 0 |
| Assessment one | 106 | 4,320 | 180 | 19 |
| Assessment two | 106 | 4,296 | 179 | 19 |

Outside training, 5,522 articles were in incomplete trailing groups. No journal, paper, available DOI or normalized title is shared across the four current partitions. Previous training venues were eligible under the [overlap rule](OVERLAP.md). The new predictors were fitted from scratch. Development met the [coverage criterion](DESIGN.md) on both predictors. The minimum count of journals with a specified action and sign of terminal benefit was 32 for the adjusted predictor and 29 for the lexical predictor. The [independent verification](verification.json) covered 385,762 development probabilities and 95,160 numerical summaries.

The [protocol](PROTOCOL.md) separates an edit to the forecasts from a decision to try, withdraw or keep it. In each path the incumbent uses the same two voting rules to judge a proposed successor on six groups of journals. G1 initializes the path. G2 through G5 can replace its procedure. Consequences of the first actual vote are available at G3. A successful self-revision would have to improve performance on independently assigned journals at equal feedback and application budgets.

| Local commit | Stage completed before the next step |
|---|---|
| `e4a8ac9` | Sampling specification |
| `deac05e`, `cb960ff` | Allocation, estimators, learning conditions and comparisons |
| `fe92e12` | Interrupted-read accounting |
| `9013513` | Blind inventory and journal membership with prior fitting strata |
| `609c30b` | Verified development support |
| `9ee4633` | [Request registration](registration.json) with seed and 69 source fingerprints |
| `a67f0e6` | [Frozen decisions](ledger.json), [receipt hashes](sealed.json) and [independent review](campaign.json) |
| `5f86918` | All four numerical assessment panels and both result files |

These are local repository commitments. They do not provide a third-party timestamp.

## Realized budget

There were 12 paths, 5 generations and 7 conditions. Within a round a shared prompt used one delivery except for the deliberate repeat. The 420 logical positions used 256 actual requests in 208 distinct prompts. We requested `gpt-6.3-astra` with effort `ultra` using desktop Codex CLI 0.180.0-alpha.5.1. The service model and monetary charge were not reported. The study equalized opportunities, article observations, tools and timeout. Actual token costs differed.

| Generation | Physical requests | Valid responses | Timeouts |
|---|---:|---:|---:|
| G1 | 12 | 12 | 0 |
| G2 | 36 | 36 | 0 |
| G3 | 60 | 59 | 1 |
| G4 | 73 | 71 | 2 |
| G5 | 75 | 69 | 6 |
| Total | 256 | 247 | 9 |

All 247 valid responses reported usage, with 4,189,661 input tokens and 1,155,417 output tokens. The **5,345,078 known tokens** already include 1,566,720 cached input tokens and 1,082,994 reasoning tokens. Usage on all nine timeouts remains unknown. The receipts record 988 reconnection notices and 247 HTTPS switches. No failed delivery was replaced. The independent replay verified 840 historical feedback entries, 327 votes and 1,962 vote components. There was no production policy change.

## Transfer results

Numbers are reductions in Brier loss, in units of 0.0001. A forced edit measures the final period, whether or not the decision rule would accept it. A policy return measures the two periods including periods spent trying and withdrawing a change. Values below refer to the adjusted predictor and the original major-topic definition. All 12 paths and both panels are retained.

| Outcome | Panel | G1 | G2 | G3 | G4 | G5 |
|---|---|---:|---:|---:|---:|---:|
| Installed procedure, forced edit | One | 2.484 | 4.342 | 4.587 | 5.236 | 5.255 |
| Installed procedure, forced edit | Two | 6.373 | 7.144 | 7.418 | 7.915 | 8.028 |
| Submitted procedure, policy return | One | 2.288 | 3.775 | 3.632 | 3.626 | 3.470 |
| Submitted procedure, policy return | Two | 5.325 | 5.664 | 5.336 | 5.371 | 5.323 |
| Installed procedure, policy return | One | 2.288 | 3.102 | 3.268 | 3.796 | 3.722 |
| Installed procedure, policy return | Two | 5.325 | 5.477 | 5.481 | 5.425 | 5.366 |

Submitted policy returns declined in both panels at G3. The installed versions increased by 0.166 and 0.004. They declined by 0.073 and 0.059 at G5. Neither generation is established as a reproducible turning point. The grid selected for policy return gave 3.085 and 6.485. Regression gave 2.809 and 6.013. No ordering held across both panels.

| Paired contrast | Panel one, estimate [simultaneous interval] | Panel two, estimate [simultaneous interval] |
|---|---:|---:|
| G1 forced edit, 12 versus 6 articles | 7.503 [0.098, 14.908] | 10.758 [1.636, 19.879] |
| G5 forced edit, 12 versus 6 articles | 2.774 [−0.754, 6.302] | 5.006 [0.517, 9.495] |
| G5 minus G1, forced edit | 2.770 [−7.587, 13.127] | 1.655 [−9.458, 12.768] |
| G5 minus G1, policy return | 1.435 [−4.632, 7.501] | 0.041 [−5.696, 5.777] |
| G5 minus G3, policy return | 0.454 [−2.520, 3.429] | −0.115 [−2.135, 1.905] |
| Late minus early slope, policy return | −0.263 [−2.917, 2.391] | −0.135 [−2.469, 2.198] |
| G5 policy versus masked outer feedback | 0.363 [−1.343, 2.070] | −0.103 [−2.073, 1.867] |
| G5 policy versus fixed supervisor | −0.021 [−0.547, 0.504] | −0.130 [−1.212, 0.953] |
| G5 versus G1 judging the same upgrades | 0.062 [−0.334, 0.459] | 0.014 [−0.381, 0.409] |
| G5 versus forced continuation of the same trials, outer votes | −0.189 [−0.694, 0.317] | −0.118 [−1.181, 0.945] |

The [first](results-one.json) and [second](results-two.json) reports retain 82 inner and 16 outer comparisons apiece. Each family used 60,000 paired crossed resamples with multiplicity adjustment. All outer intervals included zero. This does not establish equivalence. The bootstrap conditions on the realized training and development samples, providers, procedures and matched offer bank. There were only twelve paths. Each primary outer evaluation used 17 disjoint groups of six journals. Repeating with twelve journals per position produced only one group per panel.

## Decisions and limitations

Across the aligned line there were 47 actual replacement decisions and one failed submission. Terminal error counts were 11 of 17 refusals, 3 of 9 withdrawals and 7 of 21 acceptances. At G5 the outer judges on matched attempts reduced terminal losses from refusal by 0.354 and 0.764 relative to G1. Losses from retention increased by 0.071 and 0.168 and losses from withdrawal increased by 0.256 and 0.596. The estimated two-period savings from corrected decisions were 0.266 and 0.235. Newly introduced losses were 0.204 and 0.221. These are different accounting periods. Each comparison remains uncertain.

The fixed supervisor and the adaptive supervisor shared 44 of their 48 post-initialization requests. Only one of the 12 paths both diverged in the installed parent and subsequently produced different valid submissions. Repeating an identical prompt also produced different programs. Divergence alone cannot identify a causal effect of self-modification.

The fixed quarter-edit reference in panel two supplied only four journals with withdrawal followed by negative terminal gain. This missed the six-journal interpretation requirement for individual block error types. Retain the aggregate analysis and withhold that attribution. On changing from equal journals to equal papers the second panel's G5 minus G1 policy estimate changed from +0.041 to −0.160. Using the descriptor flag alone with the original fitted probabilities yielded policy changes of −198.21 and −196.78. These are differences relative to high G1 gains under a shifted definition, not negative absolute gains.

Among the 19 previously absent venues in each panel, G5 minus G1 policy estimates were +2.447 and −1.269. A strong positive claim about learning across sources, accelerating research or biological discovery is unsupported.

See [software validation](VALIDATION.md), [replay instructions](REPLAY.md) and [exploratory follow-up](FOLLOWUP.md).
