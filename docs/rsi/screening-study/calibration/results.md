# The fitted threshold changed, but no screening decision changed

In the 2019 sample, calibration neither prevented a harmful acceptance nor blocked a beneficial change. At G4 it moved the first threshold from −100 to −7.47 percentage points. The largest observed first-stage loss was 4.76 points. Every change therefore cleared both thresholds. The fitted and original G4 rules made identical decisions on every comparison.

[Design](PROTOCOL.md) · [Frozen fits](frozen.json) · [Data sources](sources.md) · [Topic counts](cohort.json) · [Full results](results.json)

## Population and reading budget

The two challenge categories contributed 18 eligible topics from 18 families after excluding earlier families, repeated articles and small or sparse topics. Four topics came from the diagnostic test accuracy category and 14 from the intervention category. Each of the four submitted rankings covered the same original candidate pool within each category. We retained 34,248 candidates and 664 inclusions. The per-method reading allowance totalled 6,843 records.

The baseline recovered 337 inclusions. The three query extensions recovered 380, 407 and 421, respectively. These counts weight each article equally. The regret analysis gives each review family equal weight instead.

| Query extension | Families helped | No change | Families harmed | G4 gain over fixed zero threshold (pp) |
|---|---:|---:|---:|---:|
| Chi-squared | 11 | 6 | 1 | 2.104 |
| Log likelihood | 12 | 4 | 2 | 2.590 |
| Odds ratio | 12 | 5 | 1 | 2.945 |

The [authors' description](sources.md) attributes query expansion to training-set statistics. We used their archived output and did not independently observe the original training procedure. The three changes share a baseline and the same families. The test evaluates transfer within a later slice of one benchmark.

## Regret on proposals from the new collection

The [original study](../governance/results.md) had already generated six paired paths. We retained their accepted rules, fitted the first threshold using past development blocks and measured the new decision once without rewriting later histories. This required no additional model calls. Positive regret is lost recall relative to the better ranking on the third family.

| Version | Earlier families available for fitting | Fitted first threshold, pp | Recorded regret, pp | Fitted regret, pp | Fixed zero regret, pp |
|---|---:|---:|---:|---:|---:|
| G1 | 0 | −100.00 | 1.550 | 1.550 | 3.736 |
| G2 | 10 | −7.86 | 1.168 | 1.168 | 3.710 |
| G3 | 20 | −7.47 to −6.69 | 1.175 | 1.175 | 3.714 |
| G4 | 30 | −7.47 | 1.160 | 1.160 | 3.706 |

The G4 improvement over the unchanged rule was exactly zero. The improvement over setting the threshold to zero was 2.546 points (two-comparison adjusted interval 0.765 to 4.328). Omitting one family at a time gave 2.258 to 2.785 points. The corresponding range after omitting one query expansion was 2.347 to 2.767. The unmodified G4 rule had precisely the same advantage over zero. A zero-width interval for the fitted versus recorded comparison reflects identical actions on this sample. It places no bound on behaviour outside the observed range of first-stage losses.

The original two-positive rule incurred regret of 5.923 points. Averaging the two gains, with or without the same fitting step, gave 1.524. Always retaining the baseline gave 9.457 and always replacing it gave 0.257. The latter was the strongest of these references on this sample. Its performance is consistent with the predominance of beneficial changes. The 2018 comparison had a different balance and favoured retaining the incumbent.

## Why a favourable comparison can mislead

Let *a* and *b* denote the acceptance indicators before and after fitting and let *d* denote the third family's recall gain. The reduction in regret is the mean of (*b* − *a*)*d*. Its magnitude cannot exceed the mean of |*d*| over changed actions multiplied by the proportion of actions changed. If the acceptance set is unchanged, the reduction is identically zero. This makes the number of decisions affected a necessary companion to estimates of performance.

At G4, all 88,128 evaluations gave the same final choice under both rules. This count is 6 paths × 3 expansions × 18 × 17 × 16 ordered roles. It represents repeated use of the same 18 families. The result tests an opportunity to improve a decision and finds that the fitted rule had none on this sample. A comparison only against a fixed zero threshold would have missed this failure.

## Reproduction

The evaluation code, protocol and fits were committed locally in `bbbadc53c302149e3fd370e354222ccf46a79b06` before opening the score comparison. That local record is not a third-party registration. To recompute the analysis from the stored aggregates, use the repository root and Python 3.12 or later.

```sh
python -B -S -m scripts.evidence_lab.screen_calibrate
python -B -S -m scripts.evidence_lab.check_calibration
```

The first command repeats fitting on the original development data. The second independently checks the results using the frozen fits and topic counts. To reconstruct the cohort separately, first obtain the [raw inputs](sources.md), then run the following command. Existing archived data are checked for equality.

```sh
python -B -S -m scripts.evidence_lab.screen_calibrate --open-cohort ../screening-validation/clef-external ../screening-validation/clef-next
```
