# Calibration on prior substitutions did not reliably improve future substitution decisions

At G5 the active generator lost 0.07887 percentage points after calibration on substitution decisions and 0.07804 after calibration on ranking choices. The estimated benefit of using substitution decisions was −0.00083 points (adjusted 95% interval [−0.00682, 0.00516]). All eight adjusted intervals included zero. This experiment leaves uncertainty about small benefits and harms. No equivalence margin was specified.

The [test](PROTOCOL.md) used 51 pairs of disjoint article groups. For each pair we exchanged the two groups and the two sets of 39 proposals independently. Each calibration method received 1,404 two-period decisions per assignment. The 78 proposals came from the [first trial](../trial-learning/results.md). The six generator histories came from the [inheritance study](../generator-inheritance/results.md). No new model calls were made. The held-out outcome measured the cost of choosing whether to use and retain a new decision rule when retrieving articles with shared subject headings. These losses quantify missed gains and harms relative to the available choices. They do not measure the scientific relevance of the retrieved articles to a particular question.

## Changes across generations

Mean loss after calibration on substitutions fell at each generation. The difference between G1 and G5 was 0.00881 points [−0.01080, 0.02842]. The frozen history ended at 0.07700 points and unconditional use at 0.06371. Neither comparison established a benefit of the active history. The accompanying [inheritance test](../generator-inheritance/results.md) also failed its criterion for sustained improvement.

In a descriptive breakdown, seven of the 24 successive changes within learning paths after G1 reduced loss, one increased loss and 16 left it unchanged. No path improved at every step. Only path 2 improved from G4 to G5. At G5, after averaging paths within each pair, substitution calibration improved on ranking calibration in 24 pairs, lost in 24 and tied in three. Omitting path 4 alone reversed the mean difference. These comparisons share agent histories and proposals.

## What withdrawal cost

At the same initial gate, withdrawal prevented 0.00688 points of harm from continuation. Giving up favorable changes cost 0.01378 points. Together these effects increased loss by 0.00690 points. The adjusted interval for the benefit of allowing withdrawal was [−0.01495, 0.00114]. Keeping the gate fixed isolates the consequence of withdrawal on these trials. It does not tell us how another gate would have performed after retraining.

## How much information was available?

The broad definition credits a shared descriptor marked major or one with a major qualifier. Across 102 groups, 100 supported favorable changes, 101 supported unfavorable changes and 99 supported both. Calibration on rankings and substitutions gave different signal distributions despite equal numbers of decisions. The mean absolute signals were 103.01 and 19.17 basis points and the proportions of nonzero signals were 9.64% and 18.73%, respectively. Generating the substitution comparisons also required more computation. Changing the kind of decision altered the information available per example.

The strict definition credits only descriptors marked major. It used the same articles and rankings. Of the 102 groups, 62 had ties throughout and 18 supported both directions. The 16 rankers differed in at least one pool for 50 of 612 queries, compared with 400 under the broad definition. Nonzero signals fell to 0.62% for ranking and 1.62% for substitution. The two calibration methods differed at G5 in just four of 51 pairs after averaging paths, with two favoring each method. Mean substitution loss rose from G3 to G4. The small absolute losses and intervals under this definition reflect limited discrimination. This sensitivity analysis supplies no independent replication.

## Decisions on rule substitutions

Loss is in percentage points. Rows name the inherited condition and the type of comparison used for calibration. Each entry averages both assignment directions and both supplier splits within a pair. The table uses the broad definition of a shared subject.

| Condition | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Active on ranking | 0.08965 | 0.08560 | 0.08137 | 0.08085 | 0.07724 | 0.07804 |
| Active on substitution | 0.08965 | 0.08768 | 0.08386 | 0.08257 | 0.07919 | 0.07887 |
| Frozen on ranking | 0.08965 | 0.08560 | 0.08137 | 0.08051 | 0.07943 | 0.07460 |
| Frozen on substitution | 0.08965 | 0.08768 | 0.08386 | 0.08191 | 0.08089 | 0.07700 |
| State on ranking | 0.08965 | 0.08560 | 0.08424 | 0.08424 | 0.08424 | 0.08268 |
| State on substitution | 0.08965 | 0.08768 | 0.08671 | 0.08671 | 0.08671 | 0.08580 |
| No withdrawal | 0.08798 | 0.08497 | 0.07914 | 0.07747 | 0.07275 | 0.07197 |
| Empirical on ranking | 0.07452 | 0.07452 | 0.07452 | 0.07452 | 0.07452 | 0.07452 |
| Empirical on substitution | 0.07898 | 0.07898 | 0.07898 | 0.07898 | 0.07898 | 0.07898 |
| G0 | 0.08965 | 0.08965 | 0.08965 | 0.08965 | 0.08965 | 0.08965 |
| Always use | 0.06371 | 0.06371 | 0.06371 | 0.06371 | 0.06371 | 0.06371 |
| Never use | 0.12804 | 0.12804 | 0.12804 | 0.12804 | 0.12804 | 0.12804 |

## Contrasts and sensitivity

Each difference subtracts the G5 loss of the active generator calibrated on substitutions from the indicated comparator. Positive differences favor the active generator. Both columns use identical titles and ranks. The strict analysis is descriptive.

| Comparator | Broad | Adjusted 95% interval | Strict | Strict interval |
|---|---:|---:|---:|---:|
| Active on ranking | -0.00083 | [-0.00682, 0.00516] | -0.00007 | [-0.00041, 0.00027] |
| Empirical on substitution | 0.00011 | [-0.01874, 0.01896] | 0.00191 | [-0.00233, 0.00616] |
| G0 | 0.01078 | [-0.00995, 0.03152] | 0.00080 | [-0.00332, 0.00492] |
| Always use | -0.01516 | [-0.03346, 0.00314] | -0.00143 | [-0.00447, 0.00161] |
| No withdrawal | -0.00690 | [-0.01495, 0.00114] | -0.00068 | [-0.00229, 0.00094] |
| Frozen on substitution | -0.00187 | [-0.01409, 0.01035] | -0.00006 | [-0.00263, 0.00251] |
| State on substitution | 0.00693 | [-0.00957, 0.02343] | 0.00059 | [-0.00252, 0.00371] |
| G1 active on substitution | 0.00881 | [-0.01080, 0.02842] | 0.00062 | [-0.00257, 0.00380] |

## G5 costs with the broad subject definition

The trial fraction and withdrawal fraction both use all comparisons as the denominator. The two missed-gain terms reflect initial refusal. Withdrawal value is the benefit relative to continuing every trial at the same gate. It is reported separately from the five cost contributions.

| Condition | Tried | Withdrew | Missed B | Missed C | Trial harm | Harmful continuation | Early withdrawal | Withdrawal value |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Active on ranking | 80.14% | 23.23% | 0.01066 | 0.01066 | 0.02494 | 0.01875 | 0.01303 | -0.00685 |
| Active on substitution | 78.03% | 25.45% | 0.01136 | 0.01136 | 0.02462 | 0.01775 | 0.01378 | -0.00690 |
| No withdrawal | 78.03% | 0.00% | 0.01136 | 0.01136 | 0.02462 | 0.02462 | 0.00000 | 0.00000 |
| Frozen on substitution | 79.29% | 18.06% | 0.01007 | 0.01007 | 0.02549 | 0.01910 | 0.01226 | -0.00587 |
| State on substitution | 52.63% | 40.99% | 0.02376 | 0.02376 | 0.01725 | 0.01029 | 0.01074 | -0.00378 |
| Empirical on substitution | 82.95% | 33.80% | 0.00854 | 0.00854 | 0.02705 | 0.01604 | 0.01880 | -0.00779 |
| G0 | 10.72% | 0.94% | 0.03428 | 0.03428 | 0.00970 | 0.00876 | 0.00262 | -0.00167 |
| Always use | 100.00% | 0.00% | 0.00000 | 0.00000 | 0.03185 | 0.03185 | 0.00000 | 0.00000 |
