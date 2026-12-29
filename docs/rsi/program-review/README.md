# Learning to review revisions of a program

A review rule revised with correctly linked feedback switched programs
less often by the fourth revision. Its mean loss was slightly higher
than that of always retaining the incumbent. The experiment did not
establish sustained improvement or an advantage of correctly linked
feedback. No change to the deployed decision policy follows.

## What the reviewer could learn

The [preceding experiment](../decision-updaters/README.md) recorded
27 adoptions in 27 assessable decisions about newly written programs.
Here separate authors wrote rules to review programs. The rules
saw the evidence for each offer at decision time. Authors had no
access to held cases.
The three actions were to keep the incumbent, adopt the submitted
program or restore its most recently displaced predecessor. These were
real [earlier submissions](../decision-updaters/programs.json). We
included the previously declined final offer. We held generation of those
offers fixed. All valid revisions of the *reviewer* took effect
automatically. The experiment therefore tests a decision about program
versions. It leaves open how a reviewer should approve changes to
itself or generate better proposals.

The [sample](sampling.md) contained 36,109 Europe PMC MED records
from 1998 to 2009 referring to protein or proteins, excluding records
indexed with English as the language. The two prediction targets were
the index flags hasLabsLinks and hasDbCrossReferences at collection.
This is a retrospective test of decisions about literature metadata.
It provides no estimate of protein properties or experimental success.
The [range log](ranges.jsonl) contains 62 successful request records,
including parent windows. The [interruption record](resume.md)
describes the break after 49 requests and verification on resumption.

Two title models used 5,273 training papers. Of 591 other journal
groups, 268 had at least 20 eligible papers. We used the first
20 in each, resolving dates tied within journals by digest. Only
53 journals had strict dates at all four boundaries. The order
does not establish prospective availability. The [split](flow.json)
assigned 53 journals to shared program fitting, four waves of 27 to
reviewer development and 107 to evaluation in groups of 27, 27, 27
and 26. Journals and earlier submission lines were separated within
this study. Authors shared the fitted predictors and program ancestry.
A split within this collection cannot establish independent replication
or exclude prior exposure to articles.

Each offer comprised three complete programs evaluated with the same
12 earlier articles. The reviewer saw aggregate performance on the
next four and forecast shifts on the last four. One choice determined
48 predictions on those last four, spanning two flags, two starting
methods and three parent rules. The [reviewer](../../../src/agent/scientist/evidence_lab/program_judge.py)
uses two bounded expressions. Keeping scores zero. Candidate features
include the mean, standard error and win frequency of audit gains,
plus the RMS and signed shifts in forecasts. [The design](design.md)
and [analysis conventions](conventions.md) define tie handling,
fixed controls, inference and thresholds.

All 15 [development checks](qualification.json) passed on 108 journals
with 18 menus per journal. This allowed the study to proceed. Each
of three lines per arm then had four opportunities to revise its
rule, starting from the same audit winner at G0. The matched arm saw
errors and alternative costs on a new wave under its current rule.
The reassigned arm received reports with outcome vectors rotated
between journals in that wave. The absent arm saw no outcome reports.
All authors received the current rule and specification.

## Held comparisons

We locked all 36 submissions at commit `07622f3` before scoring.
The [evaluation](evaluation.py) checks the lock, masks the last
four labels and saves the [choices](decisions.json) before calculating
losses. All generations faced the same nine menus per new journal.
Of 963 journal and menu pairs, 538 had three equal losses, 326 had
two distinct losses and 99 had three. Some action could change loss
in 95 of 107 journals. We kept all ties. Each arm and generation
accounts for 2,889 choices across three lines. The sampling unit is
the journal.

Values below use Brier loss multiplied by 10,000. Lower loss is
better. Gains are reductions in loss. The [full results](result.json)
contain scores for every journal, line, generation and arm.

| Feedback | G0 | G1 | G2 | G3 | G4 | Gain G1 to G4 |
|---|---:|---:|---:|---:|---:|---:|
| Matched | 409.5193 | 409.5389 | 409.4393 | 409.1761 | 408.5449 | 0.9940 |
| Reassigned | 409.5193 | 409.2499 | 408.5808 | 409.3286 | 408.5371 | 0.7128 |
| Absent | 409.5193 | 409.4123 | 409.4959 | 409.4972 | 409.4963 | -0.0840 |

| Fixed reviewer | Loss | Matched G4 gain |
|---|---:|---:|
| Always keep | 408.5113 | -0.0336 |
| Always install | 408.7897 | 0.2448 |
| Always restore | 411.9990 | 3.4541 |
| Audit winner | 409.5193 | 0.9744 |
| Audit gain less one standard error | 409.4292 | 0.8842 |
| Ridge | 408.5113 | -0.0336 |
| Best constant on development | 408.5113 | -0.0336 |

The ridge and development-selected constant rules both kept the
incumbent on every menu. A fixed equal mixture outside the menu
had loss 418.6457. The required gain of 1.0 over both keep and audit
was missed in each case. Matched G4 also trailed reassigned G4 by
0.0079. Their difference in change depends on the worse matched
starting value at G1.

| Contrast | Mean gain | Simultaneous lower limit |
|---|---:|---:|
| Matched G0 to G1 | -0.0196 | -0.1252 |
| Matched G1 to G2 | 0.0996 | -0.7299 |
| Matched G2 to G3 | 0.2632 | -0.9599 |
| Matched G3 to G4 | 0.6312 | -0.5577 |
| G1 to G4 gain over reassigned | 0.2812 | -2.1415 |
| G1 to G4 gain over absent | 1.0780 | -0.7151 |

The one-sided limits use 20,000 paired journal resamples within
groups, with Bonferroni adjustment across six contrasts at family
level 0.05. They condition on the programs and written rules.
Omitting each line in turn gave gains over reassigned feedback
of 1.0499, -0.1026 and -0.1038. Only five of eleven decision
criteria passed. Neither the sustained gain nor the line stability
criterion passed. The matched lines made identical choices through
G2. Three calls per round offer limited evidence about author variability.

## Which decisions changed?

The [action analysis](diagnostics/scope.md) was specified after
development screening and before held scoring. Counts below pool
the three matched writing lines. A missed gain is a decision to keep
when a switch would have improved loss. Harmful switches increased
loss relative to keeping. These definitions retain the magnitude of
errors separately in [the action results](diagnostics/actions.json).

| Rule | Keep | Install | Restore | Missed gains | Harmful installs | Harmful restores |
|---|---:|---:|---:|---:|---:|---:|
| G0 | 2247 | 267 | 375 | 342 | 84 | 144 |
| G1 | 2352 | 162 | 375 | 390 | 48 | 144 |
| G2 | 2466 | 162 | 261 | 438 | 48 | 78 |
| G3 | 2426 | 79 | 384 | 449 | 24 | 154 |
| G4 | 2814 | 21 | 54 | 673 | 3 | 23 |

From G2 to G3 the three lines gained -0.0816, 0.9627 and -0.0916.
Mean loss fell in 25 journals, rose in 52 and was unchanged in 30.
The second line disabled installation and allowed restoration only
when neither audit gain exceeded its standard error and some gain
was positive. The other two lines retained the raw restoration score.
Their disagreement is visible in [the submitted rules](judges.json).

From G3 to G4, 326 decisions changed from restore to keep. This
transition contributed 0.6324 of the total gain of 0.6312, with
128 improvements, 176 deteriorations and 22 ties. Fewer harmful
restorations reduced average cost by 1.6795 while missed gains from
keeping added 1.2754. The 54 remaining restorations beat keeping
18 times, lost 23 times and tied 13 times. Permitting restoration
at G4 gave -0.0356 relative to disabling it and choosing the best
remaining score. Omitting one journal at a time gave a range from
-0.0895 to 0.0768. Permitting installation gave 0.0022. This
comparison can have a different alternative from always keeping.

Authors predicted the direction of one component or overall loss
for each revision. Ten of twelve matched revisions achieved the
predicted decrease, but only six improved total loss. Four achieved
their named objective while increasing total loss.

### Exploratory comparison after scoring

In a [post hoc decomposition](diagnostics/targeting.md), we
calculated expected loss if the same action counts were randomly
allocated across journals within each group, menu and author line.
Of the G1 to G4 matched gain of 0.9940, changes in action frequencies
contributed 1.2119 and changes in allocation within cells contributed
-0.2180. Stratifying further by whether each alternative changed
forecasts gave 1.9525 and -0.9585. At G4 the allocation term alone
changed sign across definitions (-0.0009 and 0.0194). These
[calculations](diagnostics/targeting.json) are consistent with
improvement through restraint. They give little evidence that the
rule learned to assign the remaining switches more effectively. A
new experiment would need to separate action frequency and placement
in advance, on fresh decisions with enough distinct alternatives.
When switching is rare, fewer assignments can alter the loss.
The change in this term alone cannot show deterioration in skill.

## Requests and reproduction

Local Codex CLI 0.180.0-alpha.5.1 requested gpt-6.3-astra with
ultra effort and a 720-second ceiling per opportunity. Each arm
used 12 slots. All 36 requests returned valid rules. The log retains
144 reconnect events in aggregate across individual receipts.
No replacement call was made. The service did not echo the model
or effort, or provide pricing. Token totals were reconstructed as
537,752 input plus 103,141 output, giving 640,893. The reported
13,184 cached input and 98,165 reasoning output are subsets.
Matched, reassigned and absent totals were 206,184, 228,621 and
206,088 respectively. Equal opportunities did not equalize tokens.

The [reservation log](attempts.jsonl), [receipts](requests.jsonl),
[feedback](feedback.jsonl) and [lock](judges.lock) preserve the
authorship history. The portable replay starts with anonymous
probabilities and binary labels in [development](development.json)
and [evaluation](evaluation.json). It rebuilds the menu forecasts,
review decisions and scores. Article identities, text features,
private intake data and raw service responses are excluded. The
public replay cannot repeat the original download, fit title models
from raw text or reissue the model calls.

With the [listed paths](bundle.txt) present and original LF bytes,
run from this directory in Python 3.12. The last command writes a
new standalone Chinese viewer to an unused path.

```sh
python -B -E -S -W error reproduce.py
python -B -E -S -W error diagnostics/actions.py --check
python -B -E -S -W error diagnostics/targeting.py --check
python -B -E -S -W error diagnostics/view.py . report.html
```
