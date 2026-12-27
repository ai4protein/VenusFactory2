# Reference retrieval from a frozen calendar prefix

This plan defines rankings before inspecting development outcomes. Labels remain inaccessible until the full protocol and implementation checks are complete.

## Neighborhood and measurement

For target year y use only the second-pass accepted source reviews dated strictly before y. Remove the review inventory and probes before counting any frequencies. For a sensitivity analysis additionally remove all earlier publication numbers and their links from both the frozen graph and visible and hidden sets. Do not fill newly empty slots or redraw seeds. Denote the set of seed items by S, a source document by D, the number of shared items by h, and the number of graph documents containing item i by df(i). A matching document has h > 0. Each candidate x appears in at least one matching document and is absent from S. These are implicit bibliographic items with no text or encoded biological content. Times refer to the publication years of the source reviews.

All contributions are nonnegative integers. At the level of each matching document truncate nonintegral quantities downwards after scaling by M = 1,000,000. Sum over matching documents containing x unless stated otherwise. Define twelve columns, in order.

| Field | Measurement |
|---|---|
| count | Number of matching documents |
| pairs | Sum of h |
| breadth | Number of distinct seeds that co-occur with x |
| best | Maximum h |
| freq | df(x) over the whole earlier graph |
| cosine | Sum of floor(M h / sqrt(size(S) size(D))) |
| jaccard | Sum of floor(M h / (size(S) + size(D) - h)) |
| focus | Sum of floor(M h / size(D)) |
| recent | Sum of floor(M h / (y - year(D))) |
| peak | Maximum per-document cosine contribution |
| affinity | floor(M count / df(x)) |
| rare | Sum of floor(M / df(i)) over all shared seed occurrences i |

Use normalized integer columns X by taking floor(1000 times the raw value divided by the within-question column maximum). A zero maximum gives a zero column. Apply the same tie order in [the measurement plan](MEASUREMENT.md) regardless of input order or method. Arrays retain tie priority. No candidate truncation. Store no individual outcomes in the feature bank. Exclude an earlier-period citation count or item frequency if it can be recovered only from a later background graph. The same earlier inputs must be unchanged after adding late sources and after changing their link lists.

## Reference rankings

Report all twelve single-column rankings on raw values with the five-slot budget. Count is unweighted co-citation. Pairs counts co-occurring seed events. Breadth measures seed coverage. The cosine, Jaccard and focus rules weight contributions by overlap. Add three fitted pointwise ridge rankings trained solely on the prior 2012 calibration journals. Regress the zero or one event of membership in the held-out list on an intercept and all twelve normalized columns divided by 1000. Give each nonempty calibration question weight one in total, divided equally over its candidates. Empty neighborhoods remain in payoff evaluation. For the average squared loss across nonempty questions use penalties 0.0001, 0.001 and 0.01 on the sum of squared slopes only. Round slopes to millionths by nearest even rounding. An intercept adds a constant to every score and is omitted when ranking. A degenerate training set yields a tie rule. Do not refit or retune on the evaluation set.

Choose a single reference procedure among the twelve raw rankers and the three fits by the greatest number of hits on the calibration questions, breaking ties by the listed order. This training-set selection is part of the comparator. Report all of its competitors as well. Use the same frozen comparator for every lower comparison. Also report the analytical expectation from selecting uniformly at random without replacement in each nonempty neighborhood, charging any unfilled slots. For later feedback on one column compute the difference in hits from choosing the normalized column alone compared with the reference procedure. Keep normalized votes separate from raw single-column baselines.

## Blind diagnostics

Before use of the labels record the total number of candidate rows, empty seed sets, empty candidate sets, undersupplied lists and available recommendation slots by development panel. Check the disagreement between the twelve raw methods on the top five. For equal-length lists A and B, the largest possible improvement of A over B equals the number of elements of A outside B. Report the mean of this bound over distinct raw method pairs and the maximum pairwise bound, in hits per 100 allocated slots. This is a structural ceiling for those pairs, not a power estimate for new submissions. In every panel retain all cases regardless of disagreement. If no two defined rankings can differ, report the lack of support. A low ceiling restricts the claims it can support. Earlier and later publications cannot be used interchangeably.
