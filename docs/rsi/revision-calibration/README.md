# When a better local decision rule loses screening yield

After one revision, an agent selected 0.8761 eligible articles per two
reads, up from 0.8239. Its next three revisions reduced that mean to
0.8673. The agent improved on its starting rule in each of three lines.
It did not outperform a single character-based ranker chosen on development
journals (0.8765). Correctly matching evidence to returns produced no
clear advantage over reassigning those returns. The [decision
criteria](results.json) for an independent experiment were not met.
The reserved evaluation judgments remain unused.

## Did the ability to improve increase?

We evaluated all versions on the same 534 episodes from 61 calibration
journal groups. Within each procedure, we averaged hits first within a
journal, then over journals and over three separately requested program
lines. A journal with 232 episodes has the same weight as each of the
30 journals with one episode. The repeated lines share the same articles.

| Revision procedure | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| Matched history | 0.8239 | 0.8761 | 0.8749 | 0.8716 | 0.8673 |
| Reassigned history | 0.8239 | 0.8765 | 0.8690 | 0.8589 | 0.8621 |
| No numerical history | 0.8239 | 0.8651 | 0.8535 | 0.8537 | 0.8578 |
| Supervised rule selection | | 0.7865 | 0.8664 | 0.8664 | 0.8664 |

Supervised selection chose among 48 rules using all completed development
waves. It had no selected rule before G1. Other fixed references were
word pairs (0.7865), words (0.7987), logistic regression (0.8558) and
the equally weighted combination (0.8708). Keeping the common current
ranker after the initial switch gave 0.8078. The character ranker was
selected using the development judgments alone.

| Planned comparison | Mean difference | 98.75% interval | Positive / tied / negative journals |
|---|---:|---:|---:|
| Matched minus reassigned at G4 | +0.00518 | -0.00820 to +0.02516 | 5 / 48 / 8 |
| Matched minus uninformed at G4 | +0.00950 | -0.02265 to +0.04182 | 9 / 45 / 7 |
| Matched minus supervised at G4 | +0.00088 | -0.09894 to +0.10479 | 9 / 41 / 11 |
| Later minus earlier gain per revision | -0.02923 | -0.06583 to -0.00181 | 3 / 47 / 11 |

The last row compares (G4 - G2)/2 with (G2 - G0)/2 for matched
history. The difference was negative in every line. It reflects a large
first gain followed by small losses. The [paired intervals](contrast.py)
use 20,000 resamples of journals and the same draws for all comparisons.
They describe variation among these journal groups conditional on the
fitted rankers and generated programs. They do not capture variation
from repeating program generation. The small numbers of journals with
nonzero differences limit precision. None of the three comparisons
against other procedures establishes that feedback pairing improved
terminal yield.

## Why did G3 lose ground?

Every installed program in the matched arm used the same candidate
formula throughout. Each ranker's weight was one plus its first-pool
hit count. One proposal changed the formula, but the author declined it.
[Crossing the mixture and decision rules](transitions.json) attributed
the observed changes entirely to decisions about a fixed set of options.
This experiment provides evidence on switching behavior and little
information about learning to generate better candidates.

The G1 rules admitted more proposals. Relative to G0 the average cost
of foregoing a better switch fell from 0.08393 to 0.00445 hits, while
the cost of harmful adoptions rose from 0.01737 to 0.04469. The net
effect was favorable. The first loss occurred at G2, before the third
revision.

| Matched arm | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| Harmful adoptions | 9 | 79 | 87 | 56 | 84 |
| Retentions forgoing a better switch | 156 | 18 | 15 | 49 | 23 |
| Harmful returns to the earlier ranker | 0 | 0 | 0 | 0 | 1 |
| Mean shortfall from the best available option | 0.10130 | 0.04913 | 0.05039 | 0.05359 | 0.05792 |

Counts pool the three lines and therefore describe 1,602 decisions per
column on the same 534 episodes. G0 repeats one common program. Costs
and means use equal journal weights. A harmful switch loses hits
relative to retaining the active ranker. A retention error occurs if
either switch would have done better. Regret counts the gap to the
best available action once, including any forgone benefit of a different
switch. The [decision traces](decisions.json) retain the actions,
weights, possible returns and selected pairs.

At G3 all three authors targeted lower costs from harmful adoptions.
In two lines the gate gave eight times the change in agreement with
other rankers plus the difference in check-pool hits. One of these
also required the pair to change. Among 188 changed pairs across all
lines, 35 improved, 38 deteriorated and 115 yielded the same number of
hits. In 169 cases the agent switched from adopting to retaining. This
transition contributed -0.00547 hits to the equal-journal mean. Switching
from retaining to adopting contributed -0.00047 and transitions involving
ranker rollback contributed +0.00273. The net change was -0.00321.

An additional sensitivity check found seven journal groups improving,
seven declining and 47 tying at G3. Leaving out one journal with a
single episode changed the mean difference to +0.00785. The full
leave-one-journal range was -0.00696 to +0.00785. The selection tradeoff
is visible, but the sign of the third step is sensitive to this sample.
Across G1 to G4, two groups improved, five declined and 54 tied.
These comparisons do not establish an intrinsic third-generation failure.

## Did the author reverse poor upgrades?

At the whole-program level, the matched authors installed 11 revisions,
declined one distinct proposal and never restored an earlier program.
Seven installations lowered yield relative to their parent, including
all three final installations. Restoration was available for nine
decisions. In five it would have beaten the chosen program. In four it
would have beaten both the parent and the proposal. This is a retrospective
comparison of feasible alternatives. The authors could not see these
future judgments.

The declared local objective improved for 11 of the 12 proposals.
Those 11 targeted one error cost at a time. Six of the improvements
occurred in installations that reduced yield. The only proposal explicitly
predicting higher yield fell short. This pattern suggests that optimizing
one error type can conceal losses on another. It does not establish that
a particular prompt caused the tradeoff.

The [next-wave comparison](credit.json) gives a more direct check
of whether mistakes were observable. Among the first nine matched
program choices, three installations lost to keeping the parent in the
next development wave. All three also lost in calibration. One refusal
missed a beneficial restoration in the next wave but was the best
choice on calibration journals. All four adverse signals were followed
by an installation, three of which reduced calibration yield. The nine
early choices are correlated and do not measure the causal effect of
an error signal. The two program restorations in the reassigned arm
gave one gain and one loss. No uninformed author restored a program.

At the episode level, only 53 of 534 episodes offered the earlier
ranker. In five episodes across three groups it beat the active ranker.
No matched line encountered a harmful ranker rollback during development.
At G4 the lines together made five ranker rollbacks, with one gain, three
ties and one loss. These observations cannot establish reliable learning
from rollback errors. The [diagnostics](diagnostics.py) report option
availability separately from action counts. Estimates of within-journal
correlation for the G4 change from holding were -0.023, -0.014 and
-0.014. These untruncated moment estimates are descriptive, especially
given the unequal group sizes.

## How informative was the feedback control?

Across 1,128 reassigned development decisions, the shift crossed journal
boundaries 859 times. Although 975 return vectors changed, only 260
changes altered an option's gain relative to the active ranker. The
shift changed 109 of 330 summary bins. Both informed arms also saw
unaltered feedback on their preceding program choices. The comparison
therefore tests a particular association between decision features and
returns. It cannot isolate the value of whole-program feedback.
See the [wave summaries](feedback.jsonl) for the exact counts.

All 36 requested slots returned valid programs. Local Codex requested
`gpt-6.3-astra` with `ultra` reasoning and a 720-second limit per slot.
The event stream did not confirm the model or reasoning setting. It
reported 549,501 input and 52,481 output tokens, totaling 601,982.
The 13,056 cached input and 49,934 reasoning output tokens are subsets.
There were 144 reconnections and no replacement calls. Realized totals
were 205,775, 201,604 and 194,603 in the matched, reassigned and
uninformed arms. The [accounting](costs.json) documents equal slot and
reading budgets, unequal token use, and unavailable prices.

## What changed across generations?

At the start of each episode the word ranker is active. A character
ranker displaces it only by selecting more eligible papers in the first
eight. That decision is fixed across procedures. A program forms a new
weighted combination of four rankings and scores its possible adoption
and the restoration of the displaced ranker. Each score can depend on
the first two pools and on the ranks of eight new articles. The program
commits to two articles before the audit reads the final judgments.
An accepted proposal can select exactly the same articles as the
active ranker. We count changes to the pair separately.

An author also makes a distinct decision about its decision program. At
each generation it proposes new expressions for rank combination and
switching. It can install them, keep the existing program or restore its
last displaced program. Installation changes the rules used for all
subsequent episodes. It does not fit new model weights to the articles.
The [bounded interpreter](../../../src/agent/scientist/evidence_lab/revision_calibration.py)
supports conditional arithmetic and does not execute model-written code.
An [independent implementation](oracle.py) checks the choices.

The [protocol](PROTOCOL.md) preceded development outcomes. During review
we identified two problems in the first version and [amended it](AMENDMENT.md)
before generating development panels. A declined program now receives
a counterfactual audit on the next wave. A control that breaks the
association between evidence and later outcomes now requires identical
overlap patterns among the options. Thus it cannot attribute unequal
numbers of hits to two identical lists. We specified [additional
descriptions of the changes](TRANSITIONS.md) during development before
examining programs or opening calibration outcomes.

### What could the author learn?

Each of four successive waves contained 94 episodes from 13, 14, 17
and 19 development journals, respectively. All arms began with the same
rule. The linked arm received bins connecting numerical conditions to
subsequent gains and losses. The reassigned arm received the same kind
of summary after a cyclic shift of the return vectors within its own
action and overlap groups. Both received a comparison of their previous
whole-program choices on the next wave. The uninformed arm saw its
stack without the numerical summaries. The authors saw neither paper
identifiers nor text. An aggregate containing an error does not show
that the author noticed it or responded to it.

Per episode, sixteen support judgments inform the decision. Scoring
the two selected papers and auditing the six others brings the cost to
24 judgments. The 376 development and 534 calibration episodes used
9,024 and 12,816 distinct articles respectively. Every line reused these
same panels. Scoring several actions on one audited panel does not
multiply the number of observations. Feedback here requires audited
alternatives that would be unavailable from the two selected papers
alone.

### Data and document rankings

A human curator's article eligibility judgment from the fourth
supplement of [Seymour et al.](https://doi.org/10.1186/1471-2105-12-482)
is the binary outcome. The original publication describes 89,884 papers
in its cross-validation data. The [archived supplement](https://pmc-oa-opendata.s3.amazonaws.com/PMC3314711.1/1471-2105-12-482-S4.XLS)
has 65,535 distinct article numbers. The cause of the discrepancy and
its influence on eligibility are unknown. The derived anonymous panels
adapt the [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) data
by retaining decisions in local slot order and adding rank permutations.
These transformations are documented in the [sampling rules](SAMPLING.md).
They omit article identities and dates. They do not guarantee
unlinkability to public records.

The [eligibility frame](../screening-frame/README.md) accounts for
historical overlaps with four document releases. Other exposure, including
possible pretraining exposure, is unknown. We verified 218 batches of
prior bibliographic projections against stored digests. The [workbook
reader](cells.py) processes the full public container, identifies rows
from the number column and decodes judgment references only for the
requested rows. The [assignment checks](assign.py) compare all four role
digests and keep the evaluation role out of the new title requests and
outcome projections.

Using [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/)
we verified 30,510 normalized titles. The fit role included 2,125
eligible and 6,545 ineligible articles. Three [title models](title_models.py)
sum smoothed differences in log odds for words, word pairs and character
trigrams. A fourth fits a regularized logistic model on normalized word
features. No document ranker was refit during policy revision. Different
journal names define separate groups, which may still be dependent.
The within-journal order follows publication years. The study does not
represent prospective curation or a prediction of biological activity.

### Reproduction

The [acquisition log](acquisition.jsonl) includes an early interruption
when a historical source record lacked the batch-specific stage field.
The corrected reader distinguished source receipts from metadata batches.
One title request returned HTTP 503 and succeeded on retry. All 102 title
batches were verified. The first structural probe assumed two fields per
workbook record, but the parser yielded three. The [probe log](types.jsonl)
retains the failed attempt. A concurrent revision of the reader's
synthetic fixtures also stopped an initial clean-tree check before
acquisition. Neither failure changed eligibility.

The [development panel](development.json) and [calibration panel](calibration.json)
contain lists of journals. Each journal contains episodes of three
successive pools. A pool is an array of four rank permutations followed
by eight binary judgments. Each permutation lists slots from best to
worst. The [frozen programs](programs.json), [request summaries](requests.jsonl),
[slot log](attempts.jsonl) and [feedback digests](feedback.jsonl) are
checked against the [development lock](frozen.lock). Replay reconstructs
the input to each request. Provider responses cannot be regenerated by
replaying the code. The audit verifies recorded outputs and budget
accounting, not provider identity or an independent external timestamp.

Preserve the paths listed in [bundle.txt](bundle.txt). In the portable
package, from this directory run with Python 3.12 or later.

```text
python -B -E -S -W error reproduce.py ../../../dependencies/xlrd-2.0.2-py2.py3-none-any.whl
```

A source checkout requires the same
[xlrd wheel](https://pypi.org/project/xlrd/2.0.2/#files) supplied as
the argument. The [offline verifier](reproduce.py) runs the tests,
verifies the frozen policies and recalculates decisions and summaries.
It issues no model or literature requests. It starts from the released
rankings. Fresh acquisition from public records needs independent
reconstruction of the [blinded projections](../screening-frame/FRAME.md).
The temporary feature indices and membership maps are excluded from
the release. A changing index or a different edition of the workbook
may prevent a byte-identical reconstruction.

The first verification detected reversed attempt and feedback file
assignments in the reader. The [verification record](VERIFICATION.md)
documents the original lock, the one-line fix, and separate verification
of the original and revised method fingerprints. A later [calibration
intake](calibration.jsonl) timed out during a historical source download.
The identical pinned file was recovered before the first calibration
judgment was decoded. The complete offline check ends with
`f1a308a173fbfc9796c319bca1fb21695c782eddaf405207d6e40c1be2999837`.

### Reproduce the additional journal sensitivity check

After observing the trajectory, we calculated the effect of removing
each journal in turn. This diagnostic did not alter the protocol or
the reported full-sample comparisons.

```python
from fractions import Fraction
import json
from pathlib import Path

data = json.loads(Path("transitions.json").read_bytes())
paths = [row["steps"] for row in data["paths"] if row["arm"] == "linked"]
for steps in ([2], [1, 2, 3]):
    # Column 4 is the signed change. Index 2 is the G2 to G3 transition.
    changes = [sum(Fraction(path[k]["per_journal"][j][4])
                   for k in steps for path in paths) / len(paths)
               for j in range(61)]
    loo = [(sum(changes) - d) / (len(changes) - 1) for d in changes]
    print(sum(d > 0 for d in changes), sum(d < 0 for d in changes),
          changes.count(0), float(min(loo)), float(max(loo)))
```
