# Consequences of retaining a different incumbent

This [exploratory analysis](CONTINUATION.md) followed the [calendar study](RESULTS.md). It uses the same six lines, all five annual panels and the actual proposal sequence. No additional writer or question contributes to the analysis. The proposals would plausibly have changed if earlier decisions had changed.

## Comparison with perfect knowledge of the current round

Two hindsight comparisons separate the accuracy of a single decision from the consequences of choosing a different incumbent. The first maximizes each round's recovered citations without regard to later rounds. If several actions tie, the path can depend on which is taken. The second maximizes the total over all five rounds. Each method must assign the preliminary window to its incumbent. A missed submission always leaves that incumbent in place. In a different path the same proposal may become a duplicate. Each row below sums six paths sharing the same 10,400 scheduled positions per line.

| Feedback | Observed | Keep start | Retain each available proposal | Current best with ties (range) | Full optimum | Beyond best tie | Full loss | Immediate loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Linked | 12102 | 12036 | 12137 | 12189 to 12191 | 12194 | 3 | 92 | 78 |
| Concealed | 12100 | 12036 | 12121 | 12146 to 12146 | 12150 | 4 | 50 | 46 |
| Reassigned | 12112 | 12036 | 12134 | 12162 to 12163 | 12170 | 7 | 58 | 46 |
| Fresh | 12065 | 12036 | 12076 | 12114 to 12117 | 12122 | 5 | 57 | 55 |

The full optimum exceeded the best tie resolution in the linked arm by 3 hits in 62,400 scheduled slots. All three came from line 5 (lines are numbered from zero). Omitting one line at a time gave an excess of 0 to 0.0058 hits per hundred. Starting at G2 with the observed incumbent after G1 left the excess unchanged at 3 hits in 38,400 slots. The always-retain path outscored the observed assignments in each arm. That comparison fixes all subsequent proposals even if a counterfactual decision would change their feedback.

Full loss compares the optimum with the actual path. Immediate loss adds hindsight losses at the observed states, ignoring changes of future incumbent. The two losses use different objectives. Their difference is not the gain from a longer planning horizon. For example, in the linked arm the losses differ by 14 hits and the optimum exceeds the best current-round maximizer by only 3.

## Decisions whose evaluation changed

| Feedback | Trial | Installation | Retention | Missed trial | Harmful trial | Missed installation | Harmful installation | Wrong restoration | Missed restoration |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Linked | 0/30 | 2/24 | 0/16 | 34 to 40 | 2 to 2 | 24 to 30 | 10 to 10 | 1 to 1 | 7 to 9 |
| Concealed | 0/29 | 0/18 | 0/17 | 25 to 27 | 0 to 0 | 5 to 7 | 7 to 5 | 5 to 7 | 4 to 4 |
| Reassigned | 0/30 | 1/23 | 2/20 | 26 to 31 | 2 to 2 | 13 to 14 | 3 to 4 | 0 to 0 | 2 to 7 |
| Fresh | 0/30 | 0/21 | 2/15 | 21 to 21 | 9 to 9 | 5 to 6 | 14 to 9 | 2 to 7 | 4 to 5 |

The three fractions count strict sign reversals among reached votes. The last six columns pair each immediate error cost with its continuation-aware cost in hits. The diagnostic counts votes involving a tie separately. In the linked arm one trial vote went from tied to unequal. One trial, one installation and one retention vote went from unequal to tied.

Two linked G3 decisions illustrate why the distinction matters. Both proposals were withdrawn after trial. For line 3 the advantage of installing changed from -1 to +4 once the subsequent incumbent mattered. For line 5 it changed from +2 to -2. The first withdrawal lost a future opportunity. The second avoided a future loss. The calculation assigns optimal later choices in both branches. Neither observation establishes whether a real reviewer could predict that difference.

## Effect of weighting

Averaging the five annual rates gives the small last panel more influence per question. The full optimum's increment over the best tie resolution changed accordingly. Values below are extra hits per hundred, rounded independently. The range omits one receiving line at a time from the five-year equal-weight calculation.

| Arm | All slots | Equal years | Equal years range | G2 to G5 slots | G2 to G5 equal years |
|---|---:|---:|---:|---:|---:|
| Linked | 0.0048 | 0.0752 | 0.0405 to 0.0877 | 0.0078 | 0.0326 |
| Concealed | 0.0064 | 0.0774 | 0.0600 to 0.0861 | 0.0104 | 0.0151 |
| Reassigned | 0.0112 | 0.1040 | 0.0832 to 0.1222 | 0.0182 | 0.0529 |
| Fresh | 0.0080 | 0.0938 | 0.0763 to 0.1053 | 0.0130 | 0.0316 |

With equal years, linked installation reversals rose to 6 of 24 and retention reversals to 8 of 16. The decision of whether to call an installation a mistake depends on the objective. Neither weighting supplies additional independent paths or identifies a causal effect of receiving feedback.

## Replay

Follow the [environment setup](README.md) and run this command in the study directory with a new output directory.

```sh
python -B -W error carryover.py measurements forward.json tables
```

The [accounting implementation](../../../src/agent/scientist/evidence_lab/continuation.py) checks dominance and exact reconciliation of the six reached losses with the total path shortfall. The [adapter](carryover.py) verifies the logged parents, installations, assignments and immediate costs against the public measurements. The output includes 96 path summaries and 432 round records. Equal-year entries use scaled integer numerators. Divide by the corresponding scaled slot count before reporting rates. The shared G1 is represented within each path and should only count once when counting requests.
