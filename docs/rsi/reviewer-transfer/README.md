# Transfer of learned decisions on protein literature indexing

Across two publication periods the reviewers trained with matched
feedback lost ground after G2. Their G4 rules performed worse than
the original audit winner even when every rule had to make the
same number of changes. Neither period passed the prespecified test.
These data give no support for sustained improvement of the reviewers
on this task.

## Samples and estimand

We used two retrospective frames of Europe PMC MED records matching
protein or proteins in title or abstract with English excluded. The
outcomes were two indexing flags, hasLabsLinks and hasDbCrossReferences.
These measure database annotations at retrieval. Publication years
do not specify when the annotations became available.

| Sample | 1980-1997 | 2011-2017 |
|---|---:|---:|
| Retrieved | 30,647 | 21,592 |
| Incomplete or invalid | 250 | 61 |
| Historical matches | 60 | 29 |
| Additional repeated keys | 92 | 74 |
| Retained | 30,245 | 21,428 |
| Journals with at least 20 records | 309 | 165 |
| Title training articles / journals | 3,089 / 597 | 870 / 178 |
| Test journals / articles | 114 / 2,280 | 83 / 1,660 |
| Test journals without a previous alias match | 47 | 3 |
| Test journals with strict dates at all four boundaries | 29 | 11 |
| Journals reserved for a separate experiment | 112 | 82 |

The [inventory](inventory.md) brackets the [previous sample](../program-review/README.md)
from 1998 to 2009. The [overlap check](overlap.json) excludes matches
against all 36,109 previous records. Normalized titles accounted for
88 matches and a DOI for one. All 83 journals qualifying twice entered
the later period alone. Each canonical journal received one
[role](assignment.md). Other articles from test journals were unused.
Most later journals have aliases in the earlier study. Transport to new
articles has much stronger support here than transfer to new journals.
Tied publication dates are ordered deterministically. The rules
were written after the articles in both frames were published.

Each journal supplied 12 context papers, four audit papers and four
test papers. Each of nine decisions chose among the incumbent program,
an offered revision and the incumbent's predecessor for 48 predictions on the test
papers. Selection used audit gains and changes in forecasts. The
[analysis plan](design.md) fixes the archived programs, support data,
development ridge model and three lines per arm. The matched authors
saw their own error reports. Reassigned reports used labels rotated
among journals, and absent reports withheld outcomes. Only the two
title estimators were fitted anew per period, using other journals.

## Equal action counts

Each journal required seven keeps, one installation and one restoration.
A dynamic program maximized total review score under these counts.
An independent cycle check verified optimality. The absolute number
of switches was thus fixed even when a reviewer preferred to abstain.
A gain is the decrease in mean Brier loss multiplied by 10,000.
Positive values favor the newer or matched rule. Losses were averaged
within journal before resampling whole journals. The figures below
give the estimate and one-sided lower limit from 20,000 paired
bootstrap draws with Bonferroni correction for 20 contrasts.

| Contrast | 1980-1997 | 2011-2017 |
|---|---:|---:|
| G0 to G1 | -0.0330 (-0.2341) | -0.0809 (-2.6938) |
| G1 to G2 | 0.0399 (-0.0313) | 0.4008 (-0.4081) |
| G2 to G3 | -0.2805 (-0.5016) | -1.2621 (-4.0780) |
| G3 to G4 | -0.4585 (-0.9682) | -2.1682 (-6.7591) |
| G0 to G4 | -0.7321 (-1.5167) | -3.1104 (-10.1437) |
| G1 to G4 gain over reassigned | -0.9141 (-1.6982) | -3.2703 (-8.2006) |
| G1 to G4 gain over absent | -0.7016 (-1.4239) | -1.7051 (-8.8761) |
| G4 over random allocation | -0.0790 (-0.1882) | 0.8564 (-0.6433) |
| G4 over ridge | -0.0013 (-0.1222) | 0.7694 (-0.4882) |
| G4 over conservative audit | -0.7219 (-1.4094) | -2.8497 (-8.7065) |

In 99 and 66 journals the feasible loss range reached one unit.
All three choices had identical losses on 461 of 1,026 early menus
and 273 of 747 later menus. From G0 to G4, 17 early journals improved,
88 worsened and 9 tied. The later counts were 24, 58 and 1. Excluding
one journal at a time gave gains from -0.8386 to -0.5934 and from
-4.0995 to -2.2371. Among journals with strict dates the gains were
-0.0053 and -6.1386. Only three later journals lacked a previous
alias match, so their outcomes give little information on transfer
to unseen journals.

The [pilot](pilot.json) implies minimum detectable G0 to G4 gains of
2.166 and 2.538 at 80 percent marginal power under the stated normal
approximation. For the incremental comparison with reassigned feedback,
these figures were 2.900 and 3.399. Estimates for each contrast are in
[assignment.json](assignment.json). All lower limits fell below zero.
These one-sided tests for improvement establish neither equivalence
nor a statistically confirmed loss.

## Choices with variable counts

When every reviewer inherited the original audit winner's counts
within each journal, the matched G0 to G4 gains were -0.9723 and
-3.8300. Under unrestricted choice they were -1.0378 and -5.2420.
The following gains compare each unrestricted matched reviewer with
always keeping. Switches sum over the three lines on the same journals.

| Period | Measure | G0 | G1 | G2 | G3 | G4 |
|---|---|---:|---:|---:|---:|---:|
| Earlier | Gain | 1.0248 | 0.9464 | 1.0372 | 0.6641 | -0.0130 |
| Earlier | Switches | 1,014 | 978 | 930 | 688 | 59 |
| Later | Gain | 5.4118 | 5.2607 | 5.7249 | 3.7556 | 0.1698 |
| Later | Switches | 753 | 675 | 651 | 498 | 66 |

## Exploratory analysis of the decline

All three matched lines reached the same G2 rule. They compared
the two mean audit gains only if at least one exceeded its standard
error, using features rounded to millionths. At G3 the second line
assigned installation a score of zero and allowed positive
restoration scores only when neither gain
exceeded its standard error. The other two lines allowed restoration
on the raw audit gain. At G4 the first and third lines penalized
uncertainty and squared forecast shifts.

For unrestricted decisions none of the three G4 rules could turn a
G3 keep into a switch. In the first line both scores could only fall.
The second line narrowed its eligibility for restoration. In the third
line the new scores were nonpositive whenever the G2 condition failed,
and could only fall when it held. As expected, neither period had a
keep-to-switch transition at G4. This restriction does not apply to
the forced allocations.

We [replaced one revision at a time](diagnostics/transitions.py)
by its preceding choices, leaving the other lines unchanged. Keeping
the second line at G2 reduced the observed G3 decline at fixed counts
to 0.0321 and 0.1073. With free decisions this substitution gave
G2 to G3 gains of -0.0107 and 0.0587. At G4 most of the loss came
from the first and third lines. When an unrestricted installation or
restoration became a keep, the net contribution to G3 gain was
-0.3457 and -1.9083. At G4 it was -0.6177 and -3.4572.
The [transition counts](diagnostics/transitions.json) include changes
with equal loss.

These are post hoc substitutions on fixed decisions. They cannot
identify what a different feedback history would have generated.
The fixed counts also depend on score comparability across menus.
The [version history](../../../src/agent/scientist/evidence_lab/reviewer_history.py)
supports an incumbent judging its own successor in offline tests.
No such gate selected these archived reviewer revisions. This
experiment evaluates program review on retrospective index data.
It does not establish autonomous self-approval or improvement of
scientific discovery.

## Reproduction and scope

The [sampling protocol](sampling.md), [analysis plan](design.md)
and [precision analysis](precision.md) predate scoring. We retained
[all requests](ranges.jsonl), including three HTTP 503 responses and
one HTTP 500 response before successful retries. The two [counts](inventory.jsonl)
agreed with the totals across 106 terminal ranges. The ledger records
112 successful range requests, including six oversized parents.
The [role and panel digests](assignment.json) were committed in
`3cd7911`, [choices](choices.json) in `9881aa2` and [outcomes](evaluation.json)
and [scores](results.json) in `d246c5e`. The sealing process reads full
panels for integrity checks. Only the first 16 labels per flag from
each test journal enter the decisions. Inverting all 1,576 terminal
labels left feature digests and decisions unchanged. An initial
comparison of tuples to JSON lists failed before canonical
serialization. Both checks used the original data and decisions.

We replayed the 36 [earlier submissions](../program-review/requests.jsonl)
without further model requests. Local Codex requested gpt-6.3-astra
with ultra effort and a 720-second limit for each of 12 opportunities
per arm. The service did not confirm model or effort. The earlier
144 reconnections and 640,893 tokens (537,752 input and 103,141 output)
belong to that earlier run alone. The three writing lines are repeated
rules on common journals and provide limited variation across authors.

With LF files from [the bundle](bundle.txt), run these commands from
this directory with standard Python 3.12. The viewer creates a new
standalone HTML file. The second command independently reconstructs
losses, decisions, intervals and pass criteria using the archived
programs. The public replay starts from anonymous panels and published
receipts. It cannot repeat title fitting or article matching without
the private projections.

```sh
python -B -E -S -W error replay.py
python -B -E -S -W error diagnostics/crosscheck.py .
python -B -E -S -W error diagnostics/mask_check.py
python -B -E -S -W error diagnostics/transitions.py --check
python -B -E -S -W error diagnostics/view.py . review.html
```
