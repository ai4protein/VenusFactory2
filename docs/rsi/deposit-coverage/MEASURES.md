# Reconstructing transfer decisions

This experiment uses [one sample](SAMPLE.md) and the
[predeclared analysis](TRANSFER.md). The authoring calls, proposals and
opportunity schedule are shared with the [earlier experiment](../evidence-availability/BUDGET.md).
There are **zero** new calls for Crossref. A second assessment of the same
writing histories does not increase the number of independent histories.

## Which records enter each decision?

1. The [phase controller](deposit_transfer.py) checks the original writing
   schedule, receipts and evaluation code before loading the fitting labels.
   The [input reader](deposit_inputs.py) checks the marked link field with
   two string readers. A match requires the stated application, HTTP or HTTPS
   and a nonempty host without whitespace. No deposited link is opened.
   Stop before support if either class has fewer than 32 articles in the fitting sample.
2. Release the eight numerical article features and the byline band, together
   with the first four flags of each assessment group. Year maps to +1 in
   all rows. Each journal has one anonymous member position, assigned in
   order of first appearance, and two prior name-match indicators. The
   trajectory calculation receives the numerical features and four flags.
   The member position and name matches enter only the uncertainty and
   sensitivity calculations.
3. One process [reconstructs](deposit_paths.py) 180 sets of decisions per
   journal from the original program library. For each combination of
   12 blocks, three histories and five checkpoints it also records predicted
   probabilities for each article and alternatives to each choice. A second
   process computes the same records using the
   [independent interpreter](../evidence-availability/access_recompute.py).
   During each calculation the process can open only its own receipt. Each
   receipt binds the complete numerical paths through SHA-256. Verification
   requires identical encodings for every journal before the reader can
   extract the four later flags.
4. Evaluate the choices at their original times and for the four later
   articles, using the [original definitions and units](../evidence-availability/MEASURES.md).
   The [independent scorer](../evidence-availability/verify_access_score.py)
   can reconstruct every path, action table and cost from numerical data.
   The original service responses and title and byline matching require
   the private archive. The public readback cannot redo that matching.

## How to read a contrast

One row in the comparison table is one of the 37
[paired comparisons](../evidence-availability/COMPARISONS.md). Positive
values favor the proposed improvement. A learning comparison can pass
while loss on the later articles gets worse. The family requires the tests
on both learning gain and later loss, with a separate check on the initial
forecast. The same eligibility conditions and practical margin apply here.

* `estimate` weights the 12 blocks and 143 assessment journals equally.
  `positive_blocks` counts strictly positive block means. The pairs of
  columns ending in `min` and `max` give the range after omitting one
  block or all journals of one Crossref member at a time.
* `fit_free` removes journals with a normalized contributor name in the
  Crossref fitting groups. `neither` additionally removes those with
  an abbreviated match in the earlier development groups. Each has an
  accompanying journal count. These are descriptive estimates.
* `journal` and `member` identify alternative uncertainty calculations
  for the same estimate. In the latter, a member drawn twice contributes
  its entire set of journals twice. A resample can therefore contain a
  different number of journal occurrences. The denominator follows the
  number actually included. The [analysis](deposit_statistics.py) records
  the draws as digests of integer sums and counts, plus the four ordered
  values needed for the two interpolated endpoints. The
  [independent check](verify_deposit_statistics.py) can reproduce the
  draws by direct indexing and verify each rank by counting inequalities.

The two intervals are pointwise. Passing comparisons cannot substitute for
a missing condition in their family. The external criterion requires that
family on both earlier tasks and under both Crossref uncertainty estimates,
with at least 20 distinct members. This design estimates performance on
metadata fields in a bounded relevance sample. It cannot measure full-text
access, the quality of a scientific paper or a biological effect.
