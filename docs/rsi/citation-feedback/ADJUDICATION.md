# Terminal decision audit

The endpoint concerns selection among retrieval methods for a masked
bibliographic citation. A second decision concerns which selection
algorithm controls the next round. Neither is evidence of an effect
on a protein or of successful experimental intervention.

## What becomes observable

The [action manifest](READOUT.md) binds a common root, the selectors,
24 histories and the indices already visible to those histories.
A second replay removes the terminal matrices from the inputs.
Before the remaining keys are opened, [adjudicate.py](adjudicate.py)
checks its receipt against the action digest and reconstructs the
three-panel observation surface. The terminal manifest also binds
the scoring and verification code. The answers published for B2
must match the commitments from collection and all four B1 indices
shown earlier. The private retrieval mirror is needed only to open
these commitments. All scoring inputs are numerical.

For a release, run `python adjudicate.py --freeze`, commit the lock,
then provide the printed digest to `python adjudicate.py --open DIGEST`.
Commit the opening before running `python adjudicate.py --score`.
The public check is `python adjudicate.py --verify`. It does not write
or repair results. Both scoring commands require NumPy for integer
resampling. The protocol for the 53 contrasts and the full claim
is fixed in [the analysis plan](ANALYSIS.md).

## Reading the files

Each score file contains one writing arm in one block. Its journal
rows retain all five checkpoint scores, each comparison policy, the
two G2 to G3 replacements, effects of omitting costly learning events
and the predicted improvement with and without the specified change.
The numerator for each row uses the same denominator of 2,304,000,000.
Values named for declining, installing or restoring in a score series
are negative regret contributions. An unused action contributes zero.
The two replacement entries prefixed or suffixed by "twice" retain
both orders of replacement in the numerator. Divide each by two.

| File | Contents |
| --- | --- |
| `retrievers.json` | Journal order and held utilities for the fixed retrieval methods and fixed selectors. |
| `decisions.json` | Opportunities, action counts, gains and regret for method choice, common comparison and actual succession. |
| `diagnostics.json` | Sums by writer, history and generation, proposed changes, prediction checks and omissions. |
| `publishers.json` | Extremes after deleting all target journals of one publisher, cluster sizes and missing publisher information. |
| `estimates.json` | Point estimates, replication checks, three resampling intervals per contrast and the joint decision. |
| `independent.json` | Separately reconstructed block totals for all contrasts. |
| `results.lock` | Digest of the terminal manifest, answer opening and all result files. |

## Denominators and checks

A method choice is priced on four queries. A common comparison is
priced on the 24 choices of the selected policy over those four queries.
Counts of repeated decisions describe behavior. Precision is evaluated
over paired author blocks and journal components. Within a ledger the
unit for a utility sum is one millionth of a query score. Its `size`
field gives the number of queries per offer, including repetitions
across decisions. Missing event keys have count zero.

Regret is the best legally available score minus the chosen score.
Harm is a loss relative to the incumbent. A retained incumbent can have
regret without harm. Tied optima remain visible. A costly event reaches
the prespecified 0.005 mean reciprocal rank threshold. Some submissions
produce no new offer. The active version then contributes its full score
to the path and the round is excluded from the opportunity count. Each
change in the path total must equal the sum of the gains over that round's
incumbents, including zero gain on those forced retentions.

An [independent implementation](crosscheck.py) takes numerical feature
matrices, answer indices, fitted coefficients, programs and recorded
choices. It reconstructs retrieval ranks, verifies approval and version
transitions, prices the recorded choices and reconstructs all 53 totals
in each author block. The check is conditional on the fitted coefficients
and recorded method choices. Reproducibility of those choices is assessed
by the separate observation replay. Neither verification procedure provides
another sample or a second author model.
