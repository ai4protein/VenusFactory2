# Sensitivity to the timing of evidence

Moving the same six scoring journals among the three periods changed the sign of the apparent benefit. Averaging over all assignments made the effect of correctly pairing feedback more precise on both historical panels. It left the first panel's absolute return as uncertain as before. The two measurements answer different questions.

The [plan](ORDER_PLAN.md) was recorded at `271fbf6`, after the original [precision analysis](PLANNING_RESULTS.md). This is a follow-up on previously used development data. We fixed each procedure and its training observations. All 90 assignments of two of the six journals to each period were scored without updating the procedure. There were still only 17 scoring groups in each panel. The comparison measures sensitivity to which evidence reaches the decision maker first. No order was chosen to maximize performance.

| Panel | Conditional measure | Original | Mean over orders | Range over orders | Orders above zero | Original half-width | New half-width |
|---|---|---:|---:|---:|---:|---:|---:|
| One | Gain over the initial rule (U) | −0.04441 | +0.00620 | −0.11897 to +0.23532 | 34/90 | 0.19663 | 0.20094 |
| Two | Gain over the initial rule (U) | +0.00503 | +0.01786 | −0.06152 to +0.10808 | 64/90 | 0.16116 | 0.06886 |
| One | Gain from correctly pairing C (D) | +0.00728 | +0.00734 | −0.02015 to +0.03271 | 68/90 | 0.08205 | 0.04220 |
| Two | Gain from correctly pairing C (D) | +0.00535 | +0.00311 | −0.00863 to +0.01697 | 63/90 | 0.03908 | 0.01589 |

All effects and simultaneous half-widths are in Brier basis points. Each range compares the same position permutation applied to every scoring group. The range is descriptive. The half-widths use 30,000 paired resamples at the original cluster level. All four intervals include zero. In panel one the conditional control had a positive mean even though most orders were unfavorable. Under the pooled control U also changed sign in both panels, from −0.08647 to +0.00608 and from −0.00254 to +0.01008. Pooled D stayed exactly zero.

Correcting a mistaken refusal was insufficient to ensure a gain in policy return. In panel one the conditional control recovered 0.06452 basis points of terminal loss among reference refusals. It also incurred 0.10215 of new terminal loss among reference acceptances. These sums describe the final period only and use the reference action as the stratum. The [complete output](order.json) gives all strata and periods, every order and the influence of removing one cluster at a time.

## Simulated sensitivity under the revised measurement

Repeating the original planning scenarios with only the estimated standard deviations changed gave the following results at an assumed common improvement of 0.10 basis points. The studies on the left and right use the same simulation draws. The standard deviations from each fixed control are uncertain proxies. The values do not estimate the performance of Scientist.

| Scenario | Original joint detections | Averaged joint detections | Averaged late D detections | Effect for 80% joint detection after averaging |
|---|---:|---:|---:|---:|
| Reference | 0/20,000 | 2/20,000 | 48.22% | 0.327 |
| More paths | 0/20,000 | 10/20,000 | 92.03% | 0.306 |
| More cases | 2/20,000 | 22/20,000 | 53.10% | 0.246 |
| Both | 15/20,000 | 165/20,000 | 97.98% | 0.221 |
| Favorable persistence | 1,318/20,000 | 2,789/20,000 | 100% | 0.167 |
| Volatile updates | 0/20,000 | 0/20,000 | 8.87% | 0.443 |

Better precision for D did not resolve the weakness of joint detection. In particular, the reference design still required about 0.327 basis points for 80% detection under the planning assumptions. This exploratory measurement does not justify opening the reserved outcomes or replacing the original endpoint.

The [vectorized analysis](order_study.py) integrates the scoring orders within each journal group. The [independent point calculation](check_order.py) uses the same anonymous matrix but computes training cutoffs, votes and outcome summaries separately using integer arithmetic. The [comparison](test_order_study.py) checks both sets of points and each order's conditional U and D. The bootstrap is replayed with the original implementation. The independent calculation does not verify the upstream matrix or the interval algorithm.
