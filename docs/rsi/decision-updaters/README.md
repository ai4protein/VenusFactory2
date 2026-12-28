# Learning from errors in article indexing decisions

**The third revision lost ground. We did not open the later transfer
sample.** The development screen passed 8 of 12 criteria. In the
matched arm, three new programs all reduced the cost they targeted,
but two increased total loss. The authors installed all 27 proposals
that could be evaluated prospectively. None restored a previous program.

The task concerns database links on records retrieved by a protein
literature search. It does not measure molecular properties, clinical
outcomes or experimental discovery. No change to the running Scientist
policy follows from this study.

## What changed

An author can write a new pair of bounded expressions for [the
updater](../../../src/agent/scientist/evidence_lab/decision_updater.py).
One expression assigns credit using the feedback from a completed
audit. A regularized fit maps current evidence to expected credit.
The second expression uses the fit and other evidence to score
possible changes. Two decisions must be distinguished.

* An author decides whether to install this entire procedure, keep the
  incumbent or bring back an older procedure.
* After fitting on fresh evidence, the procedure chooses whether to
  keep a forecast, install a correction or restore the previous
  forecast. Frequent reversals at this level do not imply that the
  author can reverse a harmful revision.

The [sampling rules](sampling.md), [study design](design.md),
[authorship protocol](authorship.md), [clarifications](clarifications.md),
[fixed controls](history-size.md) and [paired comparisons](changes.md)
precede author requests. Git commit `c01e83f3` fixed the anonymous
panel and the support checks. These records document the sequence of
work in this repository, not an external preregistration.

## Development comparison

Of 54,935 records, 5,782 contributed to fitting the title models.
421 development journal groups each provided 16 articles. The four
waves contained 106, 105, 105 and 105 groups, for 209 support and 212
scored groups. Only 134 journals had strictly increasing dates across
all three article boundaries. Dates define an ordering rather than a
claim of availability in real time. The identifiers designate groups,
not necessarily distinct editorial organizations. Earlier exposure
outside this frame cannot be excluded.

All 33 [information checks](support.json) passed. The two flags were
hasLabsLinks and hasDbCrossReferences. Under each starting condition
we used four articles for local calibration, four for the first
comparison, four for an additional audit and four for final scoring.
All arms share the same candidate forecasts. The primary comparison
uses the fourth wave, with 52 support and 53 target journals. G1 and
G3 have never received feedback from that wave at the time of writing.
G4 has. G4 lacks a subsequent development wave for evaluation.

All losses and gain differences below use Brier loss times 10,000.
Lower loss is better. A is the reduction relative to leaving the
parent unchanged. F is the loss after rotating fresh support labels
minus that with correctly linked support. C compares empty with linked
support. Target labels never move. A is also the reduction in regret
against an unchanged choice set.

| Author feedback | G1 loss | G2 loss | G3 loss | Change in A, G3 minus G1 | Change in F | Change in C |
|---|---:|---:|---:|---:|---:|---:|
| Linked | 1604.464 | 1600.096 | 1603.919 | +0.545 | +37.086 | +19.459 |
| Reassigned | 1635.675 | 1626.190 | 1627.655 | +8.020 | -17.306 | +6.967 |
| Absent | 1605.845 | 1598.847 | 1601.103 | +4.742 | +2.645 | +15.391 |

The linked G3 beat direct ridge (1617.323), but lost to the
unmodified parent (1581.825), starting updater (1585.440) and static
forecast choice from waves one to three (1598.029, the equal mixture
on both flags). Its A was negative (-22.094). Its change in A was
smaller than in either control. Those three comparisons involving A
and the static comparator account for all four failed criteria in
[the assessment](assessment.json).

On these same 53 journals the G3 versus G1 linked gain changed sign
by flag (-5.231 and +6.321). After averaging within journals, 13
improved, 23 deteriorated and 17 tied. Omitting one journal at a time
gave gains from -6.499 to +6.868. The growth in F was largely due to
**greater sensitivity to wrong links**. Linked loss fell by 0.545
while reassigned loss rose by 36.541. Rotating a fresh audit at
evaluation time is distinct from writing the program on reassigned
evidence. Neither F nor C alone can identify improved learning.

Each new version also faced its predecessor on the next wave. The
table shows earlier minus later loss. Each column uses different
journals, so differences between columns also depend on the wave.

| Author feedback | G0 to G1, wave 2 | G1 to G2, wave 3 | G2 to G3, wave 4 |
|---|---:|---:|---:|
| Linked | +25.864 | +6.541 | -3.822 |
| Reassigned | +3.985 | +15.933 | -1.465 |
| Absent | +13.510 | +1.283 | -2.256 |

## Why the third update lost ground

The following breakdown is [exploratory](exploratory.py), added after
scoring. Each generation contributed 1,908 paired choices on 53
journals, with two endpoints, two starts, three parents and three
author lines. These are repeated conditions. They do not increase the
number of journals. We compare only the linked programs at G2 and G3
in the table. [All arms and generations](exploratory.json) are included.

| Cost relative to the best available action | G2 | G3 | Change in loss |
|---|---:|---:|---:|
| Missed gains from keeping | 117.294 | 106.820 | -10.474 |
| Adoption worse than keeping | 35.966 | 51.473 | +15.507 |
| Restoration worse than keeping | 11.038 | 8.237 | -2.801 |
| Remaining gap to the best option after a switch | 22.927 | 24.517 | +1.590 |
| Total regret | 187.226 | 191.048 | +3.822 |

The three authors predicted a reduction in missed gains. This occurred
in all three lines. Harmful keeps fell from 519 to 441 but harmful
adoptions rose from 216 to 417. Of 312 changes in action, 273 replaced
a keep with adoption. That transition alone added 10.253 units of
loss over all 1,908 decisions. Other changes partly offset the cost.
This decomposition describes the recorded choices. It cannot establish
what caused the authors to choose their objectives.

Across all arms, 10 of 27 installations with subsequent measurements
were harmful to the incumbent, and 13 had positive regret. Restoration
was available for 18 and strictly best in hindsight for six. None was
chosen. The only keep was at G4 in the unaided arm. No prospective
performance estimate for actually keeping or restoring an updater is
available. The advance rule failed. No 2010 transfer panel was built.

## Fixed controls and the amount of history

The [fixed-rule analysis](learning.json) holds the 212 scoring journals
constant and increases support in each wave from 13 journals to 52 or
53. Each method is unchanged. All 16 paired descriptive intervals for
the full minus quarter differences in A and F include zero. The
bootstrap resamples target journals within wave, conditional on the
support set. No multiple-testing or author-level interpretation is
intended. With full support, static selection among four fixed forecasts
produced F values of +150.003 and +73.064. Even a procedure that never
revises itself can benefit from correctly paired feedback.

## Requests and acquisition failures

All 36 reserved calls returned valid expressions. Each arm received
12 revision opportunities, identical expression limits and timeouts
of 720 seconds per call. Inference budgets were matched by opportunity,
not by realized token use. The CLI version was 0.180.0-alpha.5.1.
We requested gpt-6.3-astra with ultra effort via local Codex.
No model, effort or price echo was recorded. Each total was reconstructed
from input and output. The 339,254 reasoning tokens are included in
output. The client recorded 144 reconnections across the 36 calls.
The counters do not measure unreported work during reconnection.

| Feedback | Input | Output | Total |
|---|---:|---:|---:|
| Linked | 189,445 | 129,863 | 319,308 |
| Reassigned | 188,843 | 127,644 | 316,487 |
| Absent | 181,497 | 88,389 | 269,886 |
| All | 559,785 | 345,896 | 905,681 |

[Reservations and terminal events](attempts.jsonl), [display digests](feedback.jsonl),
[numerical submissions and counters](requests.jsonl), [active programs](programs.json)
and [the lock](frozen.lock) preserve the authoring history. Readers can
reconstruct the requests and actions from the anonymous panel and code.
Raw CLI output, article text, identifiers, internal caches and credentials
are not part of this release.

The original [range receipts](ranges.jsonl) include a [date
discrepancy](date-window.md) and an unusable ten-journal allocation.
The [revised parser](identifiers.md) handled multiple ISSNs. The
[second pass](identifiers.jsonl) retained 13 failed HTTP requests and
three stops. The [recovery](recovery.md) covers the two subdivisions
in [the child ledger](subranges.jsonl). The five files exported for
public author replay were checked against the lock after local file
closure warnings during export. All digests matched.

## Offline reproduction

Use a clean checkout with byte-preserving line endings or the archive
and standard Python 3.12 or later. Run the following from this directory.

```sh
python -B -E -S -W error reproduce.py
python -B -E -S view.py report.html
```

The first command checks the [file digests](release.lock), runs the
tests, checks the request logs, reconstructs the authoring state,
refits the credit models and compares all study outputs byte for byte.
It does not contact the index or a model. The second command creates
a new self-contained Chinese report without replacing an existing file.
The upstream title model was independently refit during projection.
Offline scoring begins at the [anonymous forecasts and outcomes](development.json).
It cannot revalidate source membership or refit the word model without
the private projections.

A sensitivity check for the G3 minus G1 linked benefit, omitting
one journal at a time, can be reproduced with the following Python.

```python
from pathlib import Path
import json
from statistics import mean

wave = json.loads(Path("assessment.json").read_bytes())["rounds"][-1]
d = [10000 * mean(p[1]["loss"][j] - p[3]["loss"][j]
                  for p in wave["lines"]["matched"]) for j in range(wave["n"])]
leave_one = [mean(d[:i] + d[i+1:]) for i in range(len(d))]
print(sum(x > 0 for x in d), sum(x < 0 for x in d), d.count(0))
print(mean(d), min(leave_one), max(leave_one))
```
