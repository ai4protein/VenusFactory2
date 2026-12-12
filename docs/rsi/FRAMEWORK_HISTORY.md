# Comparing versions of the three modes

The two checks on this page answer different questions. One measures software behaviour on offline fixtures. The other audits closed, externally scored records of a paired study. Neither runs a research agent or changes deployment settings. Run the commands from the repository root using the test environment.

## Check an agent release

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
4. A reviewer inspects the change and can add the exact `candidate.json` as the next numbered JSON file in `configs/rsi/framework_history/`. Keep earlier versions unchanged. Git review is the approval boundary. Each version records a digest of the previous catalogue. The command never changes this directory. Run the checks again with the new version. If a release regresses, retain both results and use the previously reviewed Git revision as the reference.
5. Inspect the paired transitions and any environment differences. Only a failed-to-passed transition is listed under `fixed`. The comparison is descriptive. The recorded environment covers named controls, not the machine's full state. Retain the dependency lock, archive provenance and execution logs separately.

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

For each mode and exposure group (`seen`, `unseen`, `unknown`), compute the final minus initial number of passes in each arm. Subtract the before-arm gain from the after-arm gain and divide by the number of allocated pairs. The output is in percentage points. A higher final score can coexist with a smaller gain. A different archive tests access to history. A change to the policy tests the approach to the task. Only a comparison of update rules addresses the stronger learning claim.

Report comparable resources and uncertainty at the independent allocation level in any study. This tool gives counts and arithmetic contrasts only. It does not estimate confidence intervals, establish independence or infer causal effects. Keep synthetic, retrospective and prospective reports separate.
