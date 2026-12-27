# Candidate availability limits the interpretation of learned decisions

## Development cohort

A [search of Europe PMC](LAG_FRAME.md) identified 28,043 MED records dated 2022. A day with 1,242 entries initially exceeded the response limit. The [reconstruction](LAG_RECOVERY.md) retained all original identifiers and reconciled the census in 84 date intervals. All 257 requests in the year ledger completed. This includes the six requests in the stopped pass. No archived raw article content is required by the decision procedure.

[Screening](lag_population.json) retained 2,071 publications from 1,042 journals. The historical ID inventory contains 3,342,142 entries. Title and DOI exclusions are incomplete where earlier metadata were unavailable. We excluded previous evaluation journals and both included and discarded journals from the version-linkage study. Among retained reports, 1,116 from 553 journals overlapped a prior fitting journal. An additional [audit of four survey rosters](prior_domains.json) found 834 reports from 422 journals outside both the training and survey sets. These counts use exact NLM journal keys and do not rule out all aliases.

The [calendar](lag_allocation.json) left 209 publications for initialization, 903 for dated predictions and 959 in waiting periods. Of the 903, 359 in the trial and audit windows of the last four waves counted toward the main score. The four panels contributed 85, 84, 111 and 79 observations. With eight panels, seven windows contained fewer than two publications. Four panels were feasible. This fails the minimum of eight specified for further interpretation.

Among the 2,071 reports, 928 had a first index date more than seven days after the first publication date. Of these, 260 had an interval greater than 90 days. Another 191 had a first index date before the first publication date. Such ordering is possible in retrospective metadata. These observations cannot measure the number of publications that real-time users would have missed. The dates refer to first indexing in Europe PMC, not to completion of subject indexing.

## Planning further comparisons

A Brier basis point is a decrease of 0.0001 in mean squared probability error. Gains are relative to the panel's pooled running estimate q unless indicated. Each scored window contributes equally within a panel and each panel equally to the mean. The [decision rules](LAG_PROTOCOL.md) specify how four trial and retention decisions lead to one probability per publication.

| Panel | Fixed shares | Single choice | Flexible shares | Independent windows | Empirical Bayes |
|---|---:|---:|---:|---:|---:|
| 1 | 294.87 | 505.73 | 505.78 | 515.59 | 682.84 |
| 2 | 286.15 | 543.38 | 545.55 | 548.20 | 927.52 |
| 3 | 323.62 | 535.05 | 535.69 | 548.07 | 837.51 |
| 4 | 272.37 | 477.51 | 477.52 | 477.52 | 573.05 |
| Mean | 294.25 | 515.42 | 516.13 | 522.34 | 755.23 |

The first four columns give **hindsight bounds**. The last column uses earlier information only. A journal estimate with a fixed shrinkage strength of four already gained 473.64 points. Empirical Bayes estimated the amount of shrinkage from earlier records. It beat the original fixed-share bound in 14 of 16 panel-wave comparisons. We subsequently relaxed the permissible actions. Moving from fixed shares to arbitrary mixtures of legal paths raised the upper bound by 221.88 points. Allowing different weights at the two stages raised it by a further 6.21 points. The remaining 232.89 points could not be recovered by any choice of shared nonnegative weights within each window. This conclusion concerns this set of forecasts and these windows. It does not apply to predictors with new features, record-specific weights or a different population. The [mathematical argument](BOUNDS.md) and [48 certificates](bounds.json) permit an exact check.

The empirical Bayes estimate equalled q for the 198 scored records with no earlier publication in the same journal. Its entire gain came from the remaining 161. The contributions at one, two to four and at least five prior records were 291.50, 316.20 and 147.54 points. Removing the largest absolute journal contribution while keeping forecasts and denominators fixed left 683.56 points.

## After improving the reference

We examined two candidate pools after fixing empirical Bayes as the incumbent. Both use a single full-weight trial. The [expanded pool](SUPPLY.md) adds four estimates. The Jeffreys variant uses (k+0.5)/(n+1) when prior observations exist and otherwise keeps q. None of these four variants was written by the model. Scores below are **relative to empirical Bayes**.

| Opportunity or decision | Original five | Expanded nine |
|---|---:|---:|
| Panel-waves with at least one profitable action out of 16 | 4 | 15 |
| Hindsight best trial across the pool | 53.93 | 89.48 |
| Hindsight best action after nominating the largest preliminary gain | 51.22 | 8.22 |
| Actual gain under the preliminary gate | −37.69 | −16.46 |

The expanded pool made more profitable actions available. Selecting the largest preliminary gain excluded most of them. The second panel had no positive realized gain under the expanded selector. Neither pool met the prespecified opportunity criteria of this exploratory analysis. The strongest individual added forecast halved the empirical Bayes prior strength and gained 3.00 points. This comparison of several alternatives on exposed data cannot select a validated replacement.

We then [updated nominations](NOMINATOR.md) from earlier candidate-specific targets. The linked learner gained −17.25 points, compared with −16.46 without memory, −25.96 after observing only the chosen candidate, and −28.46 on average after all eight nonzero shifts of candidate identity. The advantage over shifted histories therefore coexisted with a loss against both the incumbent and the memory-free selector. The linked learner's opportunity after nomination rose to 32.94 points. It still failed to realize that potential. Omitting profitable refusals changed one realized payoff and improved the mean by 1.12 points. Separately omitting harmful trials, harmful retentions or premature withdrawals changed no realized payoff. The [histories](nominator.json) support sensitivity analyses, not independent replications.

These analyses use a single already inspected catalogue year. They distinguish the forecasts on offer, nomination, and the subsequent trial decision. They cannot establish clinical utility, experimental discovery, online learning or self-improvement on new searches.
