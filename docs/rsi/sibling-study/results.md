# Better targeting did not ensure a better decision

The accurate feedback trajectories ended below their own first generation in three of the four historical panels. No panel showed an adjusted advantage over either the first generation or the evolving control with reassigned outcomes. Later supervisors did reduce some kinds of decision loss. They also withdrew more useful changes. The [joint criterion](PROTOCOL.md) failed.

All returns below are percentage points of top-ten retrieval credit per scored period. Positive changes favor the proposed ranking change or the first named method. The two citation years, UPCLASS categories and GO evidence codes measure different tasks. All four reuse the same bank of 48 ranking changes. Seven failed positions enter every packet with zero gain. The four panels are not independent replications.

## What changed across five generations?

| Panel | Packets | G1 | G2 | G3 | G4 | G5 | G5 with reassignment |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2021 citations | 7 | 0.037328 | 0.034691 | 0.032959 | 0.029938 | 0.027208 | 0.028140 |
| 2020 citations | 5 | 0.029143 | 0.031505 | 0.033458 | 0.033511 | 0.031890 | 0.031594 |
| UPCLASS | 52 | 0.037741 | 0.037850 | 0.037181 | 0.039717 | 0.036990 | 0.033912 |
| GO | 35 | 0.039182 | 0.038617 | 0.036214 | 0.037435 | 0.034619 | 0.032470 |

Each of 12 paths started with one shared rule. With accurate feedback the incumbent accepted 7, 6, 7 and 4 of the 12 revisions at G2 through G5. The corresponding refusals numbered 3, 5, 3 and 6. Withdrawals numbered 2, 1, 2 and 2. The accurate and reassigned trajectories ended with different retained rules on all 12 paths. All 12 had a changed parent followed by different requests and different submitted descendants. Every same-parent comparison at G2 through G5 received different feedback. The programs therefore had opportunities to respond differently.

The table below gives adjusted intervals for the retained policy contrasts. Each panel uses 24,000 paired resamples of paths and packets with Bonferroni adjustment over 40 comparisons. The intervals condition on earlier ranking procedures and historical records. The annual estimates rely on very few packets. A bound crossing zero cannot establish equivalence.

| Panel | G5 minus G1 | G5 minus G3 | G5 minus reassigned G5 |
|---|---|---|---|
| 2021 | −0.010120 [−0.033494, 0.006143] | −0.005751 [−0.023757, 0.006647] | −0.000932 [−0.012855, 0.009909] |
| 2020 | 0.002747 [−0.014000, 0.015419] | −0.001569 [−0.016415, 0.008190] | 0.000296 [−0.012221, 0.013527] |
| UPCLASS | −0.000751 [−0.015762, 0.011506] | −0.000192 [−0.013076, 0.010918] | 0.003078 [−0.005786, 0.014893] |
| GO | −0.004563 [−0.021160, 0.006910] | −0.001595 [−0.015370, 0.008758] | 0.002149 [−0.005795, 0.011946] |

Only two of the [40 intervals](summary.json) lay strictly above zero. Both concerned UPCLASS. G5 exceeded the fixed rule by 0.028519 [0.004353, 0.054684] and unconditional retention by 0.034518 [0.002578, 0.067890]. On that same task G5 fell behind simple pooling of the observed groups by 0.011399 [difference −0.026647 to −0.001592]. The difference was −0.011068 [−0.024223, −0.002751] when averaging both orientations. The other interval entirely below zero concerned withdrawal on 2020 citations.

## Does accurate feedback help create a better revision from the same parent?

For each path, a sibling revision received reassigned terminal outcomes while keeping its parent's earlier actions, trial observations and total errors within each action fixed. Score each submitted rule before acceptance. This isolates the immediate effect of access to the more accurate table, including any accompanying change in displayed expected savings. It does not separate the contribution of each table field or the variation between two model draws.

| Accurate minus sibling | G2 | G3 | G4 | G5 | G5 minus G2, adjusted interval |
|---|---:|---:|---:|---:|---|
| 2021 | −0.000769 | 0.000099 | 0.000042 | 0.001497 | 0.002266 [−0.006484, 0.019319] |
| 2020 | −0.000179 | −0.000095 | −0.001768 | −0.000229 | −0.000050 [−0.007161, 0.008997] |
| UPCLASS | −0.000458 | −0.003903 | 0.004425 | 0.000035 | 0.000493 [−0.006466, 0.007353] |
| GO | −0.000358 | −0.003860 | 0.003666 | 0.000217 | 0.000575 [−0.006131, 0.007811] |

No local advantage increased at every step. All four G5 contrasts with a sibling included zero after adjustment. The parent, prior data and error patterns also change with generation. These comparisons cannot establish whether a later editor would create a better upgrade starting with the same unobserved target and identical feedback.

## When did trial or withdrawal hurt?

| G5 policy or intervention | 2021 | 2020 | UPCLASS | GO |
|---|---:|---:|---:|---:|
| Always refuse | 0 | 0 | 0 | 0 |
| Always retain | 0.035875 | 0.056105 | 0.002472 | 0.007342 |
| History only | 0.019155 | 0.035579 | 0.048545 | 0.042457 |
| Equal pooling of groups | 0.021172 | 0.035579 | 0.048389 | 0.043906 |
| Fixed rule | 0.042622 | 0.028568 | 0.008470 | 0.011616 |
| Remove the two option terms | 0.031426 | 0.030717 | 0.040628 | 0.038975 |
| Continue all admitted trials | 0.031358 | 0.044885 | 0.032158 | 0.032559 |
| Saving from refusing, given the continuation rule | −0.001091 | −0.002098 | 0.016200 | 0.018298 |
| Saving from withdrawal over continuing | −0.004150 | −0.012995 | 0.004832 | 0.002061 |
| Saving over withdrawing the same number at random | 0.001064 | 0.001806 | 0.008345 | 0.004438 |

The last three rows measure distinct counterfactual differences. They are not additive. On 2020 citations G5 outperformed random withdrawal at the observed frequency but lost 0.012995 relative to continuing the same trials [signed difference −0.024693 to −0.003638]. The method could identify relatively less attractive trials while withdrawing alternatives that still had positive value.

### Terminal errors in G5

Cells give the number with the wrong terminal sign out of all actions of that type, followed by terminal ties in parentheses. A beneficial terminal outcome counts against refusal or withdrawal. A harmful one counts against acceptance. A tie is never an error. The trial itself also contributes to retrieval credit. These repeated decisions share the same packets and procedures.

| Panel | Refusal | Withdrawal | Acceptance |
|---|---:|---:|---:|
| 2021 | 370 / 1,666 (897) | 312 / 800 (200) | 573 / 1,566 (319) |
| 2020 | 251 / 1,068 (666) | 294 / 539 (151) | 199 / 1,273 (227) |
| UPCLASS | 2,067 / 12,931 (7,645) | 1,312 / 4,286 (1,354) | 3,189 / 12,735 (4,321) |
| GO | 1,345 / 7,715 (4,326) | 951 / 3,192 (1,165) | 2,328 / 9,253 (3,653) |

## Can later supervisors choose among the same revisions?

Within each judging path, every checkpoint and control in the [supplementary comparison](TARGETS.md) evaluated the same proposed changes and development evidence from the other eleven paths. Each judge evaluates 132 logical choices. A refusal or withdrawal retains the parent and yields zero terminal change. These returns exclude development trial costs. The [complete results](targets.json) retain the 144 assigned revision slots, repeat the analysis on 128 distinct requests with equal weight per target path, and give single-deletion ranges.

| Judge | 2021 | 2020 | UPCLASS | GO |
|---|---:|---:|---:|---:|
| G1 | −0.0020351 | 0.0007972 | −0.0005876 | −0.0015313 |
| G2 | −0.0020288 | 0.0008280 | −0.0006096 | −0.0015367 |
| G3 | −0.0020465 | 0.0008176 | −0.0005949 | −0.0015205 |
| G4 | −0.0020013 | 0.0007744 | −0.0004558 | −0.0013786 |
| G5 | −0.0019955 | 0.0006920 | −0.0004218 | −0.0012859 |
| G5 reassigned | −0.0019579 | 0.0008015 | −0.0005783 | −0.0014280 |
| Fixed | −0.0015431 | 0.0006308 | −0.0003897 | −0.0011875 |
| Equal packet weights | −0.0018512 | 0.0008653 | −0.0004751 | −0.0012923 |
| Original choice | −0.0024367 | 0.0008366 | −0.0005770 | −0.0014055 |
| Always accept | −0.0037040 | 0.0009176 | −0.0013646 | −0.0031231 |

On both category panels G5 reduced the loss relative to G1 and G3 under both weighting schemes. The G5 minus G1 advantage stayed positive on removing any one judging path, target path or assessment packet. Retaining all original parents would still have done better. On 2021 citations the G5 minus G1 difference of 0.00003963 nearly vanished after removing shared calls (−0.000000013). On 2020 citations G5 had positive return but fell behind G1 and G3. None passed the supplementary criterion.

In the 1,584 logical judge and revision combinations the number of refusals fell from 601 to 467, withdrawals rose from 172 to 321 and acceptances fell from 811 to 796. An action can be beneficial on some assessment packets and harmful on others. The denominators for terminal errors and ties thus multiply the respective action counts by the number of packets.

[Post hoc analysis of when upgrades failed](mechanism.md) · [Validation](VALIDATION.md) · [Scope and competing explanations](INTERPRETATION.md)
