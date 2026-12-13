# Learning from failed Scientist report drafts

Scientist uses a session-specific editor for the Markdown report and the copy inside the downloaded ZIP. It can learn to check selected fields before assembling the first draft. A separate proof runs on every draft. The editor can only change document formatting. It has no connection to planning, model selection, tools, training, evaluation or publication decisions.

## How a draft changes the next one

An objective might quote a heading such as `## Appendix`. Left as written, it becomes a section of the exported report. Other supported conflicts include an extra task checkbox, a line resembling a recorded status or assessment, and an unmatched backtick or tilde fence. The editor escapes competing Markdown punctuation or quotes a statement. Balanced code examples remain examples. This is a limited structural check, with no claim to cover every Markdown dialect, validate factual content or sanitize HTML.

The editor starts without preflights. It composes a draft, checks the supplied fragments and revises the draft if necessary. The second pass verifies the changed fragments and reuses the proof of unchanged fragments only when their input is identical. Earlier versions, rejected proposals and failed first drafts are represented by their structural records. The saved goal and its evidence stay unchanged.

A rule picks a Markdown marker and can constrain the field and line layout. For example, after repeated failures in plan titles the editor can check multiline titles containing a hash sign before composition. It never treats a marker alone as a defect. The document checker must find a real structural conflict before changing any text.

* At least two different development tasks must support a new rule. The editor compares coverage and preflight work on up to twelve recent development tasks. A rule that repeatedly checks clean text can be replaced by a narrower one.
* After proposing a rule, the editor freezes it for the next three distinct tasks. The incumbent keeps drafting. The candidate is scored from the same verified observations and can affect only later tasks. These three tasks stay out of the development window.
* Adoption requires fewer revisions or fewer structural scans, with no extra scans overall, no new revision on a previously successful draft and no loss of an early correction in the remembered failure patterns. A rejected false alarm constrains later proposals. A review decision can veto a narrower rule that would forget a past repair.
* Each task counts once across Markdown and ZIP downloads. An unsuccessful ZIP assembly adds no event. If the journal changes during assembly, a stale observation is dropped. A later export can record that task against the new version.

A scan is one call to the fragment checker. A preflight costs one extra scan. Fixing a missed fragment also costs one extra scan. Count whole-document revisions separately. Extra preflights on clean text can outweigh savings from earlier corrections. Neither count measures wall time.

## Local operation

This runs on the Linux backend for an authenticated local export of an idle goal with status `completed`, `failed`, `cancelled` or `budget_exhausted`. Intermediate and online exports still get mandatory document checks. Set `VENUS_SCIENTIST_REPORT_LEARNING=0` to disable local learning and use only the mandatory checks.

The session's private `.scientist-report-v1.jsonl` is outside the goal workspaces and exported archives. It stores hashed task IDs, field categories, coarse Markdown markers, error types, costs, version references and explicit restores. The journal omits text, filenames, user IDs and model output. Structural metadata may still reveal usage. Keep the file private. The hash chain checks consistency, without authenticating the writer or detecting removal of a complete suffix.

Replay is bounded to 1,024 tasks, 1,024 fragments per task and 4 MiB with 16 KiB reserved for restores. If a journal cannot be validated, the export falls back to mandatory proof without replacing the history. A full journal stops recording. Archive it privately while the session is idle before starting a fresh history. Preserve the original for later review.

## Replay and recovery

Run from the repository root with the normal Linux test dependencies and `PYTHONPATH=src`. Set `SESSION` to the server-owned directory for one local session. The optional seed command is for a **new** journal only. Use IDs of closed Scientist tasks in that session, supplied in chronological order. This reconstructs document formatting from saved goal records. It cannot establish the exact bytes an older renderer delivered. No goal resumes. A failed import installs no history.

```sh
export PYTHONPATH=src
JOURNAL="$SESSION/.scientist-report-v1.jsonl"
python -m scripts.rsi.evaluation.report_learning "$JOURNAL" --seed-from "$FIRST_GOAL" "$SECOND_GOAL"
python -m scripts.rsi.evaluation.report_learning "$JOURNAL"
```

To return to the initial version, append a restore. The command ends any pending comparison. Earlier records, task identities and regression examples remain available.

```sh
python -m scripts.rsi.evaluation.report_learning "$JOURNAL" --restore 0
```

## Growing the regression suite

```sh
python -m scripts.rsi.evaluation.report_learning "$JOURNAL" --propose ../new-document-cases
```

The new directory contains one JSON recipe per observed field, marker and line layout. No text or executable code is copied. The framework substitutes fixed editorial examples in the real report function. Inspect the recipes, add new approved cases to `tests/framework/scientist/report_cases/` and follow the [framework catalogue review](FRAMEWORK_HISTORY.md#extend-coverage). Check the proposed delta, retain every earlier catalogue and rerun the new version. The editor cannot install tests, change source or release a version of the application by itself.
