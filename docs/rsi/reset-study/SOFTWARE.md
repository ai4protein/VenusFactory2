# Validation of the offline revision procedure

The [procedure](RULES.md) is available in the Scientist evidence module only. It neither installs an upgrade nor changes the production policy. The public tests contain synthetic decisions or replay an earlier development archive. They do not retrieve literature, submit model requests, deploy a website or attest to the quality of autonomous proposals.

| Check | Windows, Python 3.14.3 | Linux, Python 3.12.16 |
|---|---:|---:|
| First 180-file regression, before review repairs | 1,162 passed, 4 skipped | 1,164 passed, 2 skipped |
| Subtests in first selection | 587 passed | 587 passed |
| Final 180-file regression | 1,166 passed, 2 skipped | 1,166 passed, 2 skipped |
| Subtests in final selection | 587 passed | 587 passed |
| Study suite including numerical replay, order checks and public decision checks | 45 passed | 45 passed |

The first 42 study checks preceded the end of the census. The final run added three public decision checks and repeated all 45 tests on both platforms. An independent automated audit also reconciled the published year totals, capacity, receipt ordering, Wilson intervals and joint detection counts. It had no access to the private inputs.

The original Windows import path omitted optional ASReview dependencies. All eight tests in that file passed in a separate run using the existing environment. The final Windows selection used that environment and skipped only two Linux-specific tests for queue permissions and the stdio server. Linux exercised both and skipped the two optional ASReview cases. Both platforms emitted the pytest warning for the asyncio setting. Windows also emitted the deprecated test client warning. The selected tests do not cover every browser, hosted service or provider.

## Review findings and regression coverage

The first procedure was archived at `9e788c2`. Independent inspection suggested three classes of defect. Small deterministic inputs reproduced all three despite the initial regression results. Corrections were committed at `67654b9`.

* Changing the action of an otherwise identical ballot was accepted. Feedback now requires the expected rule, replays it and rejects inconsistent recorded decisions.
* A partly overlapping group or the same proposal assigned to two sources was accepted. Each journal must now retain its exact group and position within a batch. Each proposal keeps one source. Historical and scoring keys, journals, source paths and proposals must be disjoint.
* A singleton weight of 10⁻²⁰⁰ incorrectly gave zero effective support when squared. Normalizing the weights by their maximum before calculating effective sample size preserves their ratio. The same synthetic offer changed from refusal to acceptance as expected. The original weights still determine the evidence sums.

The module enforces consistency among supplied identifiers. Their truth, the absence of unrecorded ancestry and the separation of human label sources require an external audit. The [restart preflight](check_receipts.py) checks for orphaned success receipts and partially written inputs after collector termination. It does not open the sealed answers. If the study ever authorizes scoring, verify both input and answer hashes and align every position before using any label.

## Commands and scope

Use the repository root and its `src` on `PYTHONPATH`, NumPy 2.5.5, pytest 9.2.0 and the repository test dependencies. With automatic pytest plugin loading disabled, run `python -B docs/rsi/reset-study/regression.py` from the repository root. In this directory run `python -B -m unittest discover -s .`. The [matched replay](test_updater_replay.py) checks 42 summaries of the historical controls with intact, permuted and absent feedback. The [order check](test_order_study.py) compares 360 order-specific effects plus both sets of 21 averages to an independent implementation. Both implementations start from the same matrix for the order comparison. Generation and usage accounting for the original calls remain in the [seven-year study](../venue-editor/README.md).

At revision `c7079d5`, `python -B pack_controls.py destination.zip` produced a separate numerical replay with 45 hashed inputs and a manifest. A clean extraction passed all 37 checks with NumPy available and without the private history, new census records or assessment files. Its SHA-256 was `baad24806576fd13e9323f4dd77d8097f5876d4bafb7bffce09ef5ac8f8bbf61`. A package created at another revision includes a different revision string. The replay covers only the historical controls, measurement sensitivity and simulations.
