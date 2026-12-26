# Recalibration improved direct ranking choices on average but did not improve admission decisions

The active generator's mean gain from calibration increased from −0.00133 points at G1 to 0.58287 at G5. This result alone does not establish a growing ability to improve. All 12 adjusted intervals included zero. At the final checkpoint a simple empirical optimizer had lower mean direct loss, and the state condition had lower mean loss for decisions to replace a rule.

The external assessment used 44 pairs of disjoint groups of 2024 protein reviews. Each direction calibrated on one group and scored the selected rule on the other. Paired directions were averaged. The previous study supplied all 78 candidate changes for evaluating decisions to replace rules. The individual comparisons reuse the same six learning paths, proposal bank and title-ranking methods.

## What the gain measures

The active condition's calibrated direct loss decreased by 0.59394 points between G1 and G5. Its uncalibrated seed loss also decreased by 0.00974 points. The difference gives a 0.58420-point increase in the gain from calibration, with an adjusted interval of [−0.96736, 2.13577]. Against the frozen condition, the active arm's gain rose by an additional 0.27328 points. A worse G5 seed in the active arm accounted for 0.19733 of this difference. The other 0.07595 reflects lower loss after calibration. This latter difference changed sign in the single-path deletion check.

Direct performance improved through G4 and then deteriorated by 0.00307 points. The historical rule actually used after the G5 audit had mean loss 2.81211 without external recalibration. In the same condition, substitution loss rose from 0.23243 at G1 to 0.26743 at G5. At G5, state loss minus active loss was −0.03822 points, with an adjusted interval of [−0.14142, 0.06497]. The direct and substitution decisions address different outcomes.

An exploratory decomposition follows only the replacements actually made. Two paths first admitted a generator after G1, path 5 at G2 and path 2 at G4. These steps contributed 0.41432 points of the 0.59394-point decrease in mean direct loss from G1 to G5 (69.8%). The six changes to previously admitted generators accounted for 0.17963 points. Across those same six changes, substitution loss increased by 0.01813 points. The only change at G5 occurred on path 2. Gains from calibration on this path fell short of the increase in its starting loss.

The [proposal record](offers.json) also permits a retrospective comparison of each proposal with its recalibrated parent. On external direct loss, all seven rejected proposals and five of eight withdrawals would have improved on the parent. Two of eleven accepted proposals did worse. The other four active slots timed out. The external labels were unavailable at admission, and these comparisons cannot identify the path that any discarded alternative would have taken.

## Does the direction of search improve?

When all directions were evaluated around the same G0 seed, using the first admitted direction produced G5 loss of 2.38477. Allowing later direction changes yielded 3.00265. Relative to G1, first access to a search on additional paths reduced loss by 0.29575 points, and subsequent direction changes increased loss by 0.61787 points. The net change was an increase of 0.32213 points. The fixed gate-only search reached 1.96545. These exploratory comparisons hold the starting point constant. They cannot reproduce the learning trajectory that would have followed a different admission decision.

The [complete proposal record](offers.json) includes rejected and withdrawn proposals and counts failed slots at the parent. At G5 the recalibrated proposals in active averaged 2.13370 in direct loss, compared with 2.08352 for their parents and 2.08660 for the generators retained. Selection recovered 0.04710 points relative to indiscriminate replacement, leaving a small loss relative to the parent. One proposal continued, one was declined, three were withdrawn and one request failed.

## Exposure and time limits

Toggling cost assignment while holding each active path fixed would change 19 of the 24 post-G1 prompts. The actual active and frozen trajectories differed in 22 prompts. The two matched prompts at G2 produced different proposed programs yet led to the same retained rules within each pair. Later differences also reflect a history of prior model sampling and decisions.

Seven requests timed out, four under active feedback and three under frozen feedback. Only path 4 remained complete in both arms through G5. On that single path the active arm's direct loss exceeded frozen by 0.02182 points, reversing the all-path mean comparison. Loss for deciding whether to replace a rule was lower by 0.05556 points on that path. This descriptive completeness check cannot repair selective delivery failures. All primary estimates include the timeouts and use the prespecified fallback.

## Calibrated loss and adaptation by generation

### Decisions to replace a rule

| Condition | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Active | 0.23578 | 0.23243 | 0.25473 | 0.25050 | 0.25286 | 0.26743 |
| Frozen | 0.23578 | 0.23243 | 0.25473 | 0.28155 | 0.28109 | 0.26206 |
| State | 0.23578 | 0.23243 | 0.23119 | 0.23119 | 0.23119 | 0.22921 |
| Empirical | 0.26092 | 0.26092 | 0.26092 | 0.26092 | 0.26092 | 0.26092 |
| G0 | 0.23578 | 0.23578 | 0.23578 | 0.23578 | 0.23578 | 0.23578 |

### Direct ranking decisions

| Condition | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Active | 3.29012 | 2.68054 | 2.33363 | 2.29657 | 2.08352 | 2.08660 |
| Frozen | 3.29012 | 2.68054 | 2.33363 | 2.46280 | 2.33730 | 2.16255 |
| State | 3.29012 | 2.68054 | 2.47683 | 2.47683 | 2.47683 | 2.27343 |
| Empirical | 1.56183 | 1.56183 | 1.56183 | 1.56183 | 1.56183 | 1.56183 |
| G0 | 3.29012 | 3.29012 | 3.29012 | 3.29012 | 3.29012 | 3.29012 |

### Gain from calibration

| Condition | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Active | 0.00000 | -0.00133 | 0.36459 | 0.40246 | 0.47827 | 0.58287 |
| Frozen | 0.00000 | -0.00133 | 0.36459 | 0.28558 | 0.34978 | 0.30959 |
| State | 0.00000 | -0.00133 | 0.20794 | 0.20794 | 0.20794 | 0.20745 |
| Empirical | 1.72829 | 1.72829 | 1.72829 | 1.72829 | 1.72829 | 1.72829 |
| G0 | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

### Historical rule without recalibration

| Condition | G0 | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|---:|
| Active | 3.29012 | 2.67921 | 2.70488 | 2.65952 | 2.44494 | 2.81211 |
| Frozen | 3.29012 | 2.67921 | 2.70488 | 2.73413 | 2.83661 | 2.43059 |
| State | 3.29012 | 2.67921 | 2.70061 | 2.88434 | 2.69529 | 2.47505 |
| Empirical | 3.29012 | 3.29012 | 3.10219 | 2.92047 | 2.45138 | 2.63161 |
| G0 | 3.29012 | 3.29012 | 3.29012 | 3.29012 | 3.29012 | 3.29012 |

## Prespecified contrasts

Positive differences favor the active arm. The last three estimates concern changes in the gain from calibration. Each removal range is the range of estimates after omitting one chain or one group pair.

| Outcome | Difference | Adjusted 95% interval | Omit chain | Omit pair |
|---|---:|---:|---:|---:|
| Substitution vs frozen | -0.00538 | [-0.11768, 0.10693] | [-0.01756, 0.01516] | [-0.00604, -0.00466] |
| Substitution vs state | -0.03822 | [-0.14142, 0.06497] | [-0.04660, -0.02323] | [-0.04010, -0.03500] |
| Substitution vs empirical | -0.00652 | [-0.10310, 0.09006] | [-0.01491, 0.00820] | [-0.00806, -0.00520] |
| Substitution vs G0 | -0.03166 | [-0.13132, 0.06800] | [-0.04005, -0.01694] | [-0.03325, -0.02867] |
| Direct vs frozen | 0.07595 | [-0.61277, 0.76467] | [-0.04687, 0.15814] | [0.07043, 0.07869] |
| Direct vs state | 0.18683 | [-0.47577, 0.84944] | [0.11160, 0.29288] | [0.17908, 0.19846] |
| Direct vs empirical | -0.52476 | [-1.88925, 0.83972] | [-0.64083, -0.28406] | [-0.54136, -0.51334] |
| Direct vs G0 | 1.20353 | [-0.17677, 2.58382] | [1.08746, 1.44423] | [1.18363, 1.21923] |
| Direct vs G1 | 0.59394 | [-0.74176, 1.92965] | [0.35596, 0.71273] | [0.58259, 0.60600] |
| Gain change vs frozen | 0.27328 | [-0.66596, 1.21251] | [0.13701, 0.39494] | [0.26089, 0.27874] |
| Gain change vs state | 0.37542 | [-1.72933, 2.48017] | [0.06020, 0.67407] | [0.36381, 0.38142] |
| Gain change since G1 | 0.58420 | [-0.96736, 2.13577] | [0.31124, 0.70105] | [0.57460, 0.59219] |

## Where the search gain arose

The first two columns preserve the retained seed. All other columns use the same starting rule. First uses the first admitted direction throughout subsequent generations. Current uses the direction retained at the end of each generation. The two single-parameter searches provide fixed benchmarks. Lower values indicate less loss.

| Active | Seed | Calibrated | G0 | First | Current | Gate only | Carry only |
|---|---:|---:|---:|---:|---:|---:|---:|
| G0 | 3.29012 | 3.29012 | 3.29012 | 3.29012 | 3.29012 | 1.96545 | 3.24551 |
| G1 | 2.67921 | 2.68054 | 3.29012 | 2.68052 | 2.68052 | 1.96545 | 3.24551 |
| G2 | 2.69822 | 2.33363 | 3.29012 | 2.68052 | 2.59068 | 1.96545 | 3.24551 |
| G3 | 2.69903 | 2.29657 | 3.29012 | 2.68052 | 2.80653 | 1.96545 | 3.24551 |
| G4 | 2.56179 | 2.08352 | 3.29012 | 2.38477 | 2.70612 | 1.96545 | 3.24551 |
| G5 | 2.66947 | 2.08660 | 3.29012 | 2.38477 | 3.00265 | 1.96545 | 3.24551 |

## Development and exposure

Each generation includes six paths. Refit counts a change in the incumbent before considering the proposal. New search counts replaced generators. Attribution counts how often changing the accounting rule alone on the same active path would change the model input. Distinct compares actual prompts in the active and frozen arms, including any previous divergence.

| Active | Accept | Reject | Withdraw | Failed | Refit | New search | Attribution | Distinct |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G1 | 3 | 2 | 1 | 0 | 0 | 3 | 0 | 0 |
| G2 | 2 | 2 | 2 | 0 | 3 | 2 | 4 | 4 |
| G3 | 3 | 1 | 0 | 2 | 2 | 3 | 5 | 6 |
| G4 | 2 | 1 | 2 | 1 | 3 | 2 | 5 | 6 |
| G5 | 1 | 1 | 3 | 1 | 3 | 1 | 5 | 6 |

## Model usage

The first six calls are counted once. Input includes cached tokens and output includes reasoning tokens. Missing counts are excluded from the sums.

| Condition | Calls | Input | Cached | Output | Reasoning | Known total | Missing totals |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shared | 6 | 87,516 | 26,112 | 9,736 | 8,666 | 97,252 | 0 |
| Active | 24 | 304,193 | 165,504 | 124,103 | 120,203 | 428,296 | 4 |
| Frozen | 24 | 319,233 | 182,784 | 111,099 | 106,921 | 430,332 | 3 |
| State | 24 | 350,942 | 248,064 | 42,704 | 38,515 | 393,646 | 0 |
| All | 78 | 1,061,884 | 622,464 | 287,642 | 274,305 | 1,349,526 | 7 |
