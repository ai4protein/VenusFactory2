# Which apparent errors could one different vote have corrected?

Changing the trial decision alone would have recovered hits in 132 of 316 apparent missed trials. The other 184 required more than a change of the initial decision to improve the return. On later comparisons, a lookup rule trained to value a perfect continuation nevertheless earned more hits overall than one trained on the recorded continuation. The advantage did not establish a sustained improvement in the linked writing condition.

## Accounting for downstream decisions

We replayed the [public development comparisons](RESULTS.md) with the proposals and all other votes held fixed. All changes below are relative to the recorded review. Under [perfect later decisions](MECHANISM.md), the value of proceeding is V. Under the recorded downstream decisions, including shadow votes, the value is W. The [single-vote specification](VOTE.md) defines the calculation. V allocates the gap to the best possible stopping time. W prices a single edit at a reached vote. A strict error means that changing direction improves the corresponding objective. Ties have zero cost.

| Original lower decision | Reached | Errors under V | Errors under W | Positive to negative | Positive to tie | Tie to negative |
|---|---:|---:|---:|---:|---:|---:|
| Decline trial | 667 | 316 | 132 | 31 | 153 | 39 |
| Start trial | 1,353 | 211 | 545 | 136 | 157 | 198 |
| Withdraw after trial | 373 | 173 | 116 | 13 | 44 | 33 |
| Install | 980 | 232 | 347 | 27 | 40 | 88 |
| Restore parent | 264 | 84 | 84 | 0 | 0 | 0 |
| Keep installation | 716 | 150 | 150 | 0 | 0 | 0 |

The last three columns track the value of advancing as the assumption changes from V to W. Among the 316 apparent missed trials, changing the first vote alone would have left 153 outcomes unchanged and lost hits in 31. At the later installation decision, 13 apparent missed installations would instead have caused a loss. The last vote is identical under the two definitions. These single-edit costs cannot be summed over decisions in one comparison.

Across 101 upper offers, 15 trial and four installation votes changed strict sign. For 33 rejected trials, 25 advances had positive V but only 14 had positive W. This comparison ends at follow-up. The [longer horizon analysis](CARRYOVER.md) answers a different question about subsequent incumbents.

## Learning on the same sequence of proposals

The lower reviewer saw 20 comparisons per delivered program. Each correction used only the signs of observations already available at a vote, the original vote, and completed earlier comparisons from the same submission. The two trained rules differed only in whether they learned from W or V. Both were scored with the actual later votes. Neither had access to future outcomes at decision time. Each could change at most one vote. A match counts a lookup for which at least one eligible previous comparison existed. Changes count the first disagreement with the original path.

| Historical target and key | Matches / lookups | Changes | Better / worse / tied | Trials | Installations | Kept | Net hits |
|---|---:|---:|---:|---:|---:|---:|---:|
| W with signs | 2,204 / 3,325 | 812 | 280 / 207 / 325 | 992 | 540 | 382 | +99 |
| V with signs | 2,577 / 3,849 | 826 | 280 / 194 / 352 | 1,530 | 815 | 561 | +250 |
| W without signs | 2,561 / 2,979 | 1,060 | 364 / 293 / 403 | 810 | 427 | 283 | +27 |
| V without signs | 3,270 / 3,738 | 1,089 | 347 / 279 / 463 | 1,553 | 791 | 499 | +179 |
| W with rotated values | 2,136 / 3,222 | 883 | 282 / 271 / 330 | 932 | 499 | 332 | -46 |

There were 2,020 lower comparisons on 177,200 scheduled slots across the delivered paths. The missing G5 submission retains its request row and 400 scheduled slots but supplies no lower comparisons. G1 contributes six shared paths once. The writing paths reused the same underlying cases. The denominator counts scheduled slots across applications and cannot be interpreted as a sample size.

The sign-based W and V rules gained 0.0559 and 0.1411 hits per 100 scheduled positions. They differed on duration in 577 cases. A trial occurred under V alone in 538, accounting for 142 of the 151 additional hits. The other 39 differences started at installation and accounted for nine. The rule using V weakly favors proceeding by construction. Its larger pooled gain does not identify any general advantage of optimism.

## Dependence on panel and feedback

The [fixed preferences and rotated V control](PREFERENCES.md) were added after seeing those differences. Always reversing the first stop gained 162 hits over the full set. The V rule gained 88 more, with a range of +0.0190 to +0.0711 per 100 when omitting one line index across all arms. The W rule gained 63 fewer. Rotating V on earlier matched rows gave +83. The optimistic one-edit bound was +1,525. Choosing a fixed preference or an edit after seeing the results cannot validate a new policy.

| Writing condition | Scheduled slots | W | V | W, rotated | V, rotated | Reverse first stop | Best single edit per case |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shared G1 | 24,000 | +31 | +90 | +28 | +71 | +74 | +201 |
| Linked G2 | 16,800 | -24 | +2 | -18 | +6 | +31 | +128 |
| Linked G3 | 12,000 | +34 | +47 | -1 | +8 | +22 | +124 |
| Linked G4 | 7,200 | -26 | -9 | -36 | -11 | -4 | +64 |
| Linked G5 | 2,400 | +13 | +5 | +14 | +6 | 0 | +35 |
| Linked G2 to G5 | 38,400 | -3 | +45 | -41 | +9 | +49 | +351 |

On linked G3, W gained 34 hits, or 0.2833 per hundred, with a range of 0.24 to 0.34 after omitting each line in turn. A fixed preference for one trial window gained 44, only three fewer than V. Both learned corrections lost hits at G4. Across linked G2 to G5, reversing the first stop gained four more than V. The difference for V against this preference ranged from -0.06875 to +0.015625 per 100 when leaving out a line. Equal weighting of the four annual rates reversed the order, giving V +0.1217 and the fixed preference +0.0781 per hundred relative to the logged reviewer. Matching historical credit can matter on a fixed stream without establishing an increasing ability to learn.

## Verification

Use the [environment](README.md) and run this command from the study directory with an empty destination.

```sh
python -B -W error vote_values.py measurements tables
```

[The replay](vote_values.py) checks the release, logged actions, returns and original costs. [The correction rule](../../../src/agent/scientist/evidence_lab/vote_credit.py) receives one prefix at a time. The [extra comparisons](vote_controls.py) preserve the same budget. The empirical analysis uses the recorded lower streams and never changes later offers, upper assignments, writing or deployment. A larger return in this exercise is not an observed counterfactual trajectory of the whole system.

| Output | Records | Unit |
|---|---:|---|
| vote_assignments.csv | 102 | Scheduled physical requests, including the failed delivery |
| vote_values.csv | 4,572 | Reached votes, including 4,353 lower and 219 upper votes |
| vote_replay.csv | 10,100 | Lower episodes under five corrections |
| vote_summary.csv | 85 | Corrections by generation and arm |
| vote_pairs.csv | 85 | Paired differences from W, defined as W minus the comparator |
| vote_signs.csv | 190 | Sign and tie counts by stage, vote and condition |
| vote_controls.csv | 36,360 | Same lower episodes under the extended comparison |
| vote_comparisons.csv | 396 | Paired changes from each comparator to W and V, with line deletions |

In the last table, generation zero indicates a summary. The pooled summary includes G1 once. Arm summaries omit shared G1. The low and high bounds use per-hundred effects after grouping all observations by line index. They are descriptive ranges. Every panel, including each small ending panel, has equal weight in the separate equal-panel rate.
