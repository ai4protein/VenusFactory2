# Reproducing the independent article evaluation

The units, exclusions and decision criteria appear in [SAMPLE.md](SAMPLE.md) and [ANALYSIS.md](ANALYSIS.md). The [history audit](ORIGIN.md) distinguishes the original requests from the present evaluation. There are no model requests in the commands below.

## From released numerical data

Use an unmodified checkout with LF line endings. Run each command as a separate Python process from this directory. Use a clean environment with Python 3.14.3 and NumPy 2.5.5, single-threaded BLAS and no startup hooks. The original analysis used `-B -S -W error` with NumPy added by `PYTHONPATH`. With an isolated virtual environment, omit `-S`. An exact comparison can fail after numerical library or platform changes. Retain such differences.

Once all stages are available, obtain the expected SHA-256 values for `choices.lock`, `cold.lock` and `results.lock` from the release history. Compare them with a trusted copy. In the commands below, replace each capitalized digest with its 64 lowercase hexadecimal characters.

```text
python -B -W error -m unittest discover -s . -p "test_*.py"
python -B -W error external_flow.py --check RESULTS_DIGEST
python -B -W error external_flow.py --replay-actions CHOICES_DIGEST
python -B -W error external_flow.py --replay-reference COLD_DIGEST
python -B -W error external_flow.py --repeat RESULTS_DIGEST
```

The first evidence check verifies the linked records, source and output bytes, and all feature and position commitments. The next command accepts the numerical summaries and frozen offers. It recomputes every decision without access to the released actions. The reference command has read access to the actions for comparison with an independent interpreter. Both decision commands deny reads of the terminal observations and all result files. The final command recomputes the score inputs from the numerical features, all component scores, resampling bounds, deletion checks and diagnostics. It compares each file byte for byte. None of these four commands writes to the study.

The working files are as follows.

| Files | Contents |
|---|---|
| `roster.json` | Positions within the previously specified corpus and the past role and year boundary of each journal |
| `methods.lock`, `commitments.json`, `reconstruction.lock` | Input fingerprints, masked query digests and the projection reconstruction receipt |
| `visible_*.jsonl`, `terminal_*.jsonl` | Journal index, panel, query index, numerical feature matrix, answer column and nonce for each query |
| `numeric.json`, `support.lock` | Observed rankings available for adaptation, with an input receipt |
| `menus.jsonl`, `choices_*.jsonl`, `ratings_*.jsonl`, `omissions.json`, `authority.json` | Legal alternatives, choices, declared ratings and diagnostic paths |
| `choices.lock`, `cold.lock`, `verified.lock`, `terminal.lock` | Stage-specific digests for decisions and release |
| `ranks.json`, `utilities_*.jsonl`, `points.jsonl` | Terminal rankings, policy values and component-level contrasts |
| `estimates.json`, `deletions.json`, `subgroups.json`, `results.lock` | Full estimates, omission of single units, designated subsets and output digests |
| `claims.json`, `exposure.json`, `fixed.json`, `omission.json`, `descriptive.json`, `terminal_errors.json` | Descriptive measures, comparator paths and errors |

Units 0–23 belong to the adaptation set. Units 24–255 belong to the evaluation set. The serialized query index for the second panel skips no integers. Its underlying article column skips 4, as specified in the protocol. Files with suffixes 0–7 partition observations by groups of 32 journals and decisions or utilities by writer block.

## Scope of reconstruction

A separate dry run, `python -B -W error external_rehearsal.py --synthetic`, uses fabricated words, scores, writer proposals and conditions. It exercises both interpreters, all scoring paths and all draws. Its values have no scientific interpretation.

The public commands begin with the numerical features. To repeat the earlier identity and feature reconstruction one would also need the original projection snapshots and column orders. The public archive omits original strings, private envelopes and prior held responses. An independent scalar implementation checked each feature before ranking. Audit hooks enforce stage separation within these programs. The digests alone cannot establish a time of registration, independent custody or representativeness of the original model service.

## Order of the original analysis

The following sequence documents initial creation only. Each step needs the previous receipt digest, except the first. Every step finishes in its own process. Commit the outputs before the next step. Keep the first random assignment. An interrupted step requires investigation before any further work. Never redraw a panel to repair a failed check.

| Operation | Output receipt |
|---|---|
| `--plan` | `methods.lock` |
| `--generate` | `commitments.json` |
| `--rebuild` | `reconstruction.lock` |
| `--support` | `support.lock` |
| `--choose` | `choices.lock` |
| `--cold` | `cold.lock` |
| `--verify` | `verified.lock` |
| `--terminal` | `terminal.lock` |
| `--score` | `results.lock` |

No command in this evaluation is authorized to open the withheld outcomes of the interrupted study.
