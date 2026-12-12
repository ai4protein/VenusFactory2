# Learning from reviewed platform help questions

The optional local ranking changes the order of existing help results for
`start`, `agent`, `scientist`, `researcher`, `library`, `settings` and `faq`.
It cannot insert a document or move another topic out of its slot. The Agent
tool and MCP server both call `query_manual`. Empty queries, explicit section
requests and the online service retain their existing behaviour. The tool
permission check, citation format and excerpt budget still apply.

## Prepare reviewed questions

Use a private, trusted directory outside the checkout. The queue is a local
command for Linux with Python 3.12 and the project dependencies. It uses a
single writer, advisory file locks and atomic file operations. Run it in a
separate process from the application. It reads no chat history.

Each batch directory contains three JSON arrays in `feedback.json`,
`validation.json` and `holdout.json`. Provide a reviewed question and its
acceptable manual headings per row. Use the anchors in the current manual.
An example of the record structure follows.

```json
{"id":"nav_01","language":"en","section":"settings","query":"Where can I find settings?","anchors":["header-0"]}
```

Each array must cover all seven topics in both English (`en`) and Chinese
(`zh`). Use 14–512 rows per array, each containing a unique ID within the
batch, a question of at most 1,000 characters and one to four correct
anchors. Review topic balance separately. The coverage check allows unequal
numbers per topic. Separate the authors or sources of all three arrays.
Check for paraphrases by hand. The program rejects duplicate normalized text
across roles and earlier reservations within one state. It folds case,
Unicode compatibility forms and punctuation. It cannot identify all
semantically equivalent questions. Use only non-sensitive test questions
with opaque IDs.

## Run from the repository root

Set `HELP_ROOT` to a private directory. The example assumes the three
reviewed files are already in `inbox/001` under that directory.

```sh
umask 077
export PYTHONPATH=.:src WEBUI_V2_MODE=local
export HELP_ROOT="$HOME/.local/share/venus-help"
python -m scripts.rsi.evaluation.manual_queue seal "$HELP_ROOT/inbox/001"
python -m scripts.rsi.evaluation.manual_queue run "$HELP_ROOT/inbox" --state "$HELP_ROOT/state" --rounds 8
python -m scripts.rsi.evaluation.improve_manual --state "$HELP_ROOT/state" status
python -m scripts.rsi.evaluation.manual_report "$HELP_ROOT/inbox" --state "$HELP_ROOT/state"
```

Sealing creates `READY.json` once and binds the manual and panel digests.
Keep each sealed batch available for the retrospective report. Use a new
numbered directory for new material. The queue reads names in lexical
order and skips prior reservations. To process future batches while the
command runs, add `--watch-seconds 60` to `run`. Stop with Ctrl+C. A single
scan is the default. A single scan fails if the state is busy. A watcher
waits for the next interval when a report or another writer holds the lock.
Watch mode exits on invalid input or a reported
interruption. A batch interrupted after reservation cannot be retried with
the same questions. Preserve it outside the inbox if it prevents further
watching and supply fresh material. A new manual or learning protocol
requires a new state and separately reviewed material.

## Interpret an update

1. The current approved weights are the starting point. The queue records
   the panel digests and reserves the normalized questions before any search.
2. A bounded search considers one English or Chinese feature weight at a time.
   It ranks proposals on feedback by a weighted sum of first hits, reciprocal
   ranks and hits within three results. The exact objective and tie rules are
   in `quality` and `propose`. Each weight is an integer from 0 to 16.
3. The same validation panel screens up to 16 successive proposals. Both
   accepted and rejected steps appear in the freeze event. Validation is
   used for selection, so its score is optimistic.
4. The frozen candidate and the current ranking answer the held-out questions
   through the local help function. A correct hit requires an exact section
   and heading. `rr6` sums 6, 3, 2 or 0 for ranks one, two, three or missing.
   Divide by six times the number of questions for mean reciprocal rank at
   three. First hits, hits within three and `rr6` must all hold or improve,
   with a strict gain in first hits or `rr6`. First hits must also hold or
   improve in each language. A tie leaves the current version in place.
5. The review records both lists of links and the retained version.
   `manual_report` checks recorded decisions and compares the current
   ranking with the original ranking on completed batches. It reports
   losses by topic and language. Pending questions remain unopened.
   This retrospective comparison cannot support another release decision.
   Small groups and past releases can regress even when a batch passes.

## Use or restore a ranking

Only opt in after reviewing `status`, the report and the trusted local
files. In the shell launching the local application or its MCP server, set

```sh
export VENUS_MANUAL_RANKING="$HELP_ROOT/state/active.json"
```

Use an absolute path. Unset the variable and restart the local process to
disable the feature. Each eligible query checks the profile against the
manual for its language. A missing, malformed or mismatched profile falls
back to normal ordering. A valid profile yields a `ranking_revision`
field. Digests detect accidental changes. Anyone who can write all files
can replace digests, so retain an independent copy of the history and
restrict write access.

`status` lists approved revisions and reports whether the file matches
the recorded decision. Recover a missing or malformed projection with
`sync`. To switch back, set `REVISION` to a full approved digest from
`status` and run the rollback command.

```sh
python -m scripts.rsi.evaluation.improve_manual --state "$HELP_ROOT/state" sync
python -m scripts.rsi.evaluation.improve_manual --state "$HELP_ROOT/state" rollback "$REVISION"
```

Rollback appends a decision and preserves the preceding evidence. Preserve
a damaged event chain for investigation. Synchronization refuses to use it.
