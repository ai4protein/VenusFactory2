# Does error-based calibration improve the first decision?

## Question and evidence boundary

After the 2017 and 2018 results, we found that the six first-round rules had all but disabled rejection at the first check. Restoring a zero threshold had opposite effects across years. This follow-up asks whether calibrating that threshold on past error costs improves the decision on previously unused 2019 topics. We reuse the 42 earlier calls. The score concerns a one-step change conditional on the recorded path. It does not establish how a new closed-loop model run would have evolved.

The 2019 source descriptions, identifier coverage, candidate counts and eligibility counts were inspected for feasibility. No ranking effectiveness was computed before freezing the calibration. Earlier study outcomes informed this design. The holdout belongs to a later year of the same benchmark. A local commitment cannot certify external blinding.

## Estimator

For G1 through G4 take the history arm's retained rule at the end of that round. It has seen that round's development evidence. Only the new fitting step is lagged. It uses the two blocks per earlier round (0, 2, 4 and 6 blocks, respectively). These blocks contain 0, 10, 20 and 30 development families. The development panel uses the 45 recorded directed changes and all ordered triples of distinct families inside each block from the [governance study](../governance/PROTOCOL.md). Give equal weight to each block, each change within a block and each triple within a change. The original proposals were developed with these families. This is retrospective fitting.

For each trial x is the first gain in basis points and d is the third family's recall gain as a fraction. Let A indicate that the recorded rule would have accepted the change. If the first threshold is raised to t and the rest of the rule is unchanged, the improvement in regret is the weighted mean of −d A I(x ≤ t). This credits avoided false acceptance and charges for each missed improvement. All opportunities remain in the denominator. Ties use the numerical tolerance of the original decision code.

Find the threshold with the greatest decrease in regret among integers from the current threshold through +1,000 basis points by enumerating distinct changes in the acceptance set. Use the smallest maximizing threshold, retaining the current value if no gain exceeds 10⁻¹². Leave G1 unchanged. No later proposals, rule choices or prompts are regenerated. There is no extra inference charge.

## New comparisons

Use the official CLEF TAR 2019 content judgments for the DTA and Intervention groups. Compare Sheffield's baseline against each of the three submitted query extensions based on training data. Evaluate Chi-Squared, Log_Likelihood and Odds_Ratio with equal weight. No rule is selected using test performance. Each ranking gets floor(N/5) reads without a seed. Retain all topics with at least 100 candidates and four included records after the following exclusions.

Construct connected families on all 2017–19 content judgments before filtering. Link topics by identical key or at least 20% overlap of the smaller pool. Exclude every 2019 family linked to the earlier years. Exclude every PMID from the original SYNERGY+ exclusion list or either previous test year and every PMID that appears in more than one 2019 topic. The intervention group here is a historical literature search category. We use only archived identifiers, rankings and final review judgments.

Average recall gains within family. For each extension consider every ordered triple of distinct families, using the recorded two checks and third-family regret. Report results for each extension and the equal-weight average over extensions and paths. The three extensions use the same topics and baseline. They are correlated settings. Do not pool results with earlier years.

At G4 compare the fitted rule with the same recorded rule unchanged and with the first threshold set to zero. Positive differences indicate lower regret after fitting. Report family and path jackknives with the family removed simultaneously from every role and method. Use the sum of their estimated variances, five degrees of freedom and a two-sided Bonferroni correction over these two primary contrasts. Report the range after omitting one family or extension. Require at least six families for estimates with uncertainty. The intervals are descriptive. Additional references are the original two-positive rule, the mean of both gains with and without the same calibration, and unconditional retention or replacement. No claim of sustained improvement is based on this analysis.
