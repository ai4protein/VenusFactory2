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

These experiments measure retrieval and indexing on published descriptions.
They do not assess protein properties or laboratory outcomes.
The online service keeps its existing policy.

For everyday use, see the [Scientist tutorial](../manual/en/scientist.md),
[model integration guide](../architecture/model-integration.md),
[service guide](../architecture/services.md) and
[repository layout](../architecture/repository-layout.md).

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
