# Verifying the independent article evaluation

## Evidence sequence

The history of this folder and [the evaluation](../journal-generalization/REPRODUCE.md) records the order of the analysis. The public distribution contains the numerical inputs. Reconstructing the article selection from the original records also requires the private indexing projections. The software enforced access restrictions in the working environment. The repository alone cannot establish independent custody or a calendar date for preregistration.

| Step | Commit | Evidence |
|---|---|---|
| Sampling rule | `d12a154` | [Population and exclusions](../journal-generalization/SAMPLE.md) |
| Statistical plan | `48303f4` | [Endpoints, conditions and subsets](../journal-generalization/ANALYSIS.md) |
| Decisions | `a2409d5` | [Frozen choices](../journal-generalization/choices.lock) |
| Separate decision replay | `fe0be05` | [Reproduction record](../journal-generalization/cold.lock) |
| Independent implementation | `091b6d8` | [Agreement on legal actions and decisions](../journal-generalization/verified.lock) |
| Release of terminal observations | `132a647` | [Input record](../journal-generalization/terminal.lock) |
| Outcomes | `82e7050` | [Paired results](../journal-generalization/results.lock) |
| Exploratory decision analysis | `1d82a26` | [Fixed histories and available alternatives](DECISIONS.md) |
| Exploratory analysis of ties | `9bf3323` | [Audit information and pooled questions](RESOLUTION.md) |

The [reconstruction record](../journal-generalization/reconstruction.lock) covers 589,824 feature values, 3,168 accessible queries and 928 terminal queries. The independent ranking calculations used 4,096 distinct commitments. Each of the 53 prespecified comparisons has 232 journal components and 8 writer blocks, giving 98,368 component contrasts. These comparisons share observations.

## Reference digests

| File in `../journal-generalization/` | SHA-256 |
|---|---|
| `choices.lock` | `196900386f59b720d9cd437384dcabb62f7465d1718c0abb0b91a850dc667aa8` |
| `cold.lock` | `3a65a68bdd679921b0b76a2138a38a8b47cf4c727eff1ac4bb8322b2bc6354e8` |
| `verified.lock` | `c28f64812ceb64d5ccb0be45d8b8d0f2ab4e3122b491edc64ae2e55673d89712` |
| `results.lock` | `7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1` |

## Read-only reproduction

Use the [reproduction environment](../journal-generalization/REPRODUCE.md) with LF endings, Python 3.14.3, NumPy 2.5.5 and one thread per numerical library. From `docs/rsi/journal-generalization/`, check the history, verify the evidence chain, reconstruct decisions twice and recompute outcomes. Each command runs in a fresh process.

```text
python -B -E -S -W error origin_audit.py --check
python -B -W error external_flow.py --check 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
python -B -W error external_flow.py --replay-actions 196900386f59b720d9cd437384dcabb62f7465d1718c0abb0b91a850dc667aa8
python -B -W error external_flow.py --replay-reference 3a65a68bdd679921b0b76a2138a38a8b47cf4c727eff1ac4bb8322b2bc6354e8
python -B -W error external_flow.py --repeat 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
```

From `docs/rsi/journal-results/`, recompute the bounds that were specified before scoring, substitute the released values, reconstruct the estimates and compare the derived tables byte for byte.

```text
python -B -W error -m unittest discover -s . -p "test_*.py"
python -B -W error selection_bounds.py --verify c28f64812ceb64d5ccb0be45d8b8d0f2ab4e3122b491edc64ae2e55673d89712
python -B -W error selection_bounds.py --crosscheck 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
python -B -W error external_recount.py --verify 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
python -B -W error evidence_tables.py --verify 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
python -B -W error decision_audit.py --verify 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
python -B -W error audit_resolution.py --verify 7bbb739d5fa191990c1fe1a0c3ab1b02524204ce0013dc45ad4ecd7319186fd1
```

The [bound calculation](selection_bounds.py) checks whether changing two rules can change the observed mix of retrieval methods. It does not assume that every change improves retrieval. The [independent recount](external_recount.py) reconstructs component contrasts and checks the summaries of resampling and deletions. The full resampling calculation runs in `external_flow.py --repeat`. The remaining commands check the main comparisons and the exploratory diagnostics.

These commands read the released evaluation only. No new model request, deployment change or opening of the interrupted study is required.
