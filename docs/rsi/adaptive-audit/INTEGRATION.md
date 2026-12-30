# Reproducing the end-to-end software check

From this directory run `python -B exercise_pipeline.py --exercise ../../../../synthetic-audit22-demo` with Python 3.14.3 and NumPy 2.5.5. Use a new output directory outside the working tree whose name starts with `synthetic-audit22-`. The parent must already exist. The [exercise](exercise_pipeline.py) starts a separate copy of the code and input specifications. It constructs an artificial roster, numerical questions and test client receipts, with a distinct marker in the copy. Neither the source projection nor a service account is required. No request is sent to a language model.

The fixture comprises 136 simulated journal components with 36 records each. It reserves eight components for fitting, four waves of eight for feedback and 96 for testing. The first stage constructs and independently rebuilds the seven sets. Twenty further stages open the teaching sets, plan and simulate the writing schedule, check the receipts, generate and replay the decisions, exchange the three components in fixed combinations, open the held questions and reproduce the tables. The logs are numbered 00 to 20. The [decision replay](REPLAY.md) compares the batched and scalar algorithms for 898,560 primary and 691,200 [component decisions](MECHANISMS.md). The [analysis](ANALYSIS.md) checks 39,168 writer-by-journal differences, 5,100,000 resampled estimates and 3,672 omission estimates. These counts describe software checks on artificial data.

Of the 156 simulated submissions, 135 satisfy the grammar. Fourteen have invalid expressions and seven fail response validation. The simulated token fields serve only to check accounting. The first packaging trials stopped on a missing imported module and a missing parent of the synthetic input directory. A separate test-discovery attempt selected a different study’s module of the same name. Limiting the module search path to the import that needed it restored discovery. No corresponding real request was made.

## Stability of the outputs

Two completed executions of the extended exercise agreed on assignments, numerical commitments, submitted programs, individual response projections, aggregate usage, all 19 primary output files and all five component tables. The 104 batch events differed only in their UTC timestamps. Manifests binding those timestamps consequently differ across runs. Serialize the `files` field of each artificial manifest with sorted keys, compact separators and no final newline to reproduce the first two SHA-256 checks.

| Object | SHA-256 |
|---|---|
| File map in effects.lock | `56a576c3b3affd74ccc76d4ca662e6844e58045e72d843c572f2e4f64b55cbc6` |
| File map in mechanisms.lock | `1f79bc8542ffb2770dc73eb741b562a93a10ce6105399c854eb0275aa3064e43` |
| comparisons.csv | `3b30bd6edd74712b2affe4fbffc080563fb15460079c3c5f49d248ce8f2550d5` |
| Joint reconstruction of primary and component decisions | `7000a5c98d61c0faed52ee736f02afe9658b0528442528a811fe831b8931ab44` |

The earlier, smaller exercise and its different output hashes remain in the [previous instructions](https://github.com/ai4protein/VenusFactory2/blob/ba4063ab328aeb0a07d6ffe037f2818a2176b18b/docs/rsi/adaptive-audit/INTEGRATION.md). Reproduction of either exercise establishes agreement on artificial inputs.

## Verification using only shareable inputs

In the exercise output, enter `fixture/docs/rsi/adaptive-audit`. Use the SHA-256 of that run's `mechanisms.lock` as the second argument.

```sh
python -B verify_release.py --fixture "$(python -c 'from pathlib import Path; from hashlib import sha256; print(sha256(Path("mechanisms.lock").read_bytes()).hexdigest())')"
```

The [driver](verify_release.py) starts six fresh processes to reconstruct the writer archive, replay decisions from the accessible observations twice, authenticate the primary tables, repeat all primary analyses and recompute the component tables. It changes no result files. The two [decision replays](public_replay.py) cannot read recorded action arrays or held answers. An isolated copy without the adjacent source and private receipt folders completed all six processes. In early testing two diagnostic commands shared a log name and the second was stopped before execution. A test of the wrapper inspected the script name in place of its flag. Both checks were corrected before the complete execution.

For an actual release use `--study` and a digest obtained from the identified release. The fixture marker and study flags are mutually exclusive. Neither mode makes a new model call. An in-place digest computed from the same directory checks internal consistency. A separately recorded publication digest is needed to check the identity of a particular release.
