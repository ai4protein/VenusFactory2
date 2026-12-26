# Selection support in the direct review study

This independent descriptive check leaves the [primary protocol](../PROTOCOL.md) unchanged.
Run from the repository root with Python 3.10 or later.

```sh
python -E -B -S docs/rsi/direct-review/audit/selection_support.py
```

The script writes JSON to standard output. Its only inputs are local development
receipts in `../calls/`, `../decisions.json`, `../development.json` and
`../delivery_fits.json`, relative to this directory. It makes no model requests
and uses no external evaluation data. It takes the frozen fits as given.

## Opportunity to learn

Of 75 distinct requests, 21 timed out, including six shared failures.
They affected 30 of 120 assigned slots. The 54 successful requests account
for 984,424 known tokens. Timeout usage is unknown. Logical totals count
shared requests repeatedly. The late delivery comparison covers G3 to G5.

All 12 delivered G2 to G5 proposals in the learning arm were judged by the
same parameters as that path's G1 supervisor. The terminal sign rule flagged
three refusals, one acceptance and one withdrawal. An error at Gg can first
inform a proposal at Gg+1. Only after adoption can a changed supervisor judge
another proposal, at Gg+2 or later. None of these five errors completed that
sequence in development. The JSON traces this sequence for the learning arm.
A terminal error can coexist with a costly trial. Counts alone cannot establish
that feedback caused a change or that a change improved performance.

## A necessary condition for a positive lower limit

For one contrast let `d_i` be each path's mean paired saving and `m` their
mean over six paths. The [estimator](../../../../scripts/evidence_lab/score_trial_learning.py)
combines the two marginal standard errors in quadrature. Thus
`SE² ≥ variance(d_i)/6 = (sum(d_i²) − 6m²)/30` with sample variance.
Identical fitted rules on a path give identical losses on its common cases.
If at most `k` paths differ, Cauchy–Schwarz gives `sum(d_i²) ≥ 36m²/k`.
For positive `m` and `0 < k < 6`, this implies

```text
m / SE ≤ sqrt(5k / (6 − k)).
```

Even five changed paths give at most 5, below the [prespecified multiplier](../../../../scripts/evidence_lab/direct_statistics.py)
of 6.13836972712. All six paths must contribute nonzero means for a positive
lower limit. This is necessary and insufficient. For zero changed paths the
contrast is identically zero. With six, this argument supplies no finite bound.
The JSON uses null for either case and distinguishes them by status.

In the original fits, G5 versus G1 differs on two paths for ranking and
three for supervision. G5 versus G3 differs only on path 2 in both layers.
With [synchronized withholding](../DELIVERY.md), neither layer differs from
G3 at G5. The script compares checkpoint pairs, including descriptive ones.
Different parameter vectors can still agree on every action. These bounds
do not estimate external effects or replace the planned comparisons.
