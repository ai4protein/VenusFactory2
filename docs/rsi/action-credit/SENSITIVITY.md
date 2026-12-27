# Sensitivity of historical action costs to phase assignment

## Plan specified before the calculation

This exploratory analysis uses only the historical development matrix from
`reset-study/precision.archival()`. The original-order costs for the original
judge were known before this check. Keep all 235 valid offers and 60 groups
of six journals. Retain the nine earlier failures outside the cross. Give
each of the 14,100 combinations equal weight, matching the descriptive audit.
This differs from the source-balanced means used to compare model submissions.
Do not inspect model calls, new samples or evaluation results.

For each group assign two journals to A, two of the four remaining journals
to B and the remainder to C. Use the same positions across all groups.
The 90 assignments ignore order within a pair. Compare all three starting
judges in the [development protocol](PROTOCOL.md) without any update.
Let a, b, c be signed pair sums and s, t the absolute pair differences in
A, B. The original judge enters at a > 0 and continues at a+b > 0. The
cautious judge enters at 2a > s and continues at 2b > t. The permissive
judge enters at 2a+s > 0 and continues at b > 0. All ties take the
nonpositive branch.

* For refusals, compare a positive C with the value of forcing entry while
  keeping that judge's continuation decision unchanged. The latter is
  positive exactly when `b + c * I(continue) > 0`. Report the rate of
  disagreement and both directions.
* With q = b + max(c, 0), split hindsight regret into missed entry on R
  (positive q), harmful entry on W or A (negative q), premature withdrawal
  on W (positive c), and harmful continuation on A (negative c). Use
  absolute costs and divide by total hindsight regret over all actions.
  Also report the combined entry and continuation shares. Report the sum
  of positive forced-entry values on refusals relative to total regret
  separately. It is a subset of missed entry, not an additional cost.
* On withdrawals, count C < 0 (protection relative to continuing), C = 0
  (tie) and C > 0 (missed benefit). Separately count B < 0, its overlap with
  C < 0, and protection conditional on B < 0. Report B < 0 and C = 0 as
  well. A protected withdrawal can leave an overall loss against refusal.

For each judge and rate report the original assignment and the minimum,
median and maximum across all 90 assignments. For sensitivity remove one
entire proposing source at a time (12 deletions) and one entire six-journal
group at a time (60 deletions), keeping all positions intact. For each axis
report the envelope of the deleted rates over assignments and the maximum
absolute change from the corresponding full assignment. A denominator of
zero yields a missing rate, never zero. Keep the denominators and component
totals by assignment. These are repeated measurements of the same archive.
Do not use them as independent replications, infer performance on new
decisions or select an ordering for generation.

## Results on the historical development archive

The terminal sign and the value of forcing a refused trial often point in
different directions. In the original order the reference refused 6,920
offers. On 1,825 of them C was positive but a forced trial would have
returned at most zero. On 1,407 C was nonpositive but a forced trial
would have earned a positive return. Their sum gives 3,232 disagreements
(46.71%). Under every starting rule and assignment at least one third of
refusals had this disagreement before deletion of individual clusters.

All percentages in the following table give the original order and the
minimum, median and maximum over 90 assignments, including the original.
The final two columns give the largest absolute changes in percentage points
after dropping one proposing source or one group, relative to the full
calculation for the **same** assignment.

| Judge | Rate | Original | Minimum | Median | Maximum | Drop source | Drop group |
|---|---|---:|---:|---:|---:|---:|---:|
| Original | Disagreement among R | 46.71 | 42.11 | 45.55 | 49.76 | 1.16 | 1.12 |
| Cautious | Disagreement among R | 41.44 | 37.62 | 41.28 | 45.73 | 0.99 | 0.94 |
| Permissive | Disagreement among R | 40.30 | 33.84 | 37.86 | 43.12 | 1.39 | 1.43 |
| Original | Missed entry share | 58.88 | 45.52 | 54.97 | 67.01 | 2.77 | 3.15 |
| Cautious | Missed entry share | 64.19 | 52.13 | 61.36 | 75.07 | 2.72 | 2.73 |
| Permissive | Missed entry share | 50.09 | 36.06 | 44.62 | 59.81 | 2.31 | 4.01 |
| Original | Harmful entry share | 14.56 | 10.42 | 17.26 | 24.59 | 2.03 | 4.09 |
| Cautious | Harmful entry share | 11.61 | 8.42 | 13.55 | 18.56 | 1.76 | 3.69 |
| Permissive | Harmful entry share | 17.63 | 13.53 | 20.03 | 26.45 | 2.24 | 4.13 |
| Original | Combined entry share | 73.44 | 63.71 | 72.82 | 84.23 | 3.50 | 3.09 |
| Cautious | Combined entry share | 75.80 | 66.48 | 75.04 | 84.67 | 3.38 | 3.81 |
| Permissive | Combined entry share | 67.72 | 55.34 | 64.30 | 75.93 | 3.87 | 3.91 |
| Original | Continuation share | 26.56 | 15.77 | 27.18 | 36.29 | 3.50 | 3.09 |
| Cautious | Continuation share | 24.20 | 15.33 | 24.96 | 33.52 | 3.38 | 3.81 |
| Permissive | Continuation share | 32.28 | 24.07 | 35.70 | 44.66 | 3.87 | 3.91 |
| Original | Positive forced trials on R as share of regret | 34.02 | 23.84 | 35.51 | 49.43 | 4.14 | 4.95 |
| Cautious | Positive forced trials on R as share of regret | 40.72 | 32.05 | 44.20 | 57.93 | 4.18 | 4.14 |
| Permissive | Positive forced trials on R as share of regret | 33.82 | 22.71 | 33.41 | 48.12 | 2.83 | 4.88 |
| Original | C < 0 among W | 49.15 | 38.03 | 45.92 | 53.89 | 2.96 | 3.26 |
| Cautious | C < 0 among W | 47.12 | 38.04 | 46.12 | 51.82 | 2.03 | 1.86 |
| Permissive | C < 0 among W | 47.68 | 39.18 | 45.99 | 51.96 | 2.24 | 1.70 |
| Original | C = 0 among W | 0.31 | 0.00 | 0.80 | 5.29 | 0.75 | 5.08 |
| Cautious | C = 0 among W | 0.55 | 0.00 | 0.74 | 4.50 | 0.40 | 3.78 |
| Permissive | C = 0 among W | 0.36 | 0.03 | 0.64 | 3.34 | 0.41 | 3.10 |
| Original | B < 0 and C < 0 among W | 49.15 | 38.03 | 45.92 | 53.89 | 2.96 | 3.26 |
| Cautious | B < 0 and C < 0 among W | 38.24 | 31.77 | 37.87 | 43.70 | 2.06 | 2.22 |
| Permissive | B < 0 and C < 0 among W | 47.05 | 38.13 | 45.20 | 51.34 | 2.07 | 2.06 |

### Which loss can an improved entry decision avoid?

Under the original rule in the published order, the four absolute costs
in quarter-billionths of Brier loss were 5,023,643,711 for missed entry,
1,242,114,037 for harmful entry, 523,199,653 for premature withdrawal and
1,743,323,039 for harmful continuation. Adding the first two and dividing
by their four-term sum gives 6,265,757,748 / 8,532,280,440 = 73.44%.
The smallest combined entry share across all three judges and assignments
was 54.38% after single-source deletions and 54.28% after single-group
deletions. The fraction of disagreements among permissive refusals could
fall to 33.25% under a group deletion.

This split assumes that an oracle can make the continuation decision.
Keeping the original continuation rule fixed leaves only 2,902,318,405
of the 5,023,643,711 missed-entry units as positive forced trials.
Even this smaller figure assumes perfect retrospective identification of
beneficial trials. It cannot be read as a prospective gain.

### When does withdrawal protect prior decisions?

In the original order all 1,288 withdrawals under the reference had
negative B because entry requires a > 0 and withdrawal requires a+b ≤ 0.
Withdrawal prevented a further loss in 633 cases, tied with continuation
in four and missed a positive C in 651. Among withdrawals with negative B
under the cautious rule, 1,189 of 2,531 protected against further loss
and 11 were ties. Under the permissive rule the corresponding counts were
1,705 of 3,581 and 13 ties. Protection refers only to the comparison with
continuing an admitted trial. It does not make the trial profitable.

## Reproduction

Set the repository root and its `src` directory on `PYTHONPATH`. From this
directory run `python -B sensitivity.py --save` to recompute and verify
[the archive](sensitivity.json), then `python -B -m unittest -v test_sensitivity`.
The [script](sensitivity.py) prints percentages in the table's column order.
The archive stores unrounded proportions, per-assignment integer totals and
the distribution summaries over 1,080 source and 5,400 group deletions per
judge and measure. Array positions in each assignment are zero-based.
