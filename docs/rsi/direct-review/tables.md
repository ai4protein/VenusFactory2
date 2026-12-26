# Numerical supplement for the two citation cohorts

Loss and savings are percentage points per period. Positive savings favor the learning arm. A row of the first table counts one request once even if multiple arms used the result. Action counts in the second table use logical slots.

## Delivery

| Generation | Requests | Invalid or failed | Observed input | Observed output | Observed total | Total missing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 6 | 0 | 88042 | 8366 | 96408 | 0 |
| G2 | 15 | 0 | 221133 | 59133 | 280266 | 0 |
| G3 | 17 | 6 | 162532 | 39582 | 202114 | 6 |
| G4 | 18 | 7 | 162624 | 36419 | 199043 | 7 |
| G5 | 19 | 8 | 163645 | 42948 | 206593 | 8 |

| Arm | Initialize | Accept | Reject | Rollback | Failed | Observed tokens with sharing | Total missing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fixed | 6 | 4 | 8 | 1 | 11 | 364001 | 11 |
| learn | 6 | 3 | 6 | 3 | 12 | 342099 | 12 |
| reset | 6 | 3 | 8 | 6 | 7 | 448181 | 7 |
| state | 6 | 6 | 9 | 9 | 0 | 488352 | 0 |

The token column above counts a shared response in each recipient. These rows are not additive. A failed request has no usable proposal. The prior program remains eligible under the assigned arm.

## Loss by checkpoint

| Year and endpoint | G0 | G1 | G2 | G3 | G4 | G5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 ranking all | 3.225694 | 3.225694 | 3.225694 | 3.225694 | 3.225694 | 3.225694 |
| 2023 ranking calibrated | 1.797840 | 1.797840 | 1.797840 | 1.797840 | 1.797840 | 1.797840 |
| 2023 ranking common_fixed | 2.376157 | 1.790895 | 1.796232 | 1.898984 | 1.898984 | 1.990291 |
| 2023 ranking common_learn | 2.376157 | 1.790895 | 1.790316 | 1.875514 | 1.881430 | 1.881430 |
| 2023 ranking common_reset | 2.376157 | 1.790895 | 1.790316 | 1.876093 | 1.796811 | 1.790895 |
| 2023 ranking common_state | 2.376157 | 1.790895 | 1.884259 | 2.041988 | 2.041988 | 2.041988 |
| 2023 ranking continue | 2.397762 | 1.802083 | 1.802083 | 1.802083 | 1.802148 | 1.802148 |
| 2023 ranking empirical | 2.276235 | 2.276235 | 2.276235 | 2.276235 | 2.276235 | 2.276235 |
| 2023 ranking fixed | 2.376157 | 1.785108 | 1.784915 | 1.784915 | 1.784915 | 1.784851 |
| 2023 ranking learn | 2.376157 | 1.785108 | 1.785108 | 1.783501 | 1.782022 | 1.782022 |
| 2023 ranking none | 3.162423 | 3.162423 | 3.162423 | 3.162423 | 3.162423 | 3.162423 |
| 2023 ranking nonstrict | 2.265046 | 2.265046 | 2.265046 | 2.265046 | 2.265046 | 2.265046 |
| 2023 ranking prior4 | 1.797840 | 1.797840 | 1.797840 | 1.797840 | 1.797840 | 1.797840 |
| 2023 ranking prior_only | 1.984182 | 1.984182 | 1.984182 | 1.984182 | 1.984182 | 1.984182 |
| 2023 ranking reset | 2.376157 | 1.785108 | 1.785108 | 1.783501 | 1.783629 | 1.785108 |
| 2023 ranking state | 2.376157 | 1.785108 | 1.784208 | 1.782729 | 1.782729 | 1.782729 |
| 2023 ranking strict | 2.376157 | 2.376157 | 2.376157 | 2.376157 | 2.376157 | 2.376157 |
| 2023 supervisor all | 0.016931 | 0.016931 | 0.016931 | 0.016931 | 0.016931 | 0.016931 |
| 2023 supervisor fixed | 0.016533 | 0.016533 | 0.016533 | 0.016533 | 0.016533 | 0.016533 |
| 2023 supervisor learn | 0.016533 | 0.016516 | 0.016485 | 0.016587 | 0.016580 | 0.016580 |
| 2023 supervisor none | 0.015627 | 0.015627 | 0.015627 | 0.015627 | 0.015627 | 0.015627 |
| 2023 supervisor reset | 0.016533 | 0.016516 | 0.016485 | 0.016618 | 0.016509 | 0.016516 |
| 2023 supervisor state | 0.016533 | 0.016516 | 0.016394 | 0.016376 | 0.016376 | 0.016376 |
| 2022 ranking all | 3.285840 | 3.285840 | 3.285840 | 3.285840 | 3.285840 | 3.285840 |
| 2022 ranking calibrated | 1.870610 | 1.870610 | 1.870610 | 1.870610 | 1.870610 | 1.870610 |
| 2022 ranking common_fixed | 2.424968 | 1.863160 | 1.868215 | 1.963069 | 1.963069 | 2.051937 |
| 2022 ranking common_learn | 2.424968 | 1.863160 | 1.861830 | 1.937660 | 1.944045 | 1.944045 |
| 2022 ranking common_reset | 2.424968 | 1.863160 | 1.861830 | 1.938990 | 1.869546 | 1.863160 |
| 2022 ranking common_state | 2.424968 | 1.863160 | 1.950365 | 2.088987 | 2.088987 | 2.088987 |
| 2022 ranking continue | 2.435345 | 1.873271 | 1.873271 | 1.875532 | 1.875333 | 1.875333 |
| 2022 ranking empirical | 2.296456 | 2.296456 | 2.296456 | 2.296456 | 2.296456 | 2.296456 |
| 2022 ranking fixed | 2.424968 | 1.863160 | 1.861098 | 1.861098 | 1.861098 | 1.864158 |
| 2022 ranking learn | 2.424968 | 1.863160 | 1.863160 | 1.863359 | 1.862428 | 1.862428 |
| 2022 ranking none | 3.204023 | 3.204023 | 3.204023 | 3.204023 | 3.204023 | 3.204023 |
| 2022 ranking nonstrict | 2.292864 | 2.292864 | 2.292864 | 2.292864 | 2.292864 | 2.292864 |
| 2022 ranking prior4 | 1.870610 | 1.870610 | 1.870610 | 1.870610 | 1.870610 | 1.870610 |
| 2022 ranking prior_only | 2.019875 | 2.019875 | 2.019875 | 2.019875 | 2.019875 | 2.019875 |
| 2022 ranking reset | 2.424968 | 1.863160 | 1.863160 | 1.863359 | 1.862229 | 1.863160 |
| 2022 ranking state | 2.424968 | 1.863160 | 1.863825 | 1.863492 | 1.863492 | 1.863492 |
| 2022 ranking strict | 2.424968 | 2.424968 | 2.424968 | 2.424968 | 2.424968 | 2.424968 |
| 2022 supervisor all | 0.013224 | 0.013224 | 0.013224 | 0.013224 | 0.013224 | 0.013224 |
| 2022 supervisor fixed | 0.015429 | 0.015429 | 0.015429 | 0.015429 | 0.015429 | 0.015429 |
| 2022 supervisor learn | 0.015429 | 0.014691 | 0.014505 | 0.014689 | 0.014997 | 0.014997 |
| 2022 supervisor none | 0.016864 | 0.016864 | 0.016864 | 0.016864 | 0.016864 | 0.016864 |
| 2022 supervisor reset | 0.015429 | 0.014691 | 0.014505 | 0.014875 | 0.014999 | 0.014691 |
| 2022 supervisor state | 0.015429 | 0.014691 | 0.015012 | 0.014605 | 0.014605 | 0.014605 |

## All planned contrasts

Each interval uses the planned t multiplier for 30 comparisons. The common-start rows use the common-start G5 reference. The other contrasts use the ordinary G5 reference. The rightmost column is a descriptive replay that removes every proposal in a path and round where any arm lacked a usable response.

| Year and comparator | Savings | Low | High | Synchronized savings |
| --- | ---: | ---: | ---: | ---: |
| 2023 ranking calibrated | 0.015818 | -0.032829 | 0.064465 | 0.014339 |
| 2023 ranking common_g1 | -0.090535 | -0.610881 | 0.429811 | -0.084619 |
| 2023 ranking common_reset | -0.090535 | -0.610881 | 0.429811 | -0.084619 |
| 2023 ranking fixed | 0.002829 | -0.016559 | 0.022217 | 0.001415 |
| 2023 ranking g1 | 0.003086 | -0.012988 | 0.019161 | 0.001608 |
| 2023 ranking late | 0.001479 | -0.009291 | 0.012249 | 0.000000 |
| 2023 ranking nonstrict | 0.483025 | 0.211890 | 0.754159 | 0.481546 |
| 2023 ranking prior4 | 0.015818 | -0.032829 | 0.064465 | 0.014339 |
| 2023 ranking reset | 0.003086 | -0.012988 | 0.019161 | 0.001608 |
| 2023 ranking state | 0.000707 | -0.026955 | 0.028370 | -0.000257 |
| 2023 supervisor all | 0.000350 | -0.010194 | 0.010895 | 0.000343 |
| 2023 supervisor g0 | -0.000047 | -0.001791 | 0.001697 | -0.000054 |
| 2023 supervisor g1 | -0.000065 | -0.001245 | 0.001115 | -0.000072 |
| 2023 supervisor reset | -0.000065 | -0.001245 | 0.001115 | -0.000072 |
| 2023 supervisor state | -0.000204 | -0.001709 | 0.001301 | -0.000193 |
| 2022 ranking calibrated | 0.008182 | -0.028115 | 0.044479 | 0.007250 |
| 2022 ranking common_g1 | -0.080885 | -0.545220 | 0.383449 | -0.074500 |
| 2022 ranking common_reset | -0.080885 | -0.545220 | 0.383449 | -0.074500 |
| 2022 ranking fixed | 0.001729 | -0.014773 | 0.018232 | -0.002262 |
| 2022 ranking g1 | 0.000732 | -0.011731 | 0.013194 | -0.000200 |
| 2022 ranking late | 0.000931 | -0.007639 | 0.009501 | 0.000000 |
| 2022 ranking nonstrict | 0.430436 | 0.147285 | 0.713587 | 0.429505 |
| 2022 ranking prior4 | 0.008182 | -0.028115 | 0.044479 | 0.007250 |
| 2022 ranking reset | 0.000732 | -0.011731 | 0.013194 | -0.000200 |
| 2022 ranking state | 0.001064 | -0.026929 | 0.029058 | 0.000399 |
| 2022 supervisor all | -0.001773 | -0.012950 | 0.009403 | -0.001466 |
| 2022 supervisor g0 | 0.000432 | -0.001807 | 0.002671 | 0.000740 |
| 2022 supervisor g1 | -0.000306 | -0.003076 | 0.002464 | 0.000002 |
| 2022 supervisor reset | -0.000306 | -0.003076 | 0.002464 | 0.000002 |
| 2022 supervisor state | -0.000392 | -0.002588 | 0.001804 | 0.000323 |

## Supervisor action errors

The first three counts classify decisions by the sign of terminal gain. Feasible regret compares the chosen action with the best of zero, B and B+C. Trial rate excludes A ties. The final column gives savings against rejecting all offers. Offer counts repeat documents, shared proposals and suppliers.

| Year and checkpoint | False rejection | Harmful acceptance | Wrong withdrawal | Feasible regret | Nonzero A trials / offers | Savings vs reject |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 g1 | 1227 | 821 | 607 | 0.014406 | 2755 / 4715 | -0.000889 |
| 2023 g2 | 1046 | 872 | 736 | 0.014375 | 2755 / 4715 | -0.000858 |
| 2023 g3 | 1215 | 827 | 619 | 0.014478 | 2755 / 4715 | -0.000960 |
| 2023 g4 | 1453 | 809 | 427 | 0.014471 | 2590 / 4715 | -0.000953 |
| 2023 g5 | 1453 | 809 | 427 | 0.014471 | 2590 / 4715 | -0.000953 |
| 2022 g1 | 1395 | 883 | 415 | 0.013062 | 2350 / 5030 | 0.002173 |
| 2022 g2 | 1282 | 910 | 469 | 0.012876 | 2350 / 5030 | 0.002359 |
| 2022 g3 | 1390 | 884 | 417 | 0.013060 | 2350 / 5030 | 0.002175 |
| 2022 g4 | 1572 | 848 | 293 | 0.013368 | 2175 / 5030 | 0.001867 |
| 2022 g5 | 1572 | 848 | 293 | 0.013368 | 2175 / 5030 | 0.001867 |

## Dependence on the prior and local fitting

The rotation row averages the 15 nonidentity cyclic shifts of the method indices. Fitting gain is the reduction from the initial value before choosing among the five positions.

| Year and quantity | G0 | G1 | G2 | G3 | G4 | G5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 actual | 2.376157 | 1.785108 | 1.785108 | 1.783501 | 1.782022 | 1.782022 |
| 2023 common | 2.376157 | 1.790895 | 1.790316 | 1.875514 | 1.881430 | 1.881430 |
| 2023 common_fitting_gain | 0.000000 | 0.585262 | 0.585841 | 0.500643 | 0.494727 | 0.494727 |
| 2023 fitting_gain | 0.000000 | 0.000000 | -0.004180 | -0.003601 | -0.005080 | -0.005080 |
| 2023 neutral | 2.376157 | 2.376157 | 2.376157 | 2.376157 | 2.376157 | 2.376157 |
| 2023 rotated | 2.376157 | 2.643656 | 2.643656 | 2.642275 | 2.648174 | 2.648174 |
| 2023 start | 2.376157 | 1.785108 | 1.780928 | 1.779900 | 1.776942 | 1.776942 |
| 2023 zero | 2.376157 | 2.329090 | 2.329090 | 2.329090 | 2.329090 | 2.329090 |
| 2022 actual | 2.424968 | 1.863160 | 1.863160 | 1.863359 | 1.862428 | 1.862428 |
| 2022 common | 2.424968 | 1.863160 | 1.861830 | 1.937660 | 1.944045 | 1.944045 |
| 2022 common_fitting_gain | 0.000000 | 0.561808 | 0.563139 | 0.487308 | 0.480923 | 0.480923 |
| 2022 fitting_gain | 0.000000 | 0.000000 | -0.002594 | -0.002794 | -0.002195 | -0.002195 |
| 2022 neutral | 2.424968 | 2.424968 | 2.424968 | 2.424968 | 2.424968 | 2.424968 |
| 2022 rotated | 2.424968 | 2.680875 | 2.680875 | 2.679252 | 2.685105 | 2.685105 |
| 2022 start | 2.424968 | 1.863160 | 1.860566 | 1.860566 | 1.860233 | 1.860233 |
| 2022 zero | 2.424968 | 2.370291 | 2.370291 | 2.370291 | 2.370291 | 2.370291 |

## Replaying the same proposals

| Year and supervisor | G0 | G1 | G2 | G3 | G4 | G5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 all | 2.376157 | 1.785108 | 1.786201 | 1.778228 | 1.780285 | 1.778678 |
| 2023 fixed | 2.376157 | 1.785108 | 1.785108 | 1.783501 | 1.782022 | 1.782022 |
| 2023 inherit | 2.376157 | 1.785108 | 1.785108 | 1.783501 | 1.782022 | 1.782022 |
| 2023 initial | 2.376157 | 1.785108 | 1.785108 | 1.783501 | 1.782022 | 1.782022 |
| 2022 all | 2.424968 | 1.863160 | 1.862229 | 1.857439 | 1.858238 | 1.858836 |
| 2022 fixed | 2.424968 | 1.863160 | 1.863160 | 1.863359 | 1.862428 | 1.862428 |
| 2022 inherit | 2.424968 | 1.863160 | 1.863160 | 1.863359 | 1.862428 | 1.862428 |
| 2022 initial | 2.424968 | 1.863160 | 1.863160 | 1.863359 | 1.862428 | 1.862428 |

## Removing an entire path

Each range spans six deletions of one target and all offers it provided to other targets. Five target paths and four donors per target remain. These are sensitivity ranges.

| Year and comparator | Minimum saving | Maximum saving |
| --- | ---: | ---: |
| 2023 all | -0.001072 | 0.001463 |
| 2023 g0 | -0.000168 | 0.000294 |
| 2023 g1 | -0.000282 | 0.000020 |
| 2023 reset | -0.000282 | 0.000020 |
| 2023 state | -0.000542 | -0.000050 |
| 2022 all | -0.002469 | -0.000996 |
| 2022 g0 | 0.000226 | 0.000654 |
| 2022 g1 | -0.000597 | 0.000003 |
| 2022 reset | -0.000597 | 0.000003 |
| 2022 state | -0.000609 | -0.000158 |
