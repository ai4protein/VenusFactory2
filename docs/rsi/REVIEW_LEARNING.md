# Learning review shortcuts

In a local workspace, open **Review preferences** on an eligible result and select **Enable learning**. Pick the view you want to see first for similar records. The suggestion is a shortcut. You decide whether to open it. Neither following a shortcut nor opening a result casts a vote.

| Mode | What the preference controls |
| --- | --- |
| Agent | Answer or activity on a completed reply with a process record |
| Scientist | Overview, activity or available project files, taking account of run status and whether this is a later iteration |
| Researcher | Report or sources on a result that includes both |

The three histories are separate and off by default. These preferences have no effect on prompts, model or harness selection, agent actions, permissions, scientific decisions or deployment. Opening a view may use its usual data requests. The learner has no upload endpoint.

## How a version is selected

The initial suggestion is the overview. Each record contributes at most one explicit vote. Within each mode a round has three chronological parts.

1. The first six votes propose changes to the current table. The candidates group observations by status, iteration, the two together or neither. Scientist can also group by file availability. Candidates can learn from the current six alone or include the development votes of accepted ancestors.
2. The next three votes select a rule. It needs a net gain on development votes and at least one additional correct choice with no lost correct choice on selection. Ties favour more selection gains, more correct development choices and fewer table edits, in that order. The proposal freezes at vote nine.
3. The last three votes compare the frozen proposal with the current version. Promotion requires at least one new match and no lost match. Otherwise the incumbent stays in place. Rejected rounds and their scores remain in the history. Selection and final votes never become development examples.

A passing round only covers the three observations checked. Later preferences can change. To measure the experience before each promotion, count the incumbent's matches on the final three votes of every complete round, including unsuccessful ones. Keep this separate from candidate scores. These counts concern interface preferences and provide no estimate of scientific performance.

## Storage and recovery

Pause to hide suggestions and stop recording. Restore an earlier accepted version to branch from it. A restore ends the current partial round. The votes remain in the record and cannot be reused. Export before clearing. Clearing requires confirmation and affects only that mode in the current browser profile.

Where secure hashing and browser locks are available, preferences persist locally across tabs of the same origin, including users sharing the browser profile. A salted digest identifies a record for duplicate detection. Without those APIs the journal lasts for the current page. The log contains categorical context, view choices and restores. It excludes conversation text, file contents and credentials. At 1,200 events the log stops accepting votes and restores. Pause, export and then clear to start a new history. There is no automatic eviction.

**Export history** replaces identifiers with sequential numbers and omits the salt. The exported sequence still describes usage. Inspect it before sharing. Use Node.js 24 to replay it offline from the repository root.

```sh
node frontend/scripts/review-audit.mjs scientist-review-history.json
node frontend/scripts/review-audit.mjs scientist-review-history.json --propose ../new-review-cases
```

The audit checks that the exported scores and version history agree with the votes. It cannot establish where votes came from. A rejected proposal that would lose a correct choice can produce a JSON test case. A case records a sequence and the positions where the previous version was correct. The test reruns the current code and checks that it preserves those choices. The proposal directory must be new. No proposal is installed automatically.

## Extending the framework

1. Review the sequence and protected positions independently. Prefer a minimal synthetic reproduction. The initial cases in this repository use simulated preferences only.
2. Copy each approved JSON file with its digest-based name into `tests/framework/<mode>/review_cases/`. Commit the cases on a development branch. Use a clean checkout and new destinations outside the repository for both runs.
3. Generate the next catalogue and inspect the delta, case files and candidate digest. The command can only add a numbered file for passing, additive review tests. It leaves it uncommitted. If a check changed or disappeared, use the general [framework review](FRAMEWORK_HISTORY.md#extend-coverage) procedure.
4. Run the new catalogue and retain both reports. Submit the new version for Git review with all earlier versions intact.

```sh
python -m scripts.rsi.evaluation.framework_history stage-reviews ../review-proposal
python -m scripts.rsi.evaluation.framework_history run ../review-confirmation
```

The protocol `review-navigation.v1` defines the replay rules as well as the event format. For incompatible changes, version the protocol and retain a replay path for old journals. Do not reinterpret old feedback or rewrite historical reports.
