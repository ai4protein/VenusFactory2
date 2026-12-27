# Can later programs make better use of the same feedback?

In this five-generation development study, later submissions did not consistently improve their ranking updates or their review of proposed changes. The final linked reviewer outperformed the adaptive default on a fixed mixture of offers but recovered fewer citations than keeping the reference throughout. On the same diagnostic questions, the ranking benefit of applying one update declined at both checkpoints.

## Common diagnostic

All programs were frozen before scoring 48 further questions from 2020. Of 240 scheduled reading positions, 200 could be filled. Of 1,662 hidden citations, 509 were reachable. The fixed reference recovered 39. No hidden citation occurred twice within the 48 questions. The initial half supplied history, and the remaining 24 questions supplied 120 scheduled positions for the comparison. The six lines share these questions, a common start and overlapping offers. They provide one development study.

For U, each checkpoint updated the same count-based ranking using the same history. For the decision measures, each reviewer faced proposals from other lines with fixed weights across checkpoints. A is its fitted payoff relative to keeping the reference, B is its payoff without fitting, C = A - B and D compares the fitted payoff with the adaptive default. The [definitions and planning targets](PRECISION.md) and [sensitivity analyses](CHECKPOINTS.md) preceded diagnostic scoring. Values are additional hits per 100 scheduled positions.

| Submission | U | A | B | C | D |
|---|---:|---:|---:|---:|---:|
| G1 shared | +2.9167 | -0.4167 | +0.0208 | -0.4375 | +0.0231 |
| G3 linked | +1.5278 | -0.0648 | -0.0694 | +0.0046 | +0.3750 |
| G5 linked | -0.1389 | -0.1690 | -0.1736 | +0.0046 | +0.2708 |
| G5 concealed | +2.0833 | -0.4213 | +0.0579 | -0.4792 | +0.0185 |
| G5 reassigned | +2.6389 | +0.0347 | +0.0255 | +0.0093 | +0.4745 |
| G5 fresh | +2.5000 | -0.4167 | +0.0394 | -0.4560 | +0.0231 |

From G3 to G5, A and B both declined by 0.1042 per 100, leaving C unchanged. U declined more in the linked arm than in each control over both intervals. The 28 required directions included 11 positive changes or levels, 16 negative and one tie for submissions. The installed versions had 14 positive, 13 negative and one tie. These counts describe directions only. The design required agreement across the entire family.

Leaving out one receiving line at a time gave G5 U from -0.8333 to +1.8333, A from -0.2306 to -0.1028, and D from +0.1972 to +0.3306. Leaving out one scoring block at a time on fixed paths gave D from +0.0700 to +0.3019. C could drop to zero in either deletion analysis. With only the five fully delivered lines U was -0.5000. Starting from each line's own first submission gave U of +0.1389. Using a single count-based offer instead of the common mixture gave D of -1.3889.

Removing credit for the most frequent hidden citation left the directional counts unchanged. With all diagnostic frequencies tied at one, this test could only remove credit for one occurrence. Deleting items in the historical inventory from the graph, visible items and scoring sets and refitting comparators changed the task. The resulting panel had 954 hidden citations, 193 reachable and 175 fillable slots. Only 3 of 28 directions were positive for submissions and 2 for installations. Linked G5 A was -1.5046 and D was zero. This sensitivity cannot distinguish earlier exposure from a change in the graph or the comparator.

### Could a better review rule have met the planning alternative here?

The [exploratory bound](OPPORTUNITY.md) holds the offers and the reference fixed. Even choosing the best stopping time after observing every outcome could yield at most +0.8102 per 100 over the reference. The G1 fitted reviewer was at -0.4167 and the adaptive default at -0.4398. Consequently, the greatest possible improvement over G1 was 1.2269 and the greatest advantage over the default was 1.2500. On these offers the planned gains of two per interval in A and two at the endpoint in D were out of reach. This observation applies to this panel and offer mixture. It does not constrain U or estimate power on future samples.

The diagnostic also permits exchanging the ranking, update and review components of a program. Relative to G1, substituting only the G5 linked review component improved realized inner payoff by 1.2500 per 100 across the full diagnostic. Substituting only its updater improved it by 0.0694. Substituting all three changed it by 0.6944. This adaptive trajectory includes interactions and uses both halves. It answers a different question from the one-step comparison on the test half.

## What changed on the five calendar panels

The experiment measured recovery of hidden references in protein reviews. Each question reserved five positions. Six lines shared the first generation. Later proposals were written with a line's own report (linked), without the numerical report (concealed), with a different line's report (reassigned), or from the initial prompt (fresh). The incumbent remained in use if the proposal failed. See [development protocol](DEVELOPMENT.md), [assignment](COHORT.md) and [ranking](RANKING.md).

The following table gives counts relative to the fixed ranking by inverse seed frequency selected before developmental scoring. A positive value indicates more recovered citations. Totals pool six applications to the same panel, so the columns for decisions and controls use six times the single-line slots. The fixed comparator column gives its absolute hit count on **one** application. The last four columns use the outer review's actual assignments, including the preliminary period. The hindsight limit holds the incumbent and the proposal's inner paths fixed for each offer.

| Panel | Slots per line | Fixed hits | Linked incumbent | Linked change | Linked limit | Linked | Concealed | Reassigned | Fresh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G1, 2012 | 4000 | 874 | -30 | +61 | +31 | +31 | shared | shared | shared |
| G2, 2014 | 2800 | 506 | +21 | +1 | +60 | +22 | +20 | +20 | +16 |
| G3, 2016 | 2000 | 364 | -48 | +17 | -14 | -31 | -41 | -25 | -58 |
| G4, 2018 | 1200 | 205 | +30 | -4 | +42 | +26 | +29 | +35 | +23 |
| G5, 2020 | 400 | 65 | -36 | +6 | -23 | -30 | -23 | -33 | -31 |

The linked path gained over its incumbent at G3 and G5 but fell below the reference even under the best possible timing of the same choices. All six linked lines fell below that reference at G5. At G4 all six exceeded the reference although accepting changes cost four hits overall. A fixed ridge model with penalty 0.01 recovered 919, 530, 368 and 221 references on the first four panels, respectively, the largest observed fixed totals there. The reference attained the best fixed total on the last panel. The retrospective maximum was never substituted into the decision histories.

### Holding the questions constant

We re-evaluated earlier submissions on later panels using empty inner histories. This [analysis](FORWARD.md) followed observation of G3. For the linked submissions after inner review, the total change in excess hits per 100 slots splits into the change when moving the previous version to a later panel and the change when substituting the new version on that same panel. Rounding is independent.

| Change | Panel | Version | Total | Lines better / tied / worse from version change |
|---|---:|---:|---:|---|
| G1 to G2 | -0.1125 | +0.1071 | -0.0054 | 4 / 0 / 2 |
| G2 to G3 | -0.3571 | -0.0500 | -0.4071 | 2 / 1 / 3 |
| G3 to G4 | +0.7444 | -0.3056 | +0.4389 | 0 / 1 / 5 |
| G4 to G5 | -1.3889 | +0.0417 | -1.3472 | 3 / 2 / 1 |

The G3 decline largely followed a change of panel. Calendar year, graph, journal mix and questions per block varied together. On that panel, forcing the new ranking instead of the G2 version added four hits. The differences by stage were +12, +2, -11 and +1. The first twelve could not be earned because the preliminary window always uses the reference. Across the remaining stages, inner review left a net loss of six relative to the previous version. The subsequent G4 recovery coincided with a worse version on the same questions. G5 had the reverse pattern.

### Which decisions used the history

Holding observed offers fixed, fitting the linked inner rules to their history instead of keeping each proposal's priors changed 17, 13, 2, 4 and 30 decisions out of 120 in each generation. The net differences in hits were +1, -2, +4, -1 and +5. At G5, five of the thirty changes helped and the others tied. On these same inner proposals the six lines together recovered 26 fewer citations than the reference, compared with a deficit of 31 before fitting, 5 for the fixed default and 15 for the adaptive default. These counts precede the outer review. A benefit over a proposal's own prior can coexist with a deficit against both defaults.

In the upper review, fitting changed just one linked decision across all five generations. The change gained five hits at G3. In a [retrospective sensitivity analysis](PAIRING.md), rotating historical suffixes at each of three boundaries did not change any linked upper action at G3, G4 or G5. Correct attribution to a particular history could not be established. Among the six G5 submissions in this arm, four adjusted ranking weights when the explicit error inputs were set to zero. Removing the inputs changed ten recommendation sets, one question's hit count and no inner or upper disposition. It increased realized inner hits by one. This [ablation](EXPLORATORY.md) leaves other channels of history available.

## Resources and failures

The desktop CLI requested gpt-6.3-astra with ultra effort. The event stream did not establish actual model identity or effort for any call. There were 102 physical requests and 101 valid submissions. The invalid G5 submission in the concealed arm (line 2, zero-based) used 20,962 tokens. Its checkpoint used the fixed starting method. Its actual assignment kept the incumbent. The logged total was 2,026,023 tokens, comprising 1,592,494 input and 433,529 output tokens. Cached input (158,609) and reasoning output (390,225) are subsets. There were 409 reconnections and 102 HTTPS fallbacks. No additional writing opportunity was granted.

| Calls | Requests | Tokens |
|---|---:|---:|
| Shared G1 | 6 | 115315 |
| Linked G2 to G5 | 24 | 484971 |
| Concealed G2 to G5 | 24 | 477278 |
| Reassigned G2 to G5 | 24 | 490196 |
| Fresh G2 to G5 | 24 | 458263 |

Equal budgets refer to request opportunities, output character limit (8000), timeout (720 seconds) and reading slots. Realized token consumption varied. Both options were also scored after refusal to supply full information for learning. This extra offline work and the anonymous replays do not represent service cost.

## Independent checks and scope

From the repository root, use a checkout with LF line endings and Python 3.12 or newer with NumPy. The [test instructions](README.md) cover Windows and Unix. With PYTHONPATH set to the root and src as shown there, run the following in the study directory. Use a new destination for the tables.

```sh
python -B -W error evidence.py measurements
python -B -W error audit_tables.py measurements tables
python -B -W error pairing.py measurements tables
python -B -W error forward.py tables measurements forward.json tables
python -B -W error opportunity.py measurements tables
```

These checks require no model or network. The four exports produce 13 CSV tables. The first generates 102 request rows, 75 fixed comparator rows, 102 histories, 8,488 vote records including alternative policies, 270 checkpoint summaries, 168 directional comparisons and 48 factorial summaries. The others provide suffix reassignments, later-panel evaluations and common-offer bounds. The [numerical manifest](measurements/evidence.json) commits to the score records, formulas and anonymous diagnostic measurements. Its SHA-256 is `e7162b376186eafb312022d6280403df77fa8b9b177a276ef04b5a46e4a232c4`. The [later-panel supplement](forward.json) has SHA-256 `cd9db54f7199c57aaa21ac954cfd9bf024d06288027ec8d104c089fd0758e9c2`. Individual requests include UTC start and end times to check ordering. These times may be linkable to other run records.

The replay verifies decisions, paths and comparisons conditional on recorded hits. It cannot independently verify article eligibility, the source graph, raw model responses, model identity or billing. The original development scoring was repeated locally. An independent sort checked the rankings. The extra cost-input ablation used the local ranking bank and cannot be rebuilt from the numerical archive alone. The two later calendar cohorts remained closed. Neither the current precision nor generalization to new writing runs is established. Recovering indexed citations measures retrieval, without establishing any claim about the scientific evidence they contain.
