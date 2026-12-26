# Why use oriented pairs and a historical prior?

All four pilots used previously examined records. Run the scripts from the repository root with Python and the option `-B`. The two orientation scripts also use the 2008 indexing panel. Their printed values are saved as text. The other two scripts emit JSON. Run `attainable.py --self-test` to check the small examples before running it without arguments. Source paths were made relative to this directory for archiving. The text outputs and parsed JSON were reproduced against the development copies. No pilot used either transfer year.

## Order of the comparison

With ranker zero as the starting point and each other ranker as a challenger, the policy that always changed methods and kept the change had lower two-period loss than a strict trial and review rule. The choice of a common incumbent made a policy without any feedback look effective.

| Historical panel | Strict, same incumbent | Always change, same incumbent | Strict, paired | Always change, paired |
| --- | ---: | ---: | ---: | ---: |
| 2025 citations | 3.612776 | 1.529338 | 2.474641 | 3.401998 |
| 2024 citations | 3.384103 | 1.456929 | 2.403246 | 3.296270 |
| 2008 indexing | 0.601126 | 0.307916 | 0.400667 | 0.423135 |

Loss is in percentage points. [First pilot](orientation_pilot.txt) compares 15 challengers per pool triple with eight disjoint comparisons. In the [orientation check](orientation_sensitivity.txt), all 16 pairings of each citation panel put unconditional change behind strict review. The index, salt and order used in these exploratory scripts differ from those in the [final design](../PROTOCOL.md). The [feasibility analysis](attainable.json) uses the final orientation and includes retrospective bounds. Its in-sample optimizers use evaluation labels and cannot be used for deployment.

## A strong simple comparator

The [identity pilot](identity_pilot.json) estimated a marginal signed advantage for each ranker over its randomized opponents on one citation year. On the other year, the contrast between challenger and incumbent advantages served as a prior. The rule that added four times that contrast to the first observation and to the sum of the first two observations saved 0.467775 points in 2024 and 0.448658 points in 2025 relative to a rule admitting and continuing on ties. These are exploratory comparisons among several choices. This motivated testing a simple prior rule and a calibrated grid alongside the agent.

The confirmatory comparison uses differences of historical **mean credits** from 34 groups. These are distinct from the pilot's mean differences against opponents. The prior, evaluation groups, shared calibration set and order are specified in the protocol. The pilot gains do not estimate effects on the new panels.
