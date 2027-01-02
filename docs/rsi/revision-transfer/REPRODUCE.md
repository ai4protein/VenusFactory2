# Reproduce the checks on invented records

These commands run from the repository root with Python 3.12 or later and
NumPy 2. They create a new temporary directory outside the checkout.
They need no account, private study files, network or inference service.
Use a directory with room for the temporary forecast table. The 600-paper
rehearsal alone produces about 160 MiB before its temporary files are
released.

| Command | What it checks |
| --- | --- |
| `python -B docs/rsi/revision-transfer/check_examples.py` | Prepare the dated methods, run the tests and simulate 153 writing slots. |
| `python -B docs/rsi/revision-transfer/check_examples.py --replay 4` | Also compare two independent forecast implementations over 91,800 invented histories. |
| `python -B docs/rsi/revision-transfer/check_pipeline.py --workers 4` | Run a complete experiment with simulated metadata and replies, including early and late gain estimates. |

Choose one to six workers for the two longer checks. Each command starts
a fresh run. The first two check stable numerical outputs against the
[simulation](simulation_followup.json) and [forecast](rehearsal_followup.json)
records. Their fingerprints cover different fixtures. The workflow
command checks that each step accepts the outputs of the preceding one.
It creates new timing records, so its file fingerprints can vary across
runs. The workflow reports counts only. Simulated token totals and
outcomes do not measure real model use or performance.

## Where the methods come from

[prepare.py](prepare.py) assembles 330 public files for the dated study.
The [input list](inherited.json) identifies the files reused from the
[earlier protocol](../revision-alerts/README.md), the assessment
experiment and their dependencies. Changes to the dates, subject names
and identity checks are described in [sampling](SAMPLING.md) and
[allocation](PRIOR.md). The comparison criteria and decision functions
are unchanged. The assembler verifies the inherited sources, applies
the listed calendar substitutions and checks the result byte for byte.
The example runner also compares the complete file list and hashes with
a fixed digest.

To inspect the assembled methods, create an empty directory outside the
checkout and pass its absolute path. Reuse the same path to verify the
copy. The directory contains the methods and the earlier public inputs
needed to load them. It excludes the new study's individual records,
writing receipts and scores.

```bash
python -I -B -S docs/rsi/revision-transfer/prepare.py /absolute/path/to/empty-directory
python -I -B -S docs/rsi/revision-transfer/prepare.py /absolute/path/to/empty-directory --verify
```

## What the workflow exercises

1. The simulated feed includes a failed page request, a repeated version
   and a match to a historical input. The two allocation checks agree
   before the development split is read.
2. The five generations share the first nine drafts and use four histories
   thereafter. The simulated client deliberately returns an invalid formula
   once per generation. The accounting check retains each failed slot.
3. The first interpreter stores the predictions for 600 invented targets.
   The second reconstructs them before the range and observation-count
   checks. Grading begins only after these records refer to the same replay.
4. The summary checks the paired intervals and reconciles the results for
   one to four observations. A separate reader reconstructs the
   [early and late changes](PACE.md) from monthly integer totals. The
   final reading step rejects access to the per-paper simulation cache.

Agreement on invented inputs tests the implementation. It cannot show
whether historical feedback improves a real forecasting decision.
