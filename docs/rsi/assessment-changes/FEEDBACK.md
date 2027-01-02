# How much of the correction used new information?

A new program may improve its starting forecast and also change its response to observations. In this series the starting forecast had lower mean loss at G5 than at G1. The gain from correction fell in every writing block. We examined two possible explanations using the [same 230 later manuscripts](RESULTS.md). Both checks were specified during G3, before scoring. They use the programs already written.

## Holding the four earlier papers fixed

For each manuscript and draft, we [computed all 16 possible forecasts](OBSERVATIONS.md) as the four earlier outcomes varied. Averaging these probabilities gives a forecast that can use the earlier papers' characteristics without knowing their outcomes. We weighted the combinations using the fitted rate at the initial strength category of each earlier paper. A second calculation gave the 16 combinations equal weight.

The gain without outcomes is the cold loss minus the loss of this average. The gain from observation is the loss of this average minus the loss using the actual outcomes. Their sum is the total correction gain A. The range is the mean within-case difference between the highest and lowest of the 16 probabilities.

| Paired history | Gain without outcomes | Gain from observation | Total A | Mean probability range |
| --- | ---: | ---: | ---: | ---: |
| G1 | 0.000473 | 0.000940 | 0.001413 | 0.172211 |
| G2 | -0.001570 | -0.001788 | -0.003358 | 0.205815 |
| G3 | -0.000816 | -0.002971 | -0.003787 | 0.159532 |
| G4 | -0.000979 | -0.003248 | -0.004227 | 0.187221 |
| G5 | -0.001849 | -0.003994 | -0.005843 | 0.227457 |

Every paired forecast was sensitive to at least one earlier outcome somewhere in the set of combinations. At G5 the actual forecast differed from the position-weighted average in 2,754 of 2,760 evaluations. The gain from using the observed outcomes declined from G1 to G5 under both weighting schemes. The absolute effect at G5 remained uncertain.

| Gain from observation, paired G5 | Position weights | 95% interval | Uniform weights | 95% interval |
| --- | ---: | --- | ---: | --- |
| Level at G5 | -0.003994 | [-0.013675, 0.004249] | -0.008074 | [-0.018244, 0.002327] |
| Difference from G1 | -0.004935 | [-0.008040, -0.002510] | -0.005151 | [-0.008523, -0.002239] |
| Difference from paired G3 | -0.001024 | [-0.004128, 0.001649] | -0.001553 | [-0.005010, 0.001724] |
| Difference from displaced G5 | -0.003001 | [-0.010157, 0.002869] | -0.010739 | [-0.018075, -0.002912] |
| Difference from withheld G5 | -0.004638 | [-0.007832, -0.002186] | -0.004303 | [-0.007870, -0.001133] |

For the difference from G1, the remaining change in the correction available without outcomes was −0.002322 (−0.005985 to 0.002019) under position weights and −0.002105 (−0.005671 to 0.001750) under uniform weights. The difference from the displaced control depended on the weighting scheme. These quantities compare a forecast with specified averages. The training data for the original formulas and the process for selecting observations remain fixed.

[Means and sensitivities](response_means.csv) · [Contrasts](response_gains.csv) · [Monthly totals](response_cells.csv) · [Sealed calculation](response.lock)

## Comparing the same token allowances

Each path had the [same number of writing opportunities](USAGE.md). The paired path used more tokens than either control. To compare completed drafts within the same allowance, we start at the shared G1 and charge for every subsequent request. At each integer allowance, take the latest completed version in each block. Earlier versions remain available until a new one is affordable.

The average over allowances gives equal weight to each integer from 0 to 161,990 additional total tokens per block. With output tokens alone the upper limit is 109,904. The endpoints are the largest observed costs of obtaining G5. At the total-token limit of 132,440 every withheld path had reached G5. The corresponding limits were 146,515 for displaced and 161,990 for paired feedback.

Positive values favor paired feedback. A measures the correction gain, D the loss after correction, J the loss on identical options and E the loss of the program in charge. For losses, the improvement is the reference loss minus the paired loss.

| Reference | Quantity | Mean improvement, total tokens | 95% interval | Mean improvement, output tokens | 95% interval |
| --- | --- | ---: | --- | ---: | --- |
| G1 | A | -0.004231 | [-0.005733, -0.002735] | -0.004423 | [-0.006002, -0.002854] |
| G1 | D | 0.004232 | [-0.006259, 0.012860] | 0.004126 | [-0.006514, 0.012845] |
| G1 | J | 0.002225 | [-0.008242, 0.012208] | 0.002492 | [-0.008522, 0.013077] |
| G1 | E | -0.000022 | [-0.002166, 0.001917] | 0.000012 | [-0.002247, 0.002039] |
| Displaced | A | -0.002893 | [-0.005409, -0.000729] | -0.003387 | [-0.006113, -0.001078] |
| Displaced | D | 0.014970 | [-0.000385, 0.030970] | 0.015149 | [-0.000773, 0.031663] |
| Displaced | J | -0.001718 | [-0.012730, 0.009429] | -0.001540 | [-0.013144, 0.010283] |
| Displaced | E | 0.005456 | [0.000315, 0.011430] | 0.005988 | [0.000480, 0.012386] |
| Withheld | A | -0.003627 | [-0.004833, -0.002443] | -0.003777 | [-0.005081, -0.002516] |
| Withheld | D | 0.003086 | [-0.006078, 0.010522] | 0.002917 | [-0.006295, 0.010371] |
| Withheld | J | 0.001662 | [-0.007751, 0.010447] | 0.001912 | [-0.008009, 0.011117] |
| Withheld | E | -0.000191 | [-0.002244, 0.001806] | -0.000164 | [-0.002281, 0.001899] |

The paired path never had a larger mean A than keeping G1 across the total-token allowances. It tied at 30,911 allowances and fell below G1 at 131,080. Against displaced feedback it had lower average loss for the full procedure under both counters. The analogous comparisons with withholding feedback included zero. All allowances reuse the same programs. The intervals describe uncertainty over months and writing blocks, conditional on the observed spending. An enforced budget could change what the writers produced.

[Budget calculation](TOKEN_BUDGETS.md) · [Every interval](budget_curve.csv) · [Comparisons and sign counts](budget_gains.csv)
