# Why did four observations become less helpful?

The root mean squared change in forecast probability rose from 4.73
percentage points in the first draft to 5.19 in the fifth. **The
largest change was in how these adjustments lined up with the errors in
the starting forecasts.** The largest loss of benefit occurred between
the first and second drafts.

This is a post hoc analysis of [one retrospective assessment](../RESULTS.md).
It uses the same 230 eLife manuscripts and 12 writing blocks. We knew the
five generation averages when we chose the [decomposition](METHOD.md).
The outcome is a change in editorial wording. No new manuscripts, model
calls or decisions enter this comparison.

## How the forecasts moved

For each manuscript, the draft predicted a change in the editor's
strength-of-evidence term. It then adjusted its probability using four
earlier observations. The starting loss is the mean squared error of the
first probability. Gain is the reduction in that loss after adjustment.

Alignment measures whether large movements tended to point towards the
outcome on cases with large initial errors. It is the cosine between the
vectors of signed errors and probability changes. Zero means their inner
product is zero. The last column evaluates the midpoint of the two
probabilities on the same manuscripts.

| Draft | Starting loss | RMS change | Alignment | Gain | Midpoint gain |
| --- | ---: | ---: | ---: | ---: | ---: |
| G1 | 0.221967 | 0.047301 | 0.081905 | 0.001413 | 0.001266 |
| G2 | 0.212734 | 0.051976 | -0.013697 | -0.003358 | -0.001004 |
| G3 | 0.210198 | 0.042799 | -0.049814 | -0.003787 | -0.001435 |
| G4 | 0.210420 | 0.046615 | -0.048021 | -0.004227 | -0.001570 |
| G5 | 0.210961 | 0.051925 | -0.065976 | -0.005843 | -0.002248 |

At G5, moving halfway reduced the estimated excess loss from 0.005843
to 0.002248. The interval for the midpoint gain was −0.005781 to 0.001216.
Even the sign of the G5 alignment was uncertain (−0.205465 to 0.081468).
A smaller adjustment could reduce the penalty for movement while leaving
a poor direction unchanged. This comparison cannot establish that a
particular step size would improve new forecasts.

## Where the gain changed

The gain equals twice the product of starting root mean squared error,
RMS change and alignment, minus the squared RMS change. We substituted
these three quantities one at a time and averaged over all six orders.
The last three columns add to the gain difference up to rounding.
Positive values favor the first named draft. Unqualified G2–G5 refer to
correctly paired feedback. Control comparisons use G5 on both paths.

| Contrast | Gain difference | Starting error | Size | Alignment |
| --- | ---: | ---: | ---: | ---: |
| G2 − G1 | -0.004771 | -0.000033 | -0.000315 | -0.004424 |
| G3 − G2 | -0.000428 | 0.000008 | 0.001138 | -0.001574 |
| G4 − G3 | -0.000440 | -0.000001 | -0.000512 | 0.000074 |
| G5 − G4 | -0.001616 | -0.000003 | -0.000801 | -0.000812 |
| G5 − G1 | -0.007256 | -0.000008 | -0.000423 | -0.006825 |
| G5 − G3 | -0.002056 | -0.000005 | -0.001349 | -0.000703 |
| G5 − displaced | -0.007979 | -0.000030 | -0.001450 | -0.006500 |
| G5 − withheld | -0.006301 | 0.000005 | -0.000824 | -0.005483 |
| G5 − exchanged | -0.000261 | -0.000007 | -0.000437 | 0.000184 |

- **Across all five drafts**, the alignment contribution was −0.006825
  (95% interval −0.010216 to −0.003179). Its interval remained below zero
  when drawing runs of three consecutive months (−0.009862 to −0.003226).
  The size contribution was −0.000423 (−0.001722 to 0.000395).
- **At the first revision**, the gain fell by 0.004771. The alignment
  contribution was −0.004424 (−0.006054 to −0.002745). G3 had the smallest
  movements and the lowest [adjusted loss](../scores.csv) on this path.
- **From G3 to G5**, the size contribution was −0.001349 (−0.003094 to
  −0.000048). The alignment contribution was −0.000703 (−0.003317 to
  0.002079). The interval for the total change in gain included zero
  (−0.004767 to 0.000711). The data do not locate a turning point at G3.

Correctly paired feedback yielded a lower starting loss at G5 than either
displacing the reports or withholding them. Its gain from the four
observations was smaller than in both controls. Exchanging the order of
the last two reports changed the estimated gain by little. The interval
for paired minus exchanged was −0.002027 to 0.001230.

A second comparison holds the four earlier papers fixed and replaces
their outcomes with [averages over the 16 possible patterns](../FEEDBACK.md).
From G1 to G5 the alignment contribution to the change in the advantage
of observing the actual outcomes was −0.003706 with position weights
(−0.005363 to −0.002084) and −0.002451 with equal weights (−0.004056 to
−0.000860). These are alternative descriptions of the same forecasts.
The arithmetic cannot identify a particular code change as the cause.

## Advice and control at G5

The reviewer could keep, install or restore a version. J scores advice
on identical options. E scores the version left in charge after successive
choices. The table measures the effect on forecasts, so a different
action that selected the same probability contributes no movement.
The break-even column gives the alignment needed to offset the cost of
the observed movement.

| Reference → alternative | RMS change | Alignment | Break-even | Gain | 95% interval |
| --- | ---: | ---: | ---: | ---: | --- |
| prefix → J | 0.091477 | 0.222303 | 0.094425 | 0.011333 | [0.001493, 0.022503] |
| M → J | 0.106811 | 0.140733 | 0.112292 | 0.002890 | [-0.014506, 0.021022] |
| H → J | 0.100771 | 0.126989 | 0.106153 | 0.001993 | [-0.013763, 0.018470] |
| D → E | 0.080615 | 0.032465 | 0.086567 | -0.004062 | [-0.012743, 0.006056] |
| F → E | 0.031586 | 0.005540 | 0.033668 | -0.000834 | [-0.003105, 0.001272] |
| N → E | 0.030177 | 0.025291 | 0.032120 | -0.000194 | [-0.002684, 0.002344] |

The G5 reviewer outperformed the rule that selected the lowest earlier
loss (prefix). On the same menu its improvement over the G1 reviewer
was less certain (0.006314, −0.010102 to 0.022689). Setting credit to
zero (M) or retaining the G1 update (H) changed forecasts substantially.
Neither comparison established a benefit of the revised credit update.

When control could pass between programs, the measured alignment fell
below break-even against using the latest adjusted draft directly (D),
retaining the first reviewer (F) or setting the acting reviewer's credit
to zero (N). Each gain interval included zero. See [mistakes and missed
gains](../DECISIONS.md) for the corresponding actions.

## Reproduce the calculations

From the repository root, run the first command with Python 3.10 or newer.
The second requires NumPy and recomputes both sets of 50,000 draws.

```bash
python -I -B -S docs/rsi/assessment-changes/corrections/check.py
python -I -B docs/rsi/assessment-changes/corrections/check.py --resample
```

The [reader](check.py) checks the [recorded digests](sources.json), rebuilds
the [levels](levels.csv) and [differences](differences.csv), and matches
33 points and intervals to the earlier release. It combines the original
[monthly losses](../cells.csv) and [outcome averages](../response_cells.csv)
with 35,640 [squared movement sums](moves.csv). These are integer sums in
millionths, with one row per month and writing history. The last month
contains one paper. The [disclosure limits](../README.md) still apply.

The [interval table](uncertainty.csv) gives pointwise 95% intervals
from paired draws of writing blocks and months, followed by draws using
runs of three months. Of 1,548 rows, 96 omit both endpoints. In those
rows at least one draw had no movement in a required comparison. Alignment
was undefined. The `undefined` column counts these draws. All gains remain
available. The original [decision criteria](../HYPOTHESES.md) and
97.5% order intervals remain unchanged.

An archive holder can add `--archive` followed by the absolute path to the
directory containing `chronology.local`, `predictions.local` and
`response.local` outside the repository. This checks the three digests
and reconstructs movements from the recorded probabilities. It requires
no article text or terminal outcome file. Public tables alone cannot
establish how the original probabilities were generated.
