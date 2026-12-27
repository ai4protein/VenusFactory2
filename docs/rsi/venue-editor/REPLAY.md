# Replay the seven-year journal experiment

## Public evidence

Use the repository at the study commit. The registration checks the source files as they were when the experiment ran. Later changes to a dependency can cause the source check to fail. Begin at the repository root with Python 3.12 or newer, NumPy 2.5.5 and the project dependencies. Configure the import path to include both the root and the `src` directory. On a POSIX shell the following opens the study directory.

~~~sh
export PYTHONPATH="$PWD:$PWD/src:$PYTHONPATH"
export OPENBLAS_NUM_THREADS=1
cd docs/rsi/venue-editor
~~~

The Windows PowerShell equivalent is below.

~~~powershell
$env:PYTHONPATH="$PWD;$PWD/src;$env:PYTHONPATH"
$env:OPENBLAS_NUM_THREADS="1"
Set-Location -LiteralPath docs/rsi/venue-editor
~~~

All commands below run offline without provider access. The first three require only the standard library and local study files.

~~~sh
python -B -S check_ledger.py
python -B -S check_transfer.py
python -B -S posthoc_exposure.py
python -B run_editor.py
python -B assess.py
python -B prior_venues.py
python -B posthoc_gates.py
python -B -m unittest discover -s .
~~~

* [check_ledger.py](check_ledger.py) verifies the seal, delivery order, inheritance, paired requests, failures and token attribution. The full replay also reconstructs the numerical feedback and sequence of votes independently via [check_votes.py](check_votes.py).
* [check_transfer.py](check_transfer.py) is a second implementation of the main point estimates. It uses [scalar_editor.py](scalar_editor.py) and the numerical data without NumPy. It does not recompute the bootstrap.
* [run_editor.py](run_editor.py) replays the five generations. The default mode never contacts Codex. Each file under [calls](calls/) is one actual request. When conditions share a request, consult [ledger.json](ledger.json) for the path and condition corresponding to a decision. A filename alone does not identify all assignments.
* [assess.py](assess.py) checks the registration, development support, campaign and all four assessment digests. It refits the statistical controls on the population seen up to each generation, then recomputes the estimates and confidence intervals for both primary panels. It compares all reported fields, allowing absolute differences under 1e−9 for floating-point values.
* [prior_venues.py](prior_venues.py) derives the prespecified earlier-training strata. [posthoc_exposure.py](posthoc_exposure.py) and [posthoc_gates.py](posthoc_gates.py) reproduce the exploratory calculations described in [FOLLOWUP.md](FOLLOWUP.md).

## What the data represent

[development.json](development.json) contains the sufficient statistics for the development decisions. [one-0.json](one-0.json) and [two-0.json](two-0.json) hold the two assessments. [one-1.json](one-1.json) and [two-1.json](two-1.json) hold the descriptor-only outcomes on the same records. In each file, `blocks` gives the number of full 24-paper blocks per journal in the frozen order. For each parent, `statistics` gives block by half-period by stratum by coefficient. The eight half-periods are F1, F2, A1, A2, B1, B2, C1 and C2. The coefficients are the linear and quadratic terms in the [design](DESIGN.md). `quarters` splits the initial feedback into four three-article groups. `parents` supplies the six parent loss means from A1 to C2. Losses and coefficients use integers in billionths. The two assessments use the same order of conditions and path identifiers.

The receipts contain anonymized numerical histories and the model's JSON responses. Article identifiers, heading and title features, per-article outcomes and the trained descriptor parameters remain outside the repository. The public replay starts at the anonymous block statistics. It cannot reconstruct the private article extraction or repeat a stochastic service response.

## Private reproducibility boundary

For an authorized audit with the original data, the historical overlap records and the original projections are also necessary. [enroll.py](enroll.py) defines the year queries and aggregate projection. [screen_venues.py](screen_venues.py) and [crosscheck.py](crosscheck.py) independently check eligibility, and [partition.py](partition.py) binds sorted records to the two training stages and both assessments. The split and receipt digests identify the required originals. [fit_venues.py](fit_venues.py) and [check_panel.py](check_panel.py) independently compute and check the private-to-aggregate transformation. Assessment projections also require the complete, successfully verified campaign. Live queries can change as PubMed revises its index. Repeating a live search cannot establish byte identity with the original census.

No registered study requires a fresh model call for replay. Keep the failed pilot and production decisions unchanged. For the tested environments and regression selection see [VALIDATION.md](VALIDATION.md).
