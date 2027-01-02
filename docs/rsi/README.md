# Scientist experiments and research protocols

Can an agent learn from earlier mistakes when it decides to keep a rule,
accept a proposal or restore the previous version? We measure the quality of a
proposal separately from the decisions that determine which rule is used on
a new article. The [study directory](STUDIES.md) groups experiments by question
and includes studies that stopped before evaluation.

## Evidence from protein literature

| Question | Finding | Methods and checks |
| --- | --- | --- |
| Did the same approach help with two retrieval tasks? | [Subject headings and citations](feedback-influence/RESULTS.md) · Ranking improved on subject headings and declined on citation contexts. | [Study design](adaptive-audit/ANALYSIS.md) · [Writing](adaptive-audit/WRITERS.md) · [Replay](feedback-influence/README.md) |
| Did the agent get better at choosing who should review the next proposal? | [Five generations on curated abstracts](curation-adaptation/RESULTS.md) · Neither assessment established a consistent benefit of correctly paired feedback over displaced feedback. | [Decision rules](curation-adaptation/DECISIONS.md) · [Public checks](curation-adaptation/READBACK.md) |
| Were there enough examples of harmful reversals to teach a new editor? | [First teaching sample](common-edit/RESULTS.md) · Only one of 24 article pairs contained this mistake. The study stopped before any request for an edit. | [Requirements](common-edit/EDITS.md) · [Counts](common-edit/return_counts.json) |
| Did later generations select more useful mistakes for a new editor? | [Two edits per condition](return-evidence/RESULTS.md) · On 1,048 new article pairs, the final ranking beat three simple choices on both tasks. It trailed the original example selector and the quadratic ridge fit. | [Sample](return-evidence/SAMPLE.md) · [Bounds before scoring](return-evidence/BEFORE_SCORING.md) · [Changes after G3](return-evidence/AFTER_G3.md) |

These studies measure retrieval, indexing, coverage, editorial assessments and preprint revisions.
They leave protein properties and laboratory outcomes untested.
The online service keeps its existing policy.

For everyday use, see the [Scientist tutorial](../manual/en/scientist.md),
[model integration guide](../architecture/model-integration.md),
[service guide](../architecture/services.md) and
[repository layout](../architecture/repository-layout.md).

## Do later drafts learn more from new observations?

[The assessment study](assessment-changes/RESULTS.md) followed 230 papers
whose initial eLife Reviewed Preprint appeared after the teaching cutoff.
The forecast concerned a change in the editor's strength-of-evidence term
on the next version. All 12 writing blocks showed a smaller gain from four
observations at G5 than at G1. The mean difference was −0.007256 Brier
units (95% interval −0.010609 to −0.003848). The G5 reviewer beat a rule
that chose the lowest earlier loss. The improvement over G1 on identical
options remained uncertain.

| Papers | Months | Changes | Learning | Decisions | Program in use | Credit | Report order |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 230 | 22 | 94 | 0/20 | 3/10 | 4/16 | 0/2 | 0/2 |

The fractions count [requirements met](assessment-changes/HYPOTHESES.md)
within each question. Each requires all its comparisons. A [change in
feedback order](assessment-changes/DECISIONS.md) after G3 did not establish
a persistent effect. [Replaying 16 possible outcomes](assessment-changes/FEEDBACK.md)
separates the contribution of the four observations from adjustments
available without knowing their values.

A [post hoc analysis of forecast adjustments](assessment-changes/corrections/README.md)
separates changes in the starting error, the size of each adjustment and
its alignment with that error. The largest drop in benefit came at the
first revision. From G3 to G5 the interval for the change in benefit
included zero.

| Experiment | Valid programs / requests | Measured tokens | Record |
| --- | ---: | ---: | --- |
| Assessments | 180 / 180 | 6,075,288 | [Costs by round and history](assessment-changes/USAGE.md) |

Run the [assessment reader](../../scripts/rsi/evaluation/audit_assessment.py)
from the repository root. The second command adds the 50,000 paired resamples
and requires NumPy. Both work offline. [The study guide](assessment-changes/README.md)
explains which checks require the original archive.

```bash
python -B -S scripts/rsi/evaluation/audit_assessment.py
python -B scripts/rsi/evaluation/audit_assessment.py --resample
```

## Why did revision forecasting stop?

The [first intake](revision-alerts/FIRST.md) in biochemistry and biophysics
contained ten repeated DOI and version pairs. In [two new subject feeds](revision-alerts/RESULTS.md)
we reserved 476 molecular biology and 480 cell biology papers. Of 1,093
papers in the development windows, 194 had a second version within 180 days.
All 194 appeared in an earlier inventory of papers with multiple versions.
After the independence check, none of the 345 papers assigned to development
had a revision. The fitting set and four teaching waves failed
[admission](revision-alerts/ADMISSION.md).

Both studies stopped without model requests, model tokens or target scores.
They provide no estimate of learning or decision quality. The [study guide](revision-alerts/README.md)
distinguishes the retrospective explanation from the planned comparisons.
Run the [public count checks](../../scripts/rsi/evaluation/audit_alerts.py)
from the repository root without additional dependencies.

```bash
python -B -S scripts/rsi/evaluation/audit_alerts.py
```

The [next comparison](revision-transfer/RESULTS.md) used bioinformatics
and cancer biology. Changing the [sampling calendar](revision-transfer/SAMPLING.md)
yielded enough teaching errors to pass admission. The first three
reservations failed before the client could launch a model turn.
Token use was unreported. The remaining 150 slots were never reserved.
All 960 later targets remain unscored. The [offline reader](../../scripts/rsi/evaluation/audit_transfer.py)
checks the intake, schedule, failure records and missing usage.

```bash
python -B -S scripts/rsi/evaluation/audit_transfer.py
```

## Does experience improve decisions on new journals?

[Europe PMC coverage](evidence-availability/RESULTS.md) uses a sequence of four
lookups in a journal to forecast the flags on four other citations. The
writer received feedback about supplements. It could change the initial
forecast, its correction after a lookup, the scores for installing and
returning, the credit update and the choice of examples for its next edit.
The [five rounds](evidence-availability/PROGRAMS.md) compare correctly
paired feedback with displaced and withheld feedback. Both control groups
can revise their programs. The full procedure improved on full-text flags and deteriorated on supplements. On identical options, mean decision loss rose slightly in both assessments. The [function exchanges](evidence-availability/AFTER_G3.md) separate the changes after G3. [Replaying one error](evidence-availability/CREDIT.md) separates the explicit error code from the size and direction of a gain.

The [external test](deposit-coverage/RESULTS.md) uses the same writing histories
on a separate sample of 2026 Crossref records. In 141 of 143 assessment journals, all eight flags were identical. The active procedure improved from the first generation to the fifth. It trailed a fitted empirical Bayes update and had no clear advantage over the condition without feedback.
[Sampling](deposit-coverage/SAMPLE_PLAN.md) allowed a single page per
interval. All 12 intervals covering days 1–5 reached the limit.
[The transfer criteria](deposit-coverage/TRANSFER.md) account for shared
depositing organizations. The year, service and journals changed together.

| Sample and resampling unit | Groups | Learning from lookups | Decisions on common options | Procedure in use |
| --- | ---: | ---: | ---: | ---: |
| Europe PMC supplements | 82 | 1/19 | 5/9 | 2/9 |
| Europe PMC full text | 133 | 7/19 | 3/9 | 5/9 |
| Crossref by journal | 143 | 8/19 | 4/9 | 4/9 |
| Crossref by member | 29 | 7/19 | 4/9 | 4/9 |

The two Crossref rows use the same observations. The second resamples whole
Crossref members, preserving each member’s journals.
Each fraction counts requirements met within one family. The
[decision rule](evidence-availability/COMPARISONS.md) requires every comparison
in that family. The same observations can enter several comparisons. [Limits computed before scoring](evidence-availability/ATTAINABLE.md)
test whether the forecasts could differ enough even under favorable outcomes.

| New writing experiment | Valid programs / requests | Tokens | Accounting |
| --- | ---: | ---: | --- |
| Coverage | 156 / 156 | 5,042,387 | [By round and condition](evidence-availability/USAGE.md) |

The shared first draft in each of the 12 blocks counts once. Each condition
received 48 further requests under the same limits. Token use varied.
The [local Codex client](evidence-availability/BUDGET.md) requested
`gpt-6.3-astra` with `ultra` effort. No reply confirmed the model, effort
or price. Crossref required no new drafts.

An [earlier preprint study](citation-refresh/SAMPLE.md)
retained 1,213 works against a minimum of 1,280. It stopped before any
writing or outcome analysis. See [entry requirements](citation-refresh/INTAKE.md)
and [earlier inventories](citation-refresh/INVENTORIES.md).

### Inspect a decision and check the release

Run from the repository root. The first two commands use only the
Python standard library. The last replays all paths and repeats the
uncertainty calculations with NumPy.

```bash
python -B -S scripts/rsi/evaluation/trace_coverage.py supplements
python -B -S scripts/rsi/evaluation/audit_coverage.py
python -B scripts/rsi/evaluation/audit_coverage.py --paths --resample
```

The [trace](../../scripts/rsi/evaluation/trace_coverage.py) shows what
was known before each choice and its immediate and terminal costs. The
[audit](../../scripts/rsi/evaluation/audit_coverage.py) checks the tables and can
reconstruct every journal path. See the [file guide](evidence-availability/READBACK.md)
for individual commands and [the error experiment](evidence-availability/ERRORS.md)
for how we measure a mistake’s effect on the next decision. The commands
make no model calls and cannot independently verify the original source
records or a provider’s execution.

## Reproduce the indexing results and stopping decision

Use a checkout with LF line endings. Git preserves the published records in a
fresh checkout. If an older working copy converted a source file to CRLF, extract
the source ZIP for the same revision into a new folder. Keep the original hashes.

From the repository root, run either command. The first uses the Python
standard library. The second also reconstructs 50,000 paired resamples per
analysis and requires NumPy.

```bash
python -B -S scripts/rsi/evaluation/audit_indexing.py
python -B scripts/rsi/evaluation/audit_indexing.py --resample
```

The [reader](../../scripts/rsi/evaluation/audit_indexing.py) checks the published
assignments, token counts, decision summaries and stopping rule. It covers 372
writing opportunities, 369 valid programs and 7,906,635 measured tokens.

| Study | Valid programs / opportunities | Tokens | Comparisons meeting every requirement |
| --- | ---: | ---: | --- |
| [Five generations](curation-adaptation/READBACK.md) | 153 / 156 | 2,790,030 | 0 of 64 |
| [Teaching sample stopped at intake](common-edit/RESULTS.md) | 0 / 0 | 0 | No assessment |
| [Selection of examples](return-evidence/USAGE.md) | 216 / 216 | 5,116,605 | 6 of 120, no complete group |

The [paired comparisons](return-evidence/contrasts.csv) report gains between
edits and differences between generations separately.
The [information checks](return-evidence/MECHANISM_CHECKS.md) follow decisions
when the available delayed scores change. A successful check means the released
numbers agree. These commands make no model requests. Reconstructing the
[original article selection](return-evidence/REPLAY.md) requires the retained
source data.

## Earlier studies and local protocols

In the [five-generation trial study](action-credit/README.md), Scientist
proposed new ways to learn from past decisions on protein literature.
The study separates submitted rules, the supervisor’s choices and missing
deliveries. It includes an offline numerical replay.

The [supervisor replay](supervisor/README.md) lets completed trials change
later decisions on the same offers. Exhaustive reassignment identifies
which decisions could respond to the pairing of historical feedback.

The [Codex fallback pilot](codex-fallback/README.md) records the failed requests,
token use and decision outcomes of three literature screening proposals.

The [protein literature transfer study](PROTEIN_LITERATURE.md) evaluates
later review screening using decisions from the preceding study as history.

The [Scientist review screening study](REVIEW_STUDY.md) reports the paired
cross-domain evaluation of strategy updates, refusals and reversals.

The [property-first acquisition plan](RESEARCH_PROJECT_MODELS_10000.md) records
the criteria for model collections and how to count unfilled coverage.
The [manual ranking guide](MANUAL_LEARNING.md) describes review of help queries,
rejection of unsuitable changes and restoration of an earlier ranking.

Published study directories contain their protocols, numerical tables and
verification commands when available. Keep raw inputs and private receipts outside
the checkout. Local run data belong in ignored `research_runs/`. Machine-specific
profiles, dated work logs and revision backups stay under ignored
`archive/research-notes/`.

The host-admitted computation registry `configs/rsi/paper_steps.json` is local
configuration. Start from `paper_steps.example.json` when needed. New definitions
are stored in `research_runs/case_definitions/` and verified by checksum. Legacy
`configs/rsi/paper_step_definitions/` entries remain readable for existing sites.

## Rechecking a closed evaluation

The read-only command `python scripts/rsi/evaluation/audit_closed_evidence.py SCORES REPLAY HISTORY`
writes descriptive counts as JSON to standard output. Supply distinct original and
replay reports with identical bytes and the matched-history recipient audit. The
reader checks allocation totals, failures, per-method comparisons and chronological
exposure to program history. A task that occurs for the first time within one
experimental unit can still have been seen in another unit.

A model can pass review within a goal that exhausted its budget. Report both units.
Keep the original campaign status even when a subsequent assessment succeeds.
For a comparison on unseen tasks, check task overlap against the project history,
report the common starting library and total costs, and retain every assigned task.
A failed replay leaves the corresponding efficacy comparison unresolved.

## Earlier work on weather and period estimation

The [Scientist climate runner](CLIMATE_SCIENTIST.md) learns forecasting programs,
exploration and decision rules from past errors. Its [registered comparison](CLIMATE_RQ3.md)
uses separate historical, adaptation and evaluation divisions.

The [LINEAR study plan](LINEAR_RQ3.md) fixes the period recovery task, controls
and four checkpoints. Its [findings and replay instructions](LINEAR_RESULTS.md)
separate accumulated task performance from gains after a common restart.

## Comparing versions of the three modes

[Learning from failed Scientist report drafts](SCIENTIST_REPORT_LEARNING.md)
describes the editor's preflight rules, retrospective replay, recovery and
generation of document regression cases.

[Learning review shortcuts](REVIEW_LEARNING.md) describes the optional local
preferences in Agent, Scientist and Researcher and how to turn a rejected
change into a reviewed regression test.

[Framework history](FRAMEWORK_HISTORY.md) covers the offline checks, review of
new catalogue versions and a separate audit for externally scored paired studies.
Run `python -m scripts.rsi.evaluation.framework_history run research_runs/check-001`
from the repository root. Use a new output directory for each run.

For an ordered series of three or more versions, run
`python -m scripts.rsi.evaluation.audit_series PLAN REPORT_0 REPORT_1 REPORT_2`.
The [offline date example](FRAMEWORK_HISTORY.md#follow-three-or-more-versions)
demonstrates how to keep the middle report fixed across comparisons and
account for shared costs.

## Keeping the research guide current

When a study adds a folder with Markdown documentation, add one row to
[the directory](STUDIES.md). Link to its result or stopping record first.
Use the second column to say what changed or why the study stopped.
When several folders use the same decisions, describe their distinct roles.
An additional analysis of a result does not supply another independent sample.

If a finding changes the project overview, update [English](../../README.md)
and [Chinese](../../README_CN.md) together. Use the same evidence links.
Run this check at the repository root with Node 24 after installing the
frontend dependencies.

```bash
node --test frontend/tests/readme.test.mjs
```

The check compares the two editions, verifies each study entry and checks
the coverage, assessment and revision summaries against their numerical records.
The [developer guide](../development.md#keep-the-repository-front-page-current)
explains how to refresh the catalog separately.
