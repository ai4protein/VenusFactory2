# Independent checks on the released numerical observations

Use the SHA-256 of `transfer.lock` from the verified source revision. Run these commands in this directory. They neither call a model nor retrieve papers.

```sh
python -B -S readback.py score TRANSFER_SHA256
python -B interval_check.py score TRANSFER_SHA256
```

## Evidence checked

The first command uses only the Python standard library. [Its decoder](independent_paths.py) parses the compact records, recovers the assignments, recomputes the 12-option ranks from the integer covariates and checks the queries, observed audit ranks, delayed donor and delayed ranks of every recorded choice. It checks that an offer differs from the active program before installation, that the predecessor exists before restoration, and that the next decision is made by the controller in charge. It also checks the six cyclic orders and the invariance of the unrotated succession record.

The [table reconstruction](independent_tables.py) compares integer totals at every placement. It checks actual decisions against both the mean journal utility and each journal separately. All 34 signed contrasts are implemented a second time by direct subtraction. Verify all 133,824 signed cells, 1,512 trajectory rows and 102 sensitivity comparisons. Reaching zero or leaving it counts as a change of sign. The calculation checks the full means, topic means, estimates after omissions, direction criteria and family conclusions.

The second command requires NumPy. [Independent resampling](interval_check.py) uses the same five specified random streams. It samples the paired cells directly with replacement, sums integers and sorts the 50,000 totals for each target. It checks all 510 bounds across 34 comparisons, five sources of variation and three order statistics. The primary calculation instead uses counts of repeated indices and partitions the resulting distributions at the required positions.

## Limits

The independent checks describe different algorithms on the same records. They do not add data. Given a chosen query and action, they test its evidence and consequences. Recomputing how a controller chose those actions, its update functions and memory is the job of the separate [scalar decision replay](POLICY.md). Publication of numerical tables permits replay of these computations, without independently validating the content of every original citation. The optional simulation mode of the checks requires a marked synthetic directory. It cannot replace the real archive.
