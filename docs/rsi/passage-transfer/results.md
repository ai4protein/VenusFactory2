# Higher trial admission outweighed the value of withdrawal on held-out literature judgments

On 36 TREC 2007 topics, mean opportunity loss increased at each transition after G1, from 0.18488 to 0.20579 percentage points. Removing any one topic or path preserved the direction of change. The adjusted interval for the benefit of G5 over G1 was [−0.14795, 0.10613]. It spans improvement and deterioration. All eight adjusted intervals included zero. The study met the support requirement and failed all three benefit criteria in the [plan](PROTOCOL.md).

## How the decisions changed

The fraction of offers tried increased from 15.38% at G1 to 69.91% at G5. At G5 three of six paths accepted every offer for trial in both supplier directions. Two paths retained a gate of zero. One admitted offers with zero initial gain as well as positive offers. The loss from refusing opportunities declined by 0.06601 points. That saving fell short of the additional 0.04593 points of trial harm, 0.03845 of harmful continuation and 0.00254 of foregone gain after withdrawal.

At each checkpoint, the difference between continuing all trials and applying the fitted review measures the value of withdrawal at the same gate. This difference grew from 0.00140 to 0.00482 points. Over the same interval, loss under forced continuation increased by 0.02434 points. The extra benefit of withdrawal offset 14.1% of that increase. The net loss rose by 0.02091 points.

This decomposition does not identify an improving ability to review evidence. The gate determines the trials available to the fitted review. Within a given calibration fold the same gate supplies the same cases to this cutoff learner. For a fixed gate the fitted x + y rule cannot inherit a different review strategy from a later generator. At G5 the rule using x alone had lower mean loss than the rule using x + y. The adjusted interval for the difference included zero.

## Which trials accounted for the increase?

A [post hoc comparison](attribution.json) held each offer and topic fixed. Every G1 trial was still admitted at G5. Of the 9,187 additional trials, 8,236 had an initial gain of zero and 951 had a negative initial gain. Together they contributed 0.02008 points, or 96.0% of the total increase in loss. Changes in continuation on the 2,592 trials admitted at both checkpoints contributed the remaining 0.00083 points.

The new trials with zero initial gain alone contributed 0.01668 points, or 79.8% of the net increase. Zero denotes an observed tie after rounding. It can reflect insufficient resolution or identical proposals. It need not imply an absence of potential benefit. Keeping the G5 continuation decisions fixed and declining only these extra tied offers would have yielded loss of 0.18911. That retrospective comparison still falls short of the G1 mean of 0.18488. It cannot predict the effects of a revised admission policy on subsequent learning histories.

## Loss by checkpoint

All entries use both supplier directions. Active, frozen, state and empirical use the fitted x + y review. The next three comparisons retain the active gate. Unconditional use bypasses the gate.

| Rule | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Active | 0.184882 | 0.184882 | 0.193391 | 0.195764 | 0.200349 | 0.205790 |
| Frozen | 0.184882 | 0.184882 | 0.193391 | 0.205466 | 0.208735 | 0.208437 |
| State | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 |
| Empirical | 0.201305 | 0.201305 | 0.201305 | 0.201305 | 0.201305 | 0.201305 |
| Continue all trials | 0.186278 | 0.186278 | 0.195645 | 0.199344 | 0.204081 | 0.210614 |
| Fit on x | 0.173928 | 0.173928 | 0.182627 | 0.184560 | 0.191357 | 0.196673 |
| Original review | 0.185741 | 0.186097 | 0.191871 | 0.192519 | 0.197131 | 0.204366 |
| Use every proposal | 0.225474 | 0.225474 | 0.225474 | 0.225474 | 0.225474 | 0.225474 |

## Individual paths

Four paths had higher G5 loss than G1, and two remained unchanged. Of the 24 consecutive changes after G1, five increased loss and 19 were ties. The six paths produced only three distinct vectors of topic losses at G5. The G5 state and G1 active cells were identical. G0 keeps the initial gate and receives the same cutoff calibration.

| Path | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 |
| 2 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.217528 |
| 3 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.212388 | 0.212388 |
| 4 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 | 0.184882 |
| 5 | 0.184882 | 0.184882 | 0.217528 | 0.217528 | 0.217528 | 0.217528 |
| 6 | 0.184882 | 0.184882 | 0.203285 | 0.217528 | 0.217528 | 0.217528 |

## Costs and actions under the active policy

All six paths evaluated the same 2,808 offers across topics. The denominator for the five costs is 16,848 weighted decisions per checkpoint. The value of withdrawal is a separate comparison with forced continuation.

| Step | Tried | Withdrew | Missed trial | Missed final | Trial harm | Harmful continuation | Early withdrawal | Withdrawal value |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G0 | 2592 | 1044 | 0.037105 | 0.077801 | 0.021544 | 0.032514 | 0.015919 | 0.001396 |
| G1 | 2592 | 1044 | 0.037105 | 0.077801 | 0.021544 | 0.032514 | 0.015919 | 0.001396 |
| G2 | 4748 | 923 | 0.036243 | 0.068735 | 0.032635 | 0.040882 | 0.014897 | 0.002255 |
| G3 | 7344 | 1150 | 0.024736 | 0.051867 | 0.048140 | 0.051840 | 0.019181 | 0.003579 |
| G4 | 9403 | 997 | 0.019592 | 0.048456 | 0.054172 | 0.061305 | 0.016824 | 0.003733 |
| G5 | 11779 | 1050 | 0.013408 | 0.035490 | 0.067470 | 0.070967 | 0.018455 | 0.004824 |

## Paired comparisons

The benefit is comparator loss minus active G5 loss. Intervals use the prespecified eight-comparison adjustment. Omission ranges give the minimum and maximum point estimates after deleting a single topic or learning path.

| Comparator | Benefit | Adjusted 95% interval | Omit topic | Omit path |
|---|---:|---:|---:|---:|
| G1 active | -0.020907 | [-0.147945, 0.106131] | [-0.035577, -0.005904] | [-0.025089, -0.018559] |
| Frozen | 0.002647 | [-0.031453, 0.036748] | [-0.000308, 0.004310] | [-0.002606, 0.005783] |
| State | -0.020907 | [-0.147945, 0.106131] | [-0.035577, -0.005904] | [-0.025089, -0.018559] |
| Continue all trials | 0.004824 | [-0.043006, 0.052654] | [0.001116, 0.011162] | [0.004200, 0.005510] |
| Fit on x | -0.009117 | [-0.041241, 0.023007] | [-0.012066, -0.005406] | [-0.011404, -0.008600] |
| Original review | -0.001424 | [-0.049616, 0.046769] | [-0.006072, 0.003962] | [-0.003941, 0.001949] |
| Use every proposal | 0.019684 | [-0.101056, 0.140424] | [0.008413, 0.034073] | [0.015502, 0.022032] |
| Empirical | -0.004485 | [-0.085006, 0.076037] | [-0.012796, 0.002064] | [-0.008666, -0.002137] |

## Information and dependence

Of 2,808 terminal observations across the 36 topics, 376 favored a proposed change, 368 favored the parent and 2,064 were ties. Each direction of change occurred on 21 topics. Seventeen topics showed both, and 11 showed neither. The same offers and topic outcomes recur across paths. The intervals condition on the available suppliers and calibration sample. They do not include the uncertainty of learning from an entirely different history.

Two exploratory checks qualify the withdrawal result. Among trials already admitted, the withdrawal fraction decreased from 40.28% to 8.91%. Dividing withdrawal value by trial frequency gave 0.00907 and 0.00690 points per trial at G1 and G5, respectively. Removing one topic at a time gave changes in the original per-offer withdrawal value from −0.00032 to 0.00973 points. The direction is sensitive to both the denominator and topic composition.

The task measures choices made when ranking titles for questions with judged passages. It does not assess the quality of a scientific discovery. See the [verification record](validation.md) and [complete paired outcomes](results.json).
