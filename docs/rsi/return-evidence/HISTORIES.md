# How many histories could exhibit a gain?

The [assessment](SCORING.md) uses 12 writing blocks. Each block is one history of revisions. More journal groups cannot give an absent change to a writer whose two rules always make the same choice. This matters when gains must survive the removal or resampling of histories. A reduction in harmful returns, for example, requires a reference policy that sometimes returns to a different list and a proposed policy that sometimes declines to make that same return.

We specified this diagnostic while the first round was running. We had seen delivery counts, costs and the [teaching selections](REPEATED_INPUTS.md). We had not inspected the submitted programs, assessment observations or target grades. The diagnostic uses the frozen decisions before grading. It does not change the [primary comparisons](../common-edit/OUTCOMES.md) or their interpretation.

## Opportunity for a gain

For each of the 60 comparisons in each assessment, count pairs separately for each writer. Give a pair at most one count.

- For a linear contrast, collect the signed contributions to each target position over all lists and turns of that writer. Their sum is zero. If any position has a positive total, one hit on that position and none elsewhere is enough for a positive difference. With no positive coefficient all coefficients are zero. This calculation allows arbitrary binary labels. It does not use the observed number of matches.
- For a missed improvement, the reference must keep the current rule when the proposed reviewer chooses a different action. At least one legal alternative must select a list different from the current one.
- For a harmful installation or return, the reference must choose the action in question and the proposed reviewer must choose a different action. The list selected by the reference must differ from the list selected by keeping.

All lists have 16 positions. For any two distinct lists a single hit can favor either. The error conditions are necessary for a reduction and sufficient at the level of one turn. Several turns on one article share one set of hits. The count therefore gives an upper bound on how many pairs can contribute a positive error reduction. A writer with no counted pair cannot have a positive mean. A writer with counted pairs can still lose. Even for the linear comparisons, different writers may require incompatible labels.

## Consequences for the prespecified checks

Before opening target matches, publish each vector of 12 counts and how many of the original 50,000 writer draws contain no writer with a positive count. These draws have a nonpositive effect for every assignment of labels. The writer lower percentile at sorted index 20 cannot exceed zero if at least 21 draws have this property. A positive result after every single writer deletion also needs at least two writers with an opportunity. The later six blocks must contain at least one such writer. These are necessary conditions. None can establish that a genuinely helpful rule exists.

Compute the counts two ways, using the two existing reconstructions of each selected list. One compares position coefficients and list equality. The other uses each of 80 single hits and computes which comparisons could favor the new rule. For the nonlinear comparisons take the union over turns. For the writer draws compare direct indexing to a count of appearances for each writer. Check the draw fingerprint against the primary results after scoring. Check that the number of positive pairs for each writer never exceeds its count, and that every pair for a writer with zero linear opportunities has zero effect.

All counts refer to the fixed writing sample. A gap in coverage indicates what the tested choices could reveal. It does not estimate the probability of improvement among future writers. Additional variation between independent calls with identical requests is examined [separately](REPEATED_INPUTS.md).
