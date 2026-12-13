# Scientist RQ3 v2 — learning how to construct a forecasting procedure

## Locked design

Can historical errors improve the ability of a Scientist policy to adapt from the same starting forecast? The primary unit is a regional block of paired differences. One observed series or one prediction is not an independent replication. This is a retrospective experiment on previously unused divisions and decades. The public archive can be revised. A sealed offline run does not establish prospective forecast skill or general language model self-improvement.

Commit this plan before running the experiment. Bind the input files, protocol and implementation to a digest and publish a receipt for all decisions and predictions before requesting the evaluation labels. Retain all histories, failed attempts, proposed programs, rejected decisions, invalid forecasts and evaluation losses. No endpoint, hyperparameter or generation changes after opening the scores. Code acceptance depends on correctness, reproducibility and failure retention regardless of the direction of the result.

## Data and new tasks

Use the 2026-12-07 release of [NOAA nClimDiv](https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/) from station-based gridded observations. The two input SHA-256 digests are

| File | Digest |
| --- | --- |
| climdiv-tmpcdv-v1.0.0-20261207 | 75957044bd7676bdb647159952e2d632b00a6548b069fa72eb64784cdedebf11 |
| climdiv-pcpndv-v1.0.0-20261207 | f8fb6e1026d12b9c7f0cf58f29adeb16107322f665b7b204fe2d039448a4f70b |

Retain continental state codes 01–48 with at least three climate divisions. Record excluded states and IDs. Within each eligible state order four-digit climate division IDs by the SHA-256 digest of the ASCII string `climate-rq3-v1/` followed by the ID, breaking ties by ID. Reserve the first division for history, the second for fresh adaptation, and all remaining divisions for evaluation. Map the states to the nine [US Census divisions](https://www2.census.gov/geo/docs/maps-data/maps/reg_div.txt). The design has 45 states, 45 historical divisions, 45 adaptation divisions and 249 evaluation divisions. State and variable define 90 separate learning trajectories. No weights or outcomes pass between trajectories.

The two tasks predict each calendar month's mean temperature in degrees Fahrenheit or mean precipitation total in inches across a future decade. Each forecast takes exactly the preceding 30 years from that division. Annual rows must be contiguous. Each month has its own historical population standard deviation with a floor of 1 degree or 0.1 inch. The loss is the mean of the 12 absolute errors divided by these scales, each capped at 5. An invalid forecast or incomplete target costs 5 for the entire task. Missing inputs cannot earn credit. Abort on a structural error or changed archive. Retain all 498 evaluation tasks.

| Stage | Calibration decade | Transfer decade | Role |
| --- | --- | --- | --- |
| G0 to G1 | 1925–1934 | 1935–1944 | Historical division |
| G1 to G2 | 1945–1954 | 1955–1964 | Historical division |
| G2 to G3 | 1965–1974 | 1975–1984 | Historical division |
| G3 to G4 | 1985–1994 | 1995–2004 | Historical division |
| Common reset, G0 to G4 | 2005–2014 | 2015–2024 | Separate adaptation and evaluation divisions |

Historical outcomes may be inputs in later years. No evaluation division provides feedback. The calibration label is exposed only after candidate construction and exploration. No held-out value from 2015 onward may be parsed before sealing the predictions. The forecast context for a held-out division ends in 2014.

## Policy and counterfactuals

Reset to the trailing ten-year mean in every episode. Each update rule constructs twelve forecasting programs by composing parametric time-series operations. Six receive calibration feedback in addition to the starting forecast. Use one deterministic proposal tape per state, variable and episode shared by arms. All five checkpoints use the same fresh adaptation tape. Rank proposals for investigation by prediction distance and diversity. Decide between the incumbent and the six probed programs using the predicted transfer gain, breaking ties in favour of the incumbent and then by probe order. Keep unprobed programs without using their labels. Charge duplicate or failed attempts to the budget.

In history, record all six probed transfer outcomes after the decision. The generator learns production weights and new composite rules from the relation between attempted corrections and residuals. The explorer learns the preferred size of forecast changes and how much diversity to seek. The decision rule learns how calibration gains and forecast changes transfer to a new decade. The primitive operations, interpreter, update algorithm and resource limits remain fixed. Each retained production must be instantiated again. Carry no fitted forecast or final winning solver across the reset.

- **Adaptive** updates all three components using successes and failures. A transfer failure is a loss at least as large as the incumbent's.
- **Frozen** keeps the initial policy. **Success** changes the same three components using strictly successful transfers alone.
- **Generator**, **explorer** and **judge** each update just the named component using their own history and both outcome classes.
- **Base** and **normal** are descriptive ten-year and thirty-year means without search.

Use identical logical search budgets for all six learning arms. CPU times need not be equal. Retain unsuccessful choices and count novel programs, repeated predictions, different probe allocations and changed final decisions separately. Report the two task families and all arms. Treat differences in the mechanisms as descriptive unless included among the comparisons below.

## Decision rule

First average the evaluation losses by state and task. Give equal weight to the two tasks within state, states within Census division and the nine Census divisions. Let A(g) be frozen loss minus adaptive loss at checkpoint g. The common starting loss cancels, so A measures the extra single-update gain. Test nine paired contrasts as one family.

1. Four adjacent changes in A from G0 to G4.
2. The total change A(4) minus A(0).
3. The G4 loss of each of success, generator, explorer and judge minus adaptive loss.

Resample whole Census divisions jointly for all outcomes, sampling nine with replacement in sorted region order, 50,000 times with NumPy PCG64 seed 20261214. Use two-sided linear percentile intervals at quantiles 0.05/18 and 1 − 0.05/18 for nominal 95% Bonferroni family coverage. Only call improvement sustained if all four adjacent and the total contrasts have a lower bound, interval width and between-region sample standard deviation greater than 1e−12. Task-specific means are descriptive. Only nine spatial blocks and one evaluation decade are available. Spatial dependence and common shocks can limit the accuracy of these intervals.
