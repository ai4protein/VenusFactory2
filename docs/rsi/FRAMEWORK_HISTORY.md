# Comparing versions of the three modes

The two checks on this page answer different questions. One measures software behaviour on offline fixtures. The other audits closed, externally scored records of a paired study. Neither runs a research agent or changes deployment settings. Run the commands from the repository root using the test environment.

## Check an agent release

Use Node.js 24 alongside Python for the three modes' offline navigation
checks. These checks import the frontend learner directly.

```sh
python -m scripts.rsi.evaluation.framework_history run research_runs/release-a
python -m scripts.rsi.evaluation.framework_history run research_runs/release-b
python -m scripts.rsi.evaluation.framework_history compare research_runs/release-a/run.json research_runs/release-b/run.json
```

Run the first two commands in their respective revisions, preserving the output of each. The destination must be new. Each directory contains a JSON record and a Markdown summary. In an exported archive the optional `--archive-revision` is a caller-supplied source identifier. Record the provenance of that archive separately. Checksum equality detects changes to records, but cannot authenticate their origin.

The catalogue starts with offline checks of discovery previews, Scientist runtime accounting, dossier exports and shared model selection. It includes no live LLM, billing, model training or biological evaluation. A small command-line fixture can check admission or recovery without establishing that the provider is reachable. Harness pins are declared versions, not observations of installed binaries.

| Exit | Meaning | Next step |
|---|---|---|
| 0 | All reviewed checks passed | Retain the report with its source revision |
| 1 | Failed, skipped, missing, repeated, interrupted or invalid | Inspect the failures and retain the record. Use a new destination on retry |
| 2 | A clean, changed panel needs review | Inspect the proposed catalogue and the test diff before accepting a new version |

Run the checks only from a trusted checkout. The collector executes repository tests using pytest. It does not load paths from JSON results. The environment flags suppress dotenv loading and model downloads in normal tests. They do not establish a network sandbox.

### Extend coverage

1. Add an offline test to `tests/framework/<mode>/test_*.py`. The modes are `agent`, `scientist`, `researcher` and `shared`. Use stable parameter IDs and unique filenames. Changes to the list of configured harnesses or provider protocols also generate new parameterized inventory checks. A disabled or deleted route must not erase a prior test. Preserve its historical fixture if the route is retired.
2. Run the collector. A change to an existing module or ancestor conftest conservatively revises all affected checks. Coverage that depends on external fixture files must pin those inputs in the test itself. The collector hashes parameter suffixes rather than exporting their values.
3. Compare the IDs in `delta` with the reviewed version. Missing IDs keep their place in the denominator. A run with missing IDs cannot propose a replacement. Where possible, rerun both software revisions against the exact same updated tests and collector. Do not pool new, revised or absent checks with unchanged pairs.
4. A reviewer inspects the change and can add the exact `candidate.json` as the next numbered JSON file in `configs/rsi/framework_history/`. Keep earlier versions unchanged. Git review is the approval boundary. Each version records a digest of the previous catalogue. The `run` command leaves this directory unchanged. The separate [stage-reviews command](REVIEW_LEARNING.md#extending-the-framework) can prepare the next file for additive navigation checks. Run the checks again with the new version. If a release regresses, retain both results and use the previously reviewed Git revision as the reference.
5. Inspect the paired transitions and any environment differences. Only a failed-to-passed transition is listed under `fixed`. The comparison is descriptive. The recorded environment covers named controls, not the machine's full state. Retain the dependency lock, archive provenance and execution logs separately.

The comparison lists `comparison_limits` whenever either run has an unreviewed
panel, the catalogues disagree, the recorded environments differ or coverage
is missing. Raw transitions remain visible. A failed-to-passed transition is
credited in `fixed` only on a common reviewed panel under matching recorded
conditions. Retain the `regressions` list as alerts for every lost pass,
including unobserved checks. These alerts alone do not establish a causal loss.

## Audit a closed comparison of learning

Use this command with a plan fixed independently of the agent and dated before evaluation. It reads JSON only. No source code, data files or executable instructions are taken from study records.

```sh
python -m scripts.rsi.evaluation.audit_learning plan.json
python -m scripts.rsi.evaluation.audit_learning plan.json before.json after.json
```

The first invocation validates the plan and prints its canonical digest. Store that digest in an independent dated record and in both reports. The second prints a descriptive comparison. A digest cannot establish when the plan was fixed, whether material was actually unseen, or whether human review was independent.

A minimal synthetic plan for checking spreadsheet answers follows. Use stable content identifiers for paired tasks of comparable difficulty. Record initial-state and feedback-schedule identifiers in the common conditions. Limit each comparison to a change in the archive, policy or update rule.

```json
{
  "schema": "venus.paired-review.v1",
  "scope": "synthetic",
  "common": {
    "rubric": "table-audit-v1", "model": "mock", "provider": "offline",
    "harness": "fixture", "feedback_schedule": "same-review-rounds",
    "initial_state": "shared-start", "request_limit": 20
  },
  "arms": {
    "before": {"archive": "a", "policy": "p", "updater": "old"},
    "after": {"archive": "a", "policy": "p", "updater": "new"}
  },
  "assignments": [
    {"id": "one", "mode": "agent", "block": "table-set", "exposure": "unseen",
     "initial": "table-A", "final": "table-B"}
  ]
}
```

A closed report contains the plan digest, the arm name, a copy of the common conditions, that arm's configuration and the outcome of each assignment. This example shows the field layout only. Insert the digest computed from the plan. The after report uses the other configuration.

```json
{
  "plan_digest": "<digest>",
  "arm": "before",
  "common": {
    "rubric": "table-audit-v1", "model": "mock", "provider": "offline",
    "harness": "fixture", "feedback_schedule": "same-review-rounds",
    "initial_state": "shared-start", "request_limit": 20
  },
  "configuration": {"archive": "a", "policy": "p", "updater": "old"},
  "results": [
    {"id": "one", "initial": {"test": "table-A", "status": "pass"},
     "final": {"test": "table-B", "status": "limited"}, "requests": 4}
  ]
}
```

Each result represents a complete assignment under a fixed retry policy. Include all requests, including retries and feedback. Accepted statuses are `pass`, `fail`, `limited`, `abstain`, `exhausted` and `error`. Only a pass contributes to the delivered success count. A missing record suppresses that group's comparison and returns a non-zero exit code. A service interruption remains a separate outcome. It cannot establish failure of a scientific hypothesis.

### Material identity and prior exposure

The v1 example above remains readable. Its exposure labels are declarations.
For `venus.paired-review.v2`, also record the following in the independently
frozen plan and use the resulting digest in both reports.

- Include `rubric_sha256` in the common conditions. Give each assignment a
  `material_sha256` object with the SHA-256 of each phase's assessment material
  under `initial` and `final`. Copy the corresponding digest into the phase
  result as `material_sha256`. Hash canonical material bytes without display IDs.
- Supply `prior_material_sha256` with `before` and `after` arrays of earlier
  material digests. Use an empty array only for a known empty history and
  `null` for an unavailable inventory. A missing inventory yields `unknown`.
  If the arms have seen different phases, the result is `mixed`. Matching
  nonempty exposure yields `seen`. No overlap yields `unseen` within these records.
- Omit the exposure label or provide the matching value. The audit rejects
  contradictory labels, reused material and changes between plan and reports.
  A digest checks exact content. It cannot rule out paraphrases, shared templates
  or omissions from a submitted inventory.

### Distinguish delivery from assessed outcomes

The output uses `venus.paired-review.summary.v2`. For each mode and exposure
group, subtract initial passes from final passes in each arm. Subtract the
before-arm gain from the after-arm gain and divide by the number of allocated
pairs to obtain the difference in percentage points. Only a comparison of
update rules addresses whether the learning procedure changed.

- `complete` tracks receipt of every assignment. The all-assignment measure
  `delivery_difference_in_gains_pp` treats a service interruption as non-delivery.
- `fully_scored` additionally requires independent pass/fail assessments in both
  phases in both arms. A group's `difference_in_gains_pp` is null unless every
  pair is scored. Report `scored_subset` with its pair and exclusion counts as
  a conditional result. Recovery from an outage is never a scored gain.
- A missing report row suppresses the group's all-assignment contrast and
  produces a nonzero exit code. The command can return zero for complete records
  that include interruptions. Check `fully_scored` before using a study contrast.

Report comparable resources and uncertainty at the independent allocation level in any study. This tool gives counts and arithmetic contrasts only. It does not estimate confidence intervals, establish independence or infer causal effects. Keep synthetic, retrospective and prospective reports separate.

### Reading the paired contrasts

The v2 audit compares exposure separately at each phase. A plan that exposes
the initial test only to one version and the final test only to the other is
mixed even though each version has seen one test. The phase counts include
unreported assignments. The raw differences remain available when inventories
differ. Use comparison_limits to identify the unmatched conditions.

The scored subset gives pass and fail transitions, within-version changes and
the final pass-rate gap. A positive difference in gains can arise solely from
a decline in the earlier version. In that case relative_without_after_gain is
true. The narrower matched_unseen_difference_in_gains_pp also requires identical
recorded inventories, unseen assessment material and full scoring.

## Follow three or more versions

The series audit compares closed reports in order. It accepts a single record
for each version. The same middle record contributes to both adjacent contrasts.
The direct first-to-last contrast shares observations with those comparisons.

Run the following commands from the repository root in a POSIX shell. The date
example uses three handwritten rules, no agent, no network and no model requests.
It exercises scoring, a control without feedback and two conflicting feedback
patterns. The reports preserve all responses including incorrect answers.

~~~sh
export PYTHONPATH=.
out=research_runs/date-example
python tests/rsi/learning_series_example.py "$out"
python -m scripts.rsi.evaluation.audit_series "$out/plan.json"
python -m scripts.rsi.evaluation.audit_series "$out/plan.json" \
    "$out/fixed.json" "$out/latest.json" "$out/majority.json"
~~~

Use a new output directory for each example. Plan-only mode prints its digest.
Preserve a dated plan independently before any prospective study. Reconstructing
a plan from a retrospective result cannot establish when the plan was fixed.

### Records

Use the generated JSON as an example of venus.learning-series.v1. The common
conditions and phase fields follow the paired v2 format.

* The ordered versions have unique id values. Each parent names the previous
  id and the first parent is null. Include a configuration and a prior material
  inventory for every version. Use distinct immutable version identifiers in
  real records. Only one of archive, policy or updater may vary across the
  series. The audit can check the declared order but cannot verify ancestry
  independently.
* Each assignment supplies the hashes of both assessments and two ordered
  lists. feedback_sha256 binds the canonical input of each example.
  feedback_message_sha256 binds the full message including its correction.
  Use the same input representation for feedback and assessment. Two empty
  lists identify the control without feedback. No assessment input may occur
  anywhere in the feedback schedule. A short, matching prefix is retained as
  incomplete feedback. Changed content or order invalidates the record.
* Each report carries version, plan_digest, common, configuration,
  shared_requests and results. Each result includes the received feedback
  lists and the requests spent on that assignment, including retries. Count
  shared revision calls once per version in shared_requests. The common
  request_limit is per assignment. total_request_limit includes the shared
  cost and all assignments. Missing assignments leave the total uncertain
  across every group. These fields measure requests only.
* The audit computes exact-content exposure across every version inventory.
  Distinct byte sequences can still come from a shared template. The date
  example deliberately uses the same template. Unseen refers only to the
  supplied material identifiers.

### Outcomes and exclusions

For each mode, feedback condition and exposure group, a single common subset
requires pass or fail in both phases and complete feedback for every version.
A missing observation in the middle version also removes that assignment
from the conditional first-to-last contrast. Exclusion reasons can overlap.
The row counts, delivery changes and all reported costs remain visible.

The jointly_scored contrast gives each common assignment equal weight.
The all_assigned_equal_block_difference_pp contrast averages within blocks
and then weights blocks equally. It requires the entire group. Each weighting
has its own gain and relative-decline indicator. The matched_updater_difference_pp
field additionally requires the updater to be the only varying factor,
comparable inventories, new material, a feedback panel and complete version
costs. Read its sign with equal_block_gain_pp and the final pass counts.

The CLI exits 1 for missing, unscored or incomplete-feedback records and 2 for
invalid input. A zero exit status concerns completeness. Inspect comparison
limits, control panels and per-block outcomes before interpretation.
The tool neither establishes independence nor certifies self-improvement.
