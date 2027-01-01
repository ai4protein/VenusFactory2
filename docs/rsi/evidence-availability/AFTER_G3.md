# Why did performance change after G3?

The [two assessments](RESULTS.md) followed different paths. The supplement
draft lost accuracy from G3 to G4 and recovered part of the loss at G5.
The full-text draft improved from G3 to G4, then gave up much of that gain.
The procedure that chose which drafts to use improved on full text at both
steps. All comparisons below use the same articles and paired feedback.
The [other writing histories](means.csv) remain separate.

## A larger benefit from four observations can reflect a worse start

For supplements, the benefit from the four lookups rose by 0.006617
between G3 and G4. The loss before looking at any records rose by 0.009988.
After adjustment, loss was still 0.003371 higher than at G3. The
[95% interval](comparisons.csv) for the change in benefit was
[−0.005238, 0.018156]. For this comparison, a larger observed reduction
in loss coexisted with a less accurate final probability.

For full text, the G4 adjustment helped. Conditional loss fell by 0.014305
[0.008629, 0.021494] relative to G3. The G5 draft then increased loss by
0.009867 [0.005917, 0.014253] relative to G4. Here the intervals describe
the size of the decrease and the increase, respectively. The
[comparison file](comparisons.csv) orients both contrasts toward lower loss.

## Exchanging functions at the same observations

We [exchanged parts](PARTS.md) between the two programs in each comparison.
For D, the two parts are the initial probability formula and the adjustment
after the lookups. For J, the two parts are the scores for installing and
returning and the credit update. The first two contributions in each set
sum to the gain, apart from rounding. Positive values indicate lower loss
under the later program. Each contribution averages the two orders of
replacement. The interaction is already included.

| Flag | Edit | Initial | Adjustment | D gain | Choice scores | Credit | J gain |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | G3 to G4 | −0.000868 | −0.002503 | −0.003371 | +0.000117 | −0.000312 | −0.000196 |
| Supplements | G4 to G5 | −0.001483 | +0.003772 | +0.002290 | −0.000236 | +0.000213 | −0.000023 |
| Supplements | G3 to G5 | −0.001480 | +0.000399 | −0.001081 | −0.000276 | +0.000057 | −0.000219 |
| Full text | G3 to G4 | +0.006075 | +0.008230 | +0.014305 | +0.002040 | −0.000100 | +0.001940 |
| Full text | G4 to G5 | −0.001076 | −0.008791 | −0.009867 | −0.002487 | +0.000407 | −0.002080 |
| Full text | G3 to G5 | +0.006651 | −0.002213 | +0.004438 | −0.001138 | +0.000998 | −0.000140 |

The full-text loss of 0.009867 from G4 to G5 included 0.008791 from the
adjustment and 0.001076 from the initial formula. At the same step the
new choice scores increased loss by 0.002487 on common options. The credit
update offset 0.000407 of that increase. The [function table](function_changes.csv)
includes the interactions, all adjacent generations and all three writing
conditions. The decomposition concerns the expressions actually submitted.
It cannot identify what a writer would have produced after seeing different
examples.

## The lifetime of a proposal

Each row compares two sequences that differ in whether the new offer was
available. There are 984 combinations of journal and writing block for
supplements and 1,596 for full text. An installed draft either stayed in
use or was rolled back. Declining a draft could still change which earlier
version was used at the end. Gain columns divide each category's summed
contribution by the **whole row** count. They add to the reduction in
terminal loss E. G5 arrived at the final decision, leaving no later
opportunity to roll it back.

| Outcome | New | Retained | Rolled back | Declined, same end | Declined, changed end | Absent | Retained gain | Rollback gain | Changed end gain |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | G4 | 133 | 107 | 726 | 18 | 0 | −0.000354 | −0.000023 | +0.000206 |
| Supplements | G5 | 314 | 0 | 670 | 0 | 0 | −0.001219 | 0.000000 | 0.000000 |
| Full text | G4 | 497 | 47 | 1029 | 23 | 0 | +0.005504 | +0.000046 | +0.000087 |
| Full text | G5 | 304 | 0 | 1291 | 1 | 0 | +0.000884 | 0.000000 | +0.000012 |

* For supplements the procedure retained G5 in 314 of 984 comparisons.
  The terminal loss fell in 128 and rose in 186. The other 670 ended
  with the same version. Adding that last offer increased mean loss
  by 0.001219.
* For full text the procedure retained G5 in 304 of 1,596 comparisons.
  Loss fell in 190 and rose in 114. One other comparison changed its
  final version despite declining G5. Mean loss fell by 0.000895,
  even though the standalone G5 draft had become less accurate.
  Retaining G4 had contributed 0.005504 to the earlier reduction.

These counts use any strictly positive or negative change between sequences.
The [decision counts](DECISIONS.md) compare one action with keeping on the
same step and use a 0.001 threshold. The [offer table](offer_changes.csv)
gives both the conditional mean and each category's contribution to E.

The [third feedback wave](OPPORTUNITIES.md), used before G4, had 56
positive flags among 160 articles (35.0%). The other waves ranged from
60.0% to 71.25%. The order of the waves was fixed. Their composition,
the previous program and the amount of earlier experience changed together.
These comparisons localize changes in the forecasts and actions, but cannot
establish the cause of a particular edit or a general breakpoint at G3.
