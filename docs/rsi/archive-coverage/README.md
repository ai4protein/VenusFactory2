# Does more experience improve the use of new evidence?

The calibrated, aligned program at G3 scored slightly better than its starting rule and slightly worse than the reassigned control. None of the six prespecified transfer and learning intervals excluded zero. At G3 the same approved programs had **higher loss after calibration** than when they started without examples. We found no evidence of sustained improvement.

This retrospective study measures retention by a literal title filter in an English protein literature search. A journal supplies 12 chronologically ordered papers in four windows. The initial local forecast is (k + 1)/5, where k counts matches in the first three titles. After observing the second window the program chooses whether to replace 0.25 with that forecast. After the third window it decides whether to keep the replacement for the fourth. Only the last two windows contribute to the primary score. This task measures a property of the index. It does not evaluate biological discovery or experimental interventions.

## Main comparisons

Mean per-article Brier loss multiplied by 1,000. Lower values are better. The three arms share the initial program within each writer lineage. The aligned and reassigned arms receive the same calibration records during revision. The reassignment rotates pairs of subsequent training counts within the same initial k. The third arm receives the parent program without numerical training examples. All use the same approvals and the same three groups of four calibration journals in the final evaluation. Cold evaluation starts without calibration history.

| Condition | G0 | G1 | G2 | G3 |
|---|---:|---:|---:|---:|
| Aligned, calibrated | 185.017 | 185.152 | 184.590 | 184.551 |
| Reassigned, calibrated | 185.017 | 185.017 | 184.869 | 184.525 |
| No training examples, calibrated | 185.017 | 185.019 | 185.014 | 185.041 |
| Aligned, cold | 183.740 | 185.132 | 183.617 | 182.823 |
| Reassigned, cold | 183.740 | 183.740 | 183.447 | 182.909 |
| No training examples, cold | 183.740 | 183.740 | 183.740 | 183.740 |

Positive effects favor aligned G3. The calibration benefit is cold loss minus calibrated loss. Its change is relative to the shared G0. Each paired interval uses 20,000 resamples of the 120 observed journal components, conditional on the same writers and calibration sets. Repeated evaluations of the same journal are dependent.

| Comparison | Gain | Paired 95% interval |
|---|---:|---:|
| Calibrated against G0 | 0.466 | -1.846 to 3.412 |
| Calibrated against reassignment | -0.026 | -0.958 to 0.883 |
| Calibrated against no training examples | 0.490 | -1.841 to 3.439 |
| Change in calibration benefit from G0 | -0.450 | -1.110 to 0.101 |
| Change in benefit against reassignment | -0.111 | -0.654 to 0.393 |
| Change in benefit against no training examples | -0.427 | -1.106 to 0.167 |

The G3 calibration benefit was -1.728 (-2.674 to -0.864). Cold performance changed by +0.917 (-1.491 to 4.101). The lowest observed loss among ten simple alternatives was 186.750 for the last-window winner, versus 184.551 for calibrated aligned G3. This descriptive comparison uses the best observed baseline. The starting program already scored 185.017. Full results, including sensitivity to dropping each writer and support, are in [results.json](results.json).

## What happened at the third revision?

The aligned approved increments were -0.134, +0.561 and +0.039. The third interval spanned -1.909 to 2.226. At G3 the three complete submissions lost 0.715 on average relative to their active parents. Following review the two adopted changes lost 0.213 and 0.044, and a return gained 0.375. Averaging those three increments gives +0.039. This is weak evidence for any change. The active G3 rules reflect both partial approval and restoration. The unapproved offers remain available for comparison. The diagnosis compares each stage on the same later journals, without feeding the test outcomes back into the series.

All three aligned G3 entry expressions matched their own G0. All three retention expressions differed. Of 1,080 repeated evaluations, 61 changed the realized path, all from retention to reversal. These changes affected 23 journals. The count of changed journals comes from the [post hoc path decomposition](paths.json). Twenty-five reduced realized loss and 36 increased it. The total reduction in regret from harmful retention was 1.690. Added regret from harmful reversal was 1.224. Net gain was 0.466. Excluding the third writer reversed that estimate to -0.128. The forced common trial contrast was -2.421 (-9.184 to 4.774). These quantities answer different questions because a forced trial also evaluates choices following refusal. See [regret accounting](attribution.json) and the [pre-audit grid](GRID.md).

### Sensitivity to calibration

We examined individual paths and single-example omissions **after seeing the results**. These comparisons diagnose the observed sample and did not change a selected program. For each matched pair of forecasts, changes in entry take precedence. If both programs entered, attribute their difference to keeping or restoring the local forecast. Unused forced votes contribute zero. The [path table](paths.json) expresses contributions over all repeated evaluations.

Relative to cold G3, calibration changed 141 of 1,080 aligned paths across 47 journals. New entries contributed -1.462, new refusals +0.023 and additional reversals -0.289. The three support-specific gains were -0.313, -0.486 and -4.385. All 51 new entries occurred in the third support group, for the same 17 journals in each lineage. Each had one match in each of the first two three-paper windows.

We evaluated every one-record omission within each support group in [omissions.json](omissions.json). In the third group, removing its fourth record, with [counts](held.json) (1, 1, 3, 2), canceled the 17 new entries per aligned lineage. The other three omissions in that group did not change their realized paths. The pattern of 17 additional entries was also observed in the other arms. A single influential record is a hypothesis for a new test. No omission was used to revise the headline results.

## Can the reviewer learn to correct its own errors?

Approval of a program differs from the within-journal forecast decision. The fixed primary reviewer made 11 revisions, 11 rejections and five returns. A separate reviewer used follow-up evidence to learn whether to overrule that decision, keeping each parent and proposal fixed. The decision and its alternative were compared on the next available block. Earlier decisions therefore have different evaluation data here than in the common 2007 retrospective attribution.

| Approval and follow-up | Better alternatives | Overrides by learned reviewer | Helped | Hurt | Tied |
|---|---:|---:|---:|---:|---:|
| 2002 to 2003 | 6 | 0 | 0 | 0 | 0 |
| 2004 to 2005 | 0 | 1 | 0 | 0 | 1 |
| 2006 to 2007 | 4 | 4 | 1 | 2 | 1 |

Of 27 correlated decisions, the alternative later improved on four refusals and six revisions. None of the five returns had a better alternative on its immediate follow-up. The learned reviewer overturned five decisions and missed nine potential improvements. It never overruled an aligned decision, missing five improvements in that arm. Its actions matched the type-only and rotated-fragility controls in all 27 cases, even though some forecast scores differed. The first approval batch had no variation in the fragility predictor. Only the last wave could use nonzero fragility in training. Three time blocks cannot establish a general advantage for this predictor. The secondary choices never affected the next writer. See [fixed-parent corrections](corrections.json).

## Cohort construction and budget

The dated quarterly queries summed to 591,124 records. Joint filters retained 539,112 before outlet restrictions. The first attempt stopped at a combined membership check. A separate diagnostic found one out-of-quarter date in the affected interval. The [failure record](stopped.json) cannot establish which condition failed in the original response. The new run kept two inconsistent dates in the membership denominators and excluded both from ordering. There were 784 successful index requests including the census and the repeated fitting-period pass. The 129 repeated cursor rows agreed on all fields used. See [collection accounting](collection.json) and [allocation](flow.json).

Allocation used no title match labels, reserved the final block first and prevented shared outlet names, ISSNs and observed author-signature pairs across selected journals. This favors less connected journals. Name signatures can miss connections or join different people. The 1998 to 2000 fitting period supplied 180 journals. The six subsequent training and approval years each supplied 12 calibration and 24 scoring journals. In 2007, 12 calibration journals preceded a common evaluation on 120 other journals, or 720 distinct scored articles in their last two windows. The fitting screen used a global rotation. The training control reassigned future pairs within each k, changing 66 of 72 pairs, 36 trial signs and 34 audit signs. All thresholds passed. Retrospective publication dates do not exclude exposure in model training or unrelated historical analyses. The design cannot establish prospective performance.

| Request group | Valid slots | Input tokens | Output tokens | Total |
|---|---:|---:|---:|---:|
| Shared starts | 3 | 44,069 | 48,369 | 92,438 |
| Aligned | 9 | 137,536 | 128,824 | 266,360 |
| Reassigned | 9 | 137,699 | 131,751 | 269,450 |
| No training examples | 9 | 134,053 | 105,272 | 239,325 |
| Total | 30 | 453,357 | 414,216 | 867,573 |

Each arm had the same number of opportunities, a 720-second per-request limit and the same response validator. The measured token totals differ. The totals include 54,016 cached input tokens and 404,723 reasoning output tokens as subsets. The [delivery ledger](requests.jsonl) records four reconnections per slot, 120 in total. All 30 requests delivered a valid program. No replacements were made. The local Codex requests specified gpt-6.3-astra with ultra effort. No response confirmed either field through the monitored telemetry. Monetary cost was unavailable.

## Verification

The [protocol](PROTOCOL.md) and its date amendment specify the estimands and temporal order. Source revision 275e1d8420862de97a62272b082b9a7de90c23eb fixed the run. Use the study revision containing the numerical release for replay. From this directory, with Python 3.12 or later and LF checkout, run

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error integration.py
python -B -E -S -W error verify.py
```

All three run offline. The integration test uses simulated records. The verifier replays recorded programs, request hashes, the release sequence and approvals, then recomputes losses, 14 effect estimates and their intervals with a second interpreter. The last line should be

```
f6789148fd181c9015d2c969dde47b5424ac6f465d761cccf3f3570efe22599e
```

The publication includes numerical count blocks, bounded decision expressions, non-textual delivery records and aggregate checks. No raw model conversations, article text or author identities are required. Reconstructing a live search and identifying every publication are outside this numerical replay. Digests establish agreement with the recorded sequence, without independent custody of files or proof of the first time a file was opened.
