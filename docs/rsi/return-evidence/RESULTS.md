# Did later generations select more useful mistakes?

The fifth-generation selector gave **no sustained improvement** in indexing protein literature. Its final rankings averaged a loss of 0.086 percentage points on keywords and 0.190 on titles relative to the first generation. Both intervals included zero. Only six of the [120 prespecified comparisons](contrasts.csv) met all their requirements. These six compared the final ranking with three simple choices on each task. None of the six groups of tests passed. The study supports neither an improvement in the ability to make a new edit nor a change to the deployed policy.

## What transferred across generations?

Each generation supplied only a function for selecting examples, learned in an [earlier study](../curation-adaptation/RESULTS.md). In each of twelve writing blocks we started nine procedures from the same program. Each selected six numerical examples for a first edit. The resulting program selected its own six examples for a second edit from a different teaching sample. The writer could revise the ranking function, the criteria for installation and return, memory, example selection and the assignment of review. G1 through G5 index the inherited selection rules. Each produced two new edits.

We [screened 28,545 records](SAMPLE.md) from Europe PMC and found 8,930 eligible. Separate journal groups supplied 15 fitting pairs, two teaching waves of 384 pairs each and two assessments of 524 pairs each. The keyword assessment covered 369 journal groups and the title assessment 370. We kept the ten keyword and one title target articles with no matching candidate. Both assessments used the same twelve writing blocks. Replication across references therefore says little about variation across model providers.

The task was to select 16 of 80 positions in an abstract using twelve numerical features. Precision is the fraction of selected words occurring in the article's indexed keywords or title under the [matching rules](MEASUREMENT.md). The search terms *protein* and *proteins* were excluded from the reference. In each assessment pair, the first article supplied immediate and delayed observations. The second provided scores only after [independent replay](BEFORE_SCORING.md). Word identities were unavailable to the writer. These scores measure bibliographic recurrence. Biological validity and the success of a research project were outside the scope of this study.

All [216 editing opportunities](USAGE.md) produced valid programs. The local Codex client requested `gpt-6.3-astra` with `ultra` effort under common limits of 1,200 seconds, 24,000 input bytes and 8,000 output characters. The client reported 2,530,336 input and 2,586,269 output tokens, or 5,116,605 in total. The nine procedures received equal numbers of calls and examples. Realized token counts varied. We recorded all 864 reconnect events. The provider did not independently confirm the model, effort or price.

## Precision across generations

D is the second draft's precision. J is the mean precision of the second reviewer's choices on five common sets of alternatives. N is the precision of the ranking in use after five turns, with the two edited offers entering at turns two and four. In N the reviewer can change and later decisions can depend on earlier ones. The original selection rule also receives both edits. Keeping the starting ranker throughout is a separate control.

| Selector | Keyword D (%) | Keyword J (%) | Keyword N (%) | Title D (%) | Title J (%) | Title N (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 15.758 | 14.411 | 15.158 | 20.100 | 18.062 | 18.940 |
| G2 | 15.698 | 14.394 | 15.187 | 19.825 | 18.045 | 18.843 |
| G3 | 16.038 | 14.399 | 15.417 | 20.181 | 18.079 | 19.163 |
| G4 | 15.631 | 14.375 | 15.110 | 19.733 | 18.014 | 18.827 |
| G5 | 15.544 | 14.403 | 15.071 | 19.594 | 18.056 | 18.751 |
| Original selection rule | 16.032 | 14.389 | 15.565 | 20.246 | 18.035 | 19.317 |
| G5 with displaced feedback | 15.713 | 14.416 | 15.087 | 19.796 | 18.092 | 18.749 |
| G5 with feedback withheld | 15.783 | 14.419 | 15.167 | 19.865 | 18.081 | 18.889 |
| Fixed regret | 15.904 | 14.417 | 15.328 | 19.980 | 18.064 | 18.941 |

The [means](means.csv) give equal weight to writing blocks and journal groups, averaging pairs within groups. G3 had the highest D and N among G1 through G5 in each assessment. The original selection rule had higher N than any of these five on both tasks. A [subsequent analysis](AFTER_G3.md) describes the change in the words selected between G3 and G5.

## Prespecified comparisons

Differences below are in percentage points, with positive values favoring G5. L is the difference in J with and without history on the same alternatives. Parentheses give individual 95% percentile intervals from 50,000 paired resamples varying both writers and journal groups. The [decision rule](../common-edit/OUTCOMES.md) also required positive adjusted lower bounds under writer, journal and joint resampling, deletion and sensitivity checks, and a minimum 0.5 point gain for the first four rows and for N against the starting ranker. Each group required all its comparisons on both tasks.

| Comparison | Keywords | Titles |
| --- | ---: | ---: |
| Second draft D, G5 versus G1 | −0.2143 (−0.5982 to +0.1729) | −0.5065 (−0.9682 to −0.0352) |
| Review J, G5 versus G1 | −0.0087 (−0.0295 to +0.0110) | −0.0053 (−0.0380 to +0.0286) |
| History L, G5 versus G1 | −0.0072 (−0.0239 to +0.0081) | −0.0047 (−0.0323 to +0.0221) |
| Final ranking N, G5 versus G1 | −0.0863 (−0.4470 to +0.2903) | −0.1896 (−0.6344 to +0.2543) |
| N versus the original selection rule | −0.4943 (−0.9224 to −0.1120) | −0.5666 (−1.1036 to −0.1016) |
| N versus keeping the starting ranker | +4.3356 (+3.6430 to +5.0347) | +6.3689 (+5.5581 to +7.1941) |
| N versus always taking the latest offer | +2.2186 (+1.3901 to +3.1422) | +2.2612 (+1.1409 to +3.4774) |
| N versus the immediate winner | +2.6068 (+2.0589 to +3.1553) | +3.7416 (+3.0875 to +4.4205) |
| N versus retaining the original reviewer | +0.0381 (+0.0016 to +0.0816) | +0.0587 (+0.0129 to +0.1192) |
| N versus the full linear fit | +0.2197 (−0.1767 to +0.6006) | +0.8481 (+0.3554 to +1.3410) |
| N versus the full quadratic fit | −1.6095 (−2.1438 to −1.0941) | −2.0066 (−2.6124 to −1.4236) |

Only the comparisons with keeping the starting ranker, taking the latest offer and choosing the immediate winner passed on both tasks. Each was one of 15 comparisons for N per task. The other five groups together accounted for 45 tests per task, none of which passed. The positive differences against the original reviewer had adjusted joint lower bounds of −0.0303 and −0.0148. The quadratic fit used all fitted terms. The set of offers contained only a [compact version](../common-edit/EDITS.md) of that fit.

After removing pairs that shared an author key with fitting, teaching or the two earlier assignments, 130 keyword and 137 title pairs remained. The differences against G1 remained negative for all four outcomes. For N they were −0.1644 and −0.1604 points. The [full estimates](estimates.json) include both six-block subsets and all omission checks.

G5 improved draft precision between its own two calls by 0.2254 and 0.2072 points. The corresponding gains beyond those from a second call under G1 were +0.0405 and −0.1429. Both intervals for these extra gains included zero. An additional editing opportunity and new evidence arrived together.

## When did the reviewer make the wrong choice?

G1 and G5 chose different actions on 749 of 31,440 common decisions for keywords and 883 of 31,440 for titles at the second edit. G5 repaired 169 keyword errors and introduced 192. For titles it repaired 238 and introduced 234. A change in the number of errors need not have the same sign as a change in precision. The number of hits at stake varies by decision, and the [raw counts](changes.json) give equal weight to turns.

The denominators below count decisions on which an error of the stated type was possible, including cases in which the reviewer chose a different action. The reductions are G1 minus G5 error rates in percentage points on **all** turns with the primary journal and writer weights. A negative reduction means more errors under G5.

| Kind of error | G5 keywords, errors / opportunities | Reduction | G5 titles, errors / opportunities | Reduction |
| --- | ---: | ---: | ---: | ---: |
| Kept a ranking when a better alternative existed | 4,570 / 10,529 | −0.0474 | 4,934 / 11,496 | −0.0428 |
| Installed an offer worse than keeping | 2,326 / 8,169 | −0.1046 | 2,644 / 8,560 | −0.1201 |
| Returned to a ranking worse than keeping | 122 / 10,379 | +0.0708 | 172 / 12,394 | +0.1569 |

The point estimates suggest fewer harmful returns, but neither comparison passed the resampling criterion. Allowing rank returns changed N relative to suppressing them by −0.0925 and −0.2222 points. Restoring a **reviewer** is a different action. Before the last ranking choice, reviewers returned control on zero of 340 eligible keyword turns and one of 306 title turns. Suppressing those transfers left both final scores unchanged. This provides little evidence about the value of returning control.

## Was improvement observable?

The [bounds computed before scoring](BEFORE_SCORING.md) showed how few choices could distinguish reviewers. Even the most favorable target labels for the observed lists would have allowed gains in J of at most 0.4874 and 0.4990 points. For L the limits were 0.3757 and 0.4259. Each is below the 0.5 point requirement. These upper limits depend on the actions taken. The study could still measure the magnitude and direction of the actual changes. It could not meet the joint criterion with these choices.

The [larger teaching pool](REPEATED_INPUTS.md) contained harmful returns in 51 distinct first-wave pairs. The selected examples changed across generations in 10, 9, 8 and 8 of the twelve blocks at successive transitions. Only two of the twelve G5 second requests showed a harmful return. Availability in the pool did not ensure exposure during editing.

The original and fixed regret selectors gave identical first requests in all twelve blocks. Even so, their first drafts differed by an average of 0.4865 points for keywords and 0.4767 for titles in absolute value within blocks. For G1 and G5 these averages were 0.7596 and 0.7508. The corresponding review differences were 0.0120 and 0.0330 for the identical inputs, and 0.0166 and 0.0331 for G1 versus G5. The [repeated requests](USAGE.md) measure variation on particular examples and cannot supply a universal correction for noise.

## What did the delayed check reveal?

The [delayed check](SIGNAL.md) scored two of eight positions on the first article after a decision. It flagged a choice when another legal option scored strictly higher. Among all suboptimal choices by the G5 second reviewer, including changes that missed a better alternative, the check flagged 515 of 7,696 keyword errors (6.69%) and 668 of 8,277 title errors (8.07%). Of the 2,062 and 2,172 flags, respectively, 25.0% and 30.8% indicated a target error. All legal options tied on the delayed check for 6,275 and 6,453 errors. Even allowing the most favorable resolution of ties, the best delayed and target options did not overlap on 1,487 and 1,685 of the 31,440 decisions per task.

We [replayed the same choices](INFORMATION.md) while retaining the number of checks and allowing memory updates, but tying all delayed scores. Restoring the observed differences changed 899 keyword and 971 title votes. On keywords it corrected 212 errors and introduced 170. On titles it corrected 210 and introduced 256. The contribution to G5 precision was +0.0098 points for keywords and −0.0246 for titles. Relative to G1, this contribution fell by 0.0108 and 0.0055 points. The comparison holds the alternatives fixed. It gives no estimate of a full trajectory run without feedback.

## Reproduction

The [replay instructions](REPLAY.md) and [supplementary checks](MECHANISM_CHECKS.md) distinguish the published numerical data from checks requiring the original article archive. The [paired reader](read_paired.py) reconstructs point estimates, omission checks and decision flags from the released cells. The [resampling reader](read_effects.py) additionally requires NumPy. Run from this directory.

```sh
python -B -S read_paired.py 3babbb63288f962ee0fcdbf763c92765e7324d002d7e58f2b1a1ae2cb39d50c5 54bdbf8042497f64d8721ec092b710fcb1ee347bb116d2cabb260fd602d0416c
python -B -W error read_effects.py 3babbb63288f962ee0fcdbf763c92765e7324d002d7e58f2b1a1ae2cb39d50c5
```
