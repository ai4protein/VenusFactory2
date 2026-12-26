# When a different decision retains the same ranking

The [original comparison](results.md) measured three changes from a common baseline. Fitting the first threshold altered no final choices. We then asked whether it would matter when one query expansion replaced another. This post hoc analysis reuses the same 18 review families, three published expansions and six recorded G4 paths. We evaluated all six directions to show how the choice of incumbent affects the result.

Of 176,256 repeated evaluations, fitting the threshold changed 29,376 actions. In 27,728 of these, a rejection replaced a rollback. Both retained the incumbent. The remaining 1,648 changed which ranking was selected. Calibration avoided losses of 0.023355 percentage points of recall on average but missed gains of 0.030962 points. The mean reduction in regret was −0.007607 points.

## Direction of the change

| Incumbent | Candidate | Families better / worse / tied | Actions changed | Rollback to rejection | Choices changed | Regret reduction, pp |
|---|---|---:|---:|---:|---:|---:|
| Chi-squared | Log likelihood | 8 / 2 / 8 | 0 | 0 | 0 | 0.000000 |
| Chi-squared | Odds ratio | 9 / 2 / 7 | 3,264 | 2,720 | 544 | -0.070153 |
| Log likelihood | Chi-squared | 2 / 8 / 8 | 8,160 | 8,160 | 0 | 0.000000 |
| Log likelihood | Odds ratio | 9 / 5 / 4 | 6,528 | 5,968 | 560 | -0.000418 |
| Odds ratio | Chi-squared | 2 / 9 / 7 | 6,528 | 6,400 | 128 | +0.018683 |
| Odds ratio | Log likelihood | 5 / 9 / 4 | 4,896 | 4,480 | 416 | +0.006248 |

Better, worse and tied refer to candidate recall relative to the incumbent at the original 20% reading budget. Each row reuses six paths and all 18 × 17 × 16 ordered assignments of distinct families to the first check, second check and outcome. Each row therefore has 29,376 evaluations. The two directions of a pair use identical rankings and opposite gains. These repeated observations do not increase the number of independent families. The aggregate gives each direction equal weight and does not estimate how often these changes would occur in practice.

Only the first threshold changed. A tighter threshold can replace a rollback or an acceptance with a rejection. Only the latter affects the choice. If the candidate would have lost recall on the outcome family, rejecting it avoids that loss. If it would have gained recall, rejection misses the gain. Regret reduction is avoided loss minus missed gain, averaged over all evaluations including unchanged choices. The action counts do not measure time saved by skipping a second check.

The clearest example is the proposed change from log likelihood to chi-squared. Calibration changed 8,160 actions without changing any ranking choice. The comparison identifies a difference between a change in decision procedure and its consequences for screening. No additional fitting, model calls or statistical inference were performed.

## Reproduction

From the repository root, use Python 3.12 or later. The first command checks the [saved results](support.json). The second prints a reconstruction from [topic counts](cohort.json) and [frozen fits](frozen.json) alone. Both verify the input digests after normalizing line endings.

```sh
python -B -S -m scripts.evidence_lab.screen_support
python -B -S -m scripts.evidence_lab.screen_support --print-json
```

The [tests](../../../../tests/rsi/test_screen_support.py) compare the exact calculation against direct enumeration with the original [decision rule](../../../../src/agent/scientist/evidence_lab/governance_transfer.py). [Source documentation](sources.md) describes the archived rankings and exclusion criteria.
