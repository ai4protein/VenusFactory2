# Two-period decisions in Scientist

This research module evaluates a decision to try a change and a second decision to continue after an audit. Its only inputs are historical ranking scores, model responses to numeric prompts and bibliographic metadata. It is isolated from serving and deployment.

* [Protocol](PROTOCOL.md) and [source definitions](sources.md)
* [Prespecified sensitivity checks and feedback qualification](sensitivity.md)
* [Results](results.md), [validation](validation.md) and [scope of manuscript claims](claims.md)

## Offline reproduction

Use Python 3.12 or a later compatible interpreter at the repository root. These commands use only the standard library, without a model or network connection.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.replay_trial_learning --workers 4
```

Run a specific check with one of these commands.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.run_trial_learning
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_trial_learning
python -E -X utf8 -B -S -m scripts.evidence_lab.check_trial_ledger
python -E -X utf8 -B -S -m scripts.evidence_lab.check_trial_learning
python -E -X utf8 -B -S -m scripts.evidence_lab.check_trial_intervals
```

[dispatch.json](dispatch.json) fixes prompt dependencies, historical partitions and call opportunities. The [calls](calls) directory contains individual receipts including prompts and raw model replies. [locked.json](locked.json) identifies the receipts used for [decisions.json](decisions.json). [analysis.json](analysis.json) identifies the source and analysis inputs. [inventory.json](inventory.json) records the external cohort. [panel.json](panel.json) provides the sixteen integer retrieval scores per review and pool. [results.json](results.json) stores the two loss panels, summaries, action counts and eight comparisons. [diagnostics.json](diagnostics.json) records attribution, proposed policies, search behavior and sensitivity to the supplier bank. [evaluation.json](evaluation.json) binds the development and evaluation files. File digests normalize CRLF to LF.

## Independent source reconstruction

Raw titles and citation links stay outside the repository. The original run used a sibling folder `../trial-validation`, with the 2004 exclusion file `04.qrels.txt`, the two numbered search pages, `cohort.json` and `refs` pages. The [2005 source notes](../withdrawal-study/sources.md) and [historical exclusions](../decision-memory/exclusions.md) describe the earlier inventories. The cache uses these shared sibling directories to remove earlier documents. With the original local sources in place use

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.check_trial_source ../trial-validation
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_trial_learning --verify-source ../trial-validation
```

Only `fetch_trial_titles --fetch` solicits new metadata. A fresh acquisition in a separate cache may differ as the index changes. Check the source and assignment digests before interpreting a reconstruction. No command for offline scoring issues new model calls. A different set of model requests requires a new, empty study directory and a separate protocol. Never replace a historical failure.
