# Precision required to study changes in decisions

The [capacity plan](CAPACITY.md) specifies 40 independent components for five rounds, followed by a minimum of 30 independent components for comparing the frozen programs. This is a design minimum for a pilot. The number of well-identified publications in a review and the number of valid readers of a given feedback report do not increase the number of independent review groups.

At the title-matching stage, 118 review families formed 84 components before verification of publication identity. A hypothetical 84 components would leave 44 for assessment. Removal of ineligible records can break links as well as eliminate families, so this is a planning scenario. The [identity check](IDENTITY.md) and [additional audit](RECHECK.md) govern the actual count.

## Sensitivity to the number of comparisons

Use a fixed review effort of 20 percent. The proposed estimand is the difference in the number of listed inclusions found per 100 candidate papers inspected. A difference of two per 100 is the planning effect size. It refers to the difference from zero for each contrast. A true difference of two cannot yield 90 percent power to place the lower bound above two.

Compare changes from the first to third and third to fifth generations. Three comparisons within each interval would give six contrasts. Adding two absolute changes gives eight. These examples describe the precision necessary under a simultaneous-interval design, without assuming the effects are observed. If a comparator has identical values at both endpoints, its difference in changes is identical to the absolute change. The same contrast cannot count twice.

For a normal planning approximation, divide two-sided family error 0.05 and missed detection probability 0.10 across the contrasts. For m contrasts and a true distance d above the null, a sufficient condition for joint power at least 0.90 is

    SE <= d / [Phi_inv(1 - .05 / (2 m)) + Phi_inv(1 - .10 / m)].

It is a conservative bound for a fixed-variance normal model. It is not an estimate of power from observations. The [calculator](planning.py) gives the following values for d = 2, in units per 100 papers reviewed.

| Contrasts | Maximum SE | If only review variation, SD at 30 components | SD at 44 components | If only writer variation, SD at 6 sequences | SD at 12 sequences |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6 | 0.4196 | 2.298 | 2.783 | 1.028 | 1.454 |
| 8 | 0.4019 | 2.202 | 2.666 | 0.985 | 1.392 |

For a crossed comparison of C review components and S independent writing sequences with additive component, sequence and interaction variance, the variance of the mean contrast is

    variance_component / C + variance_sequence / S + variance_interaction / (C S).

The single-source limits in the table cannot all hold at their maxima simultaneously. The limits halve for d = 1. For an exact sign test with six independent writing sequences the smallest attainable one-sided P value is 1/64, above .025/6. Shared initial proposals and repeated scoring of the same components cannot be counted as independent writing sequences.

A complete replay of four stages with two new components per stage requires eight components. Thirty or 44 untouched components could form just three or five such replays respectively. The resampling unit must follow the claim. A comparison of decision programs with identical history on common proposals can use a paired review-level evaluation grouped by connected component. A claim about serial rollback behavior requires intact independent paths. These planning calculations cannot establish either effect. A confirmatory use requires separate estimates of variation and a power simulation on independent development data before access to the final assessment.
