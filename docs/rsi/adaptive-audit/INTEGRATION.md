# Reproducing the end-to-end software check

From this directory run `python -B exercise_pipeline.py --exercise ../../../../synthetic-audit22-demo` with Python 3.14.3 and NumPy 2.5.5. Use a new output directory outside the working tree whose name starts with `synthetic-audit22-`. The parent must already exist. The [exercise](exercise_pipeline.py) starts a separate copy of the code and input specifications. It constructs an artificial roster, numerical questions and test client receipts, with a distinct marker in the copy. Neither the source projection nor a service account is required. No request is sent to a language model.

The fixture comprises 136 simulated journal components with 36 records each. It reserves eight components for fitting, four waves of eight for feedback and 96 for testing. The first stage constructs and independently rebuilds the seven sets. The remaining stages release the teaching sets, simulate the writing schedule, check receipts and replay the decisions. They exchange three components in all fixed combinations and calculate [decision limits](SUPPORT_LIMITS.md) before opening the held questions. After scoring they reproduce the tables and reconstruct the [error transitions](ERROR_TRANSITIONS.md). Logs are numbered 00 to 27. The final log contains a [standalone check](table_review.py) of the 54 paired summaries. The [decision replay](REPLAY.md) compares the batched and scalar algorithms for 898,560 primary and 691,200 [component decisions](MECHANISMS.md). The [analysis](ANALYSIS.md) checks 39,168 writer-by-journal differences, 5,100,000 resampled estimates and 3,672 omission estimates. These counts describe software checks on artificial data.

Of the 156 simulated submissions, 135 satisfy the grammar. Fourteen have invalid expressions and seven fail response validation. The simulated token fields serve only to check accounting. The first packaging trials stopped on a missing imported module and a missing parent of the synthetic input directory. A separate test-discovery attempt selected a different study’s module of the same name. Limiting the module search path to the import that needed it restored discovery. No corresponding real request was made.

## Capacity check

The same driver accepts `--stress ../../../../synthetic-audit22-large` in place of `--exercise ../../../../synthetic-audit22-demo`. This alternative creates 504 artificial journal components with 24 records each. It reserves 24 components for fitting, four waves of 24 for feedback and 384 for testing. With this shorter format, seven candidate audit questions and five delayed questions share the first set of titles. The last twelve questions use a disjoint set. The 156 writing opportunities stay fixed. The estimates from this artificial population have no scientific interpretation.

For either exercise the [descriptive change intervals](STEP_CHANGES.md) can be checked in the output folder `fixture/docs/rsi/adaptive-audit` after stage 27. Use the SHA-256 of the generated `effects.lock` for `$EFFECTS`. Run `python -B step_intervals.py --write "$EFFECTS"` once in a new exercise, then `python -B step_intervals.py --check "$EFFECTS"`. The first command creates the table and refuses to replace it. The second repeats the calculation without writing.

## Stability of the smaller exercise

Two executions agreed on assignments, numerical commitments, submitted programs, individual response projections, aggregate usage, all 19 primary output files and all five component tables. A third run from a clean Git copy and a fourth with the additional stages both reproduced the four checks below. Between the first two executions the 104 batch events differed only in their UTC timestamps. Each replay binds the decision records to a verification manifest that includes the batch times. Compare the batched and scalar replay digests within a run. Across runs, use the following SHA-256 checks. The last row covers the primary verification values, the dimensions, the order of the component combinations and the hash of every block of component decisions.

| Object | SHA-256 |
|---|---|
| File map in effects.lock | `56a576c3b3affd74ccc76d4ca662e6844e58045e72d843c572f2e4f64b55cbc6` |
| File map in mechanisms.lock | `1f79bc8542ffb2770dc73eb741b562a93a10ce6105399c854eb0275aa3064e43` |
| comparisons.csv | `3b30bd6edd74712b2affe4fbffc080563fb15460079c3c5f49d248ce8f2550d5` |
| Primary and component decisions, excluding run metadata | `b50672f5576ca16cf8cb3bb32bfe4b91b6056e77b71bda7ba3dcc724dfd27f80` |

Run this check in the exercise output directory `fixture/docs/rsi/adaptive-audit`. It reads only artificial records.

```python
from pathlib import Path
from hashlib import sha256
import base64
import json

def numerical_signature(root):
    def read(name):
        return json.loads((root / name).read_bytes())
    def digest(value):
        return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    parts = []
    for block in range(12):
        row = read(f'mix_{block:02d}.json')
        raw = base64.b64decode(row['actions'], validate=True)
        assert row['block'] == block and row['sha256'] == sha256(raw).hexdigest()
        parts.append({k: row[k] for k in ('block','shape','order','sha256')})
    return [digest(read(name)['files']) for name in ('effects.lock','mechanisms.lock')] + [
        sha256((root / 'comparisons.csv').read_bytes()).hexdigest(),
        digest([read('verified.lock')['confirm'], parts])]

print(*numerical_signature(Path.cwd()), sep="\n")
```

One of the first two runs had a joint replay digest starting with `7000a5c9`, the other with `451afc45`. Both yielded the four values in the table.

The earlier, smaller exercise and its different output hashes remain in the [previous instructions](https://github.com/ai4protein/VenusFactory2/blob/ba4063ab328aeb0a07d6ffe037f2818a2176b18b/docs/rsi/adaptive-audit/INTEGRATION.md). Reproduction of either exercise establishes agreement on artificial inputs.

## Verification using only shareable inputs

In the exercise output, enter `fixture/docs/rsi/adaptive-audit`. Use the SHA-256 of that run's `mechanisms.lock` as the second argument.

```sh
python -B verify_release.py --fixture "$(python -c 'from pathlib import Path; from hashlib import sha256; print(sha256(Path("mechanisms.lock").read_bytes()).hexdigest())')"
```

The [driver](verify_release.py) starts six fresh processes to reconstruct the writer archive, replay decisions from the accessible observations twice, authenticate the primary tables, repeat all primary analyses and recompute the component tables. It changes no result files. The two [decision replays](public_replay.py) cannot read recorded action arrays or held answers. An isolated copy without the adjacent source and private receipt folders completed all six processes. In early testing two diagnostic commands shared a log name and the second was stopped before execution. A test of the wrapper inspected the script name in place of its flag. Both checks were corrected before the complete execution.

For an actual release use `--study` and a digest obtained from the identified release. The fixture marker and study flags are mutually exclusive. Neither mode makes a new model call. An in-place digest computed from the same directory checks internal consistency. A separately recorded publication digest is needed to check the identity of a particular release.
