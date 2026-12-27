# Does a better forecast need a better supervisor?

A decision procedure can improve the handling of errors and still be constrained by the alternatives it receives. In a development task about the timing of protein literature searches, a journal-level statistical estimate beat the best attainable combination of four proposed revisions. We therefore distinguish the ability to produce better candidates, the choice of which to try, and the decision to retain or withdraw them.

## What changed between generations

The [earlier study](../version-links/README.md) compared previously generated programs. It could not measure how the decision to decline an update affected the next proposal. In the [new loop](LOOP.md) a model writes two numerical scoring functions. One judges whether to try a revision and the other whether to retain it. The same functions evaluate revisions of bibliographic estimates and possible replacements of the decision procedure itself. Separate histories at the two levels prevent a gain on a single forecast from entering the record of a program replacement.

The installed rule judges its proposed successor. Only retention changes the program. A refusal or withdrawal leaves a record of the foregone outcome that can influence later decisions even if the program is unchanged. This feature requires offline observations of outcomes that would generally be missing after refusal. All rules receive the same two preliminary measurements. Entry is fixed before the trial and continuation before the final assessment. A declined proposal earns zero, withdrawal half the trial gain and retention the mean of the two gains.

Each of three writing sequences started with one common proposal and then split into three branches. All branches knew the actual installed rule, the previous proposal and its disposition. The linked branch received cumulative reports of the candidate's decision errors. The masked branch received only the initial report. The third branch used reports from reassigned trial and audit results. Only the reports to the writer changed by design. The decision procedure itself received correctly matched outcomes. Differences in programs and choices could then accumulate.

The writing exercise used seven previously examined groups from [a version-matching study](../version-links/TRANSFER.md). The first supplied initial experience. Groups 2 through 6 assessed proposals and provided feedback in sequence. Group 7 was withheld from the writer and provided a common readout. All seven were known to the investigators. The model received only numerical reports and arithmetic expressions, with neither paper identifiers nor raw records. The [calendar study](LAG_PROTOCOL.md) used a separate population and could not feed its scores back into the writer.

## Observed replacement decisions

The [39 separate calls](pilot.json) delivered 39 distinct programs. The three first calls were shared across conditions, giving 45 path decisions. Across the 39 calls there were nine retentions, 25 withdrawals and five refusals. Each of the nine paths installed a single change, six at revision 2 and three at revision 3. Of the 24 proposals evaluated by a successor, 20 had zero trial and audit value and none admitted a positive return under any legal decision. The absence of a second installation provides little information about the ability to spot a valuable successor.

The three first calls all produced the same replacement measurements. Two preliminary ties led to refusal, followed by a positive trial value and a zero audit value. With that observation the starting adaptive rule tried all nine second proposals. Removing the missed opportunity on those same proposals would have led to nine refusals. All nine installations agreed with the starting adaptive rule replayed on the same opportunities. Across all decisions the evolved rules changed four actions relative to that comparison. One avoided a loss of 0.145 points. The other three had no payoff difference. Of the 25 withdrawals, 23 had zero final value. The other two avoided losses that the starting rule would also have avoided. The [conditional replays](diagnostics.json) fix the proposals, so they cannot reconstruct the writing paths of an alternative supervisor.

Reassigning the first results changed the pairing of 20 observations without crossing the preliminary sign groups. All three pairs of linked and reassigned prompts at revision 2 were [identical](writer_check.json). Their different outputs therefore measure sampling variability at that step. The prompts diverged from revision 3. On the common historical readout the mean linked score fell from 0.23 at revision 1 to -13.99 at revision 5. The final masked and reassigned scores were -3.79 and -13.06.

## Why the relative gain increased as forecasts worsened

The new task estimates whether a protein-related publication first entered Europe PMC more than seven days after its first publication date. The [population and limits](LIMITS.md) describe the retrospective dates and exclusions. Only four disjoint journal panels were feasible. The plan required eight. The following are descriptive results for the 359 scored records. Each cell averages eight scored windows per panel, four panels and three writing sequences. One Brier basis point equals 0.0001 less squared probability error than the running pooled estimate. The columns change the evidence available to the decision rule. The writer used linked feedback throughout this table.

| Installed checkpoint | Full history | Reset each wave | Reassigned history | Executed decisions only | Full minus reset |
|---|---:|---:|---:|---:|---:|
| 1 | 267.82 | 264.64 | 264.90 | 263.85 | 3.19 |
| 2 | 265.71 | 217.38 | 257.21 | 216.81 | 48.33 |
| 3, 4 and 5 | 260.14 | 161.22 | 240.95 | 168.66 | 98.92 |

The absolute score declined by 7.68 points while the reset score fell by 103.42. In two of the three sequences, resetting made retention impossible by revision 3. For sequence 0 the empty-history score reduces to a nonpositive disagreement penalty. For sequence 2 it is the minimum of a preliminary score and zero. Both require a strictly positive value for retention. The two sequences withdrew all 44 and 40 admitted trials, respectively. Across all three sequences premature withdrawals under reset rose from 6 to 61 of 192 replayed opportunities. With full history they rose from 3 to 10. Replays reuse the same papers.

[Exchanging one decision function at a time](interactions.json), rebuilding the history of each combination and averaging both orders attributed -0.84 points to entry and -6.84 to retention between checkpoints 1 and 3. The retention contribution remained negative after dropping any one panel or any one writing sequence. Scores were unchanged from 3 through 5 because no more rules were installed.

At checkpoint 5 linked writing scored 7.32 points above masked writing and 10.37 above reassigned writing. The previous statistical supervisor scored 268.37. Twelve of the 22 numerical comparisons fell below the [planned margin](lag_estimates.json). No sustained improvement was demonstrated. A separate [bound on feasible actions](BOUNDS.md) showed why improving the supervisor alone could not match a strong journal estimate on these records. Giving a selector more options and [training it on errors](NOMINATOR.md) also failed to improve on that estimate.

## Why a successor could not improve on its own predecessor

In the 24 decisions after an installation, none of the assigned successors offered a positive payoff. The [exchange experiment](EXCHANGE.md) preserved each incumbent and its factual history but evaluated other proposals on the same comparisons. The counts give the number of decisions where **some** legal action on **some** proposal in the indicated set had strictly positive value in hindsight.

| Revision | Decisions after installation | Assigned | Same revision | Up to that revision | All 39 | Five simple controls | Perfect lower decisions |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3 | 6 | 0 | 2 | 5 | 6 | 6 | 6 |
| 4 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5 | 9 | 0 | 8 | 8 | 8 | 8 | 8 |
| Total | 24 | 0 | 10 | 13 | 14 | 14 | 14 |

In revision 4 even perfect choices among the underlying forecasts could not improve on the incumbents in the two windows that determined payoff. In revision 5 eight incumbents could have benefited from another proposal written at the same stage. The reason for the absence of a second installation therefore differed by round. The nine distinct programs written in each of revisions 3, 4 and 5 produced only three, four and five distinct sets of four measurements, respectively.

The best same-round assignment and action in hindsight would have yielded a mean of 0.157 Brier basis points. Giving all nine same-round candidates equal weight in the comparison and letting the incumbent decide yielded -0.0162, compared with -0.0091 for the assigned proposal. The starting rule given the incumbent's own prior observations on these same crossed comparisons would have yielded -0.0793. These are conditional one-step scores. Replacing earlier decisions would have changed the histories and the subsequent proposals.

Of the [216 pairings](exchange.json), 27 had a profitable action available. The actual rules gained on six, lost on 17 and tied on 193. A [follow-up count by donor](donors.json) attributed all six gains to trials of a single revision 5 program from the reassigned condition. Each trial was withdrawn. Neither of the two retentions gained. All these comparisons reuse papers, writers and histories.

In a further diagnostic, one control program that always retained the underlying forecast changes matched the perfect-information **bound on replacement value** at all 24 points. Offering that program to the factual incumbents for a single decision gave a mean realized gain of 0.344 points, with 13 positive and no negative payoffs. This is a retrospective finding about the lower-level alternatives. It provides no general case for retaining every proposed program. The scarcity of alternatives that could beat even this control limits what the experiment can establish about better judgment.

## Reproduction

From this directory run `python -B -S verify.py` with Python 3.12 or 3.14. It checks the sample accounting, recomputes the decisions, attainable bounds and calendar scores, reconstructs the writer inputs, and runs the study and application tests. See [execution notes](TEST_LOG.md). The public inputs allow numerical replay. Checking article identity, raw service responses and private exclusions additionally requires the local source archives.

The [application module](../../../src/agent/scientist/evidence_lab/offline_replay.py) is an opt-in offline interface. Its [independent replay](native.json) agreed on 45 replacement decisions, 1,800 historical forecast decisions and 800 calendar decisions. These counts describe software comparisons. No default policy was changed.

Local Codex requested gpt-6.3-astra with ultra reasoning. Each slot had a 720 second limit and an 8,000 character response limit. All 39 calls delivered valid programs. The logs include 156 reconnect warnings and HTTPS fallback for every call. Reported usage was 593,864 input and 82,090 output tokens, or 675,954 total. Cached input (78,336) and reasoning output (73,637) are subsets. The three common calls used 51,393 tokens in total. Subsequent calls used 208,855 for linked, 207,253 for masked and 208,453 for reassigned writing. Request counts and limits were matched. Realized token costs varied. The receipts did not identify the served model or price.

A test of improved capacity to learn would need to give successive generators the same fresh starting point, judge their proposals with a common decision rule, and compare the evolving decision rules on the same proposals. That requires enough beneficial and harmful opportunities after each change, independent writing sequences and new evaluation data.
