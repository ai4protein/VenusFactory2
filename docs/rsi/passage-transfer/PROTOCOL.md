# Can an inherited rule improve the use of trial evidence?

In the [exploratory comparison](../withdrawal-value/results.md) a learned withdrawal cutoff reduced mean citation loss relative to unconditional use. Its advantage over continuing all trials that passed the same gate was uncertain. We test these contrasts separately using human judgments of literature relevance. The study reuses all previous model calls and decisions. It adds no new model calls.

## Sampling

Use the [TREC 2006](https://dmice.ohsu.edu/trec-gen/2006data.html) Genomics raw passage assessments for calibration and the [2007 track](https://dmice.ohsu.edu/trec-gen/2007data.html) for evaluation. The 2006 questions drew on an earlier track. Both archives cover a broader range of subjects than proteins. Match official text queries to titles. No title or question enters a model prompt. A hit requires at least one passage judged definitely or possibly relevant in 2006 or relevant in 2007. Use only documents with assessed passages. This operational definition cannot establish whether an article supports a scientific claim.

Exclude all 1,696,792 identifiers in the union of the [indexing history](../index-transfer/validation.md) and all 2008 hits. From 2007 also exclude every PMID assessed in 2006. Remove identifiers used for multiple topics within a year, missing titles, normalized titles repeated within the two combined sets of candidate titles and titles in the historical title inventory or 2008 records. Sort on SHA-256 of `vf-span-pool|PMID` and distribute cyclically to nine pools. Break ties by SHA-256 of `vf-span-tie|PMID`. Keep all topics with at least 12 documents in every pool, including those with ties or no hits. Record the inventory before scoring. Require 15 calibration and 25 evaluation topics for inference.

## Decision sequence

Compute precision at ten in basis points for the 16 title rankers. Within each successive triple of pools compare all 15 alternatives to the word coverage reference. Use the first pool to decide trial admission, the second for review and the last for terminal scoring only. The [two-period loss](../trial-learning/PROTOCOL.md) of a donor rule is averaged over its 15 comparisons. The gain from substituting another rule is the reduction in this loss, rounded once to integer basis points with ties to even. The three consecutive triples give x, y and z. Keep this order throughout. Do not exchange these roles in training or evaluation. The blocks contain different documents and have no calendar interpretation.

Split the 78 offers of the first trial by supplier paths 1–3 and 4–6. Pool every calibration topic using one supplier half, evaluate each held-out topic using the other half, and exchange suppliers. Average both directions within a topic. Exact numerical rules may recur. Include all failed offers as zero changes. Refit the retained [generators](../generator-inheritance/PROTOCOL.md) from G0 through G5 to the one pooled calibration block. Each inherited direction receives five search positions and the same offers. Missing generators keep the initial rule. Use the original empirical optimizer. Learn one cutoff on x + y from calibration trials passing the initial gate. Retain the same gate for comparisons with forced continuation, the fitted x-only review and the original review. Use the [previous tie rules](../withdrawal-value/README.md). Never adapt to 2007 outcomes.

## Comparisons

Positive differences denote lower loss for G5 active with the fitted x + y review. Its eight paired controls are

1. G1 active with the same fitting procedure.
2. G5 frozen with the same fitting procedure.
3. G5 state with the same fitting procedure.
4. Continue all trials at the G5 active gate.
5. Fit the cutoff on x alone at the G5 active gate.
6. Retain the original review at the G5 active gate.
7. Use all proposals without screening or withdrawal.
8. Use an empirical gate and the fitted x + y review.

Use the [indexing analysis](../index-transfer/PROTOCOL.md) variance sum over six paths and the evaluation topics, five degrees of freedom and eight two-sided Bonferroni intervals. The donor bank and calibration sample remain fixed. Require at least ten evaluation topics with beneficial terminal offers and ten with harmful ones. Require positive adjusted lower bounds for comparisons 1–3 for an advantage of active history and for comparison 4 for added value from withdrawal. Changing x to x + y changes the score family and available cutoffs. It cannot isolate the causal effect of observing y.

For sustained improvement require all eight lower bounds above zero, decreasing mean active loss at every transition after G1 and increasing mean value of the fitted review relative to forced continuation from G1 to G5. Report the last contrast as descriptive. Show each path, all five opportunity cost components, and sensitivity to removing one topic or path. These results can only address transfer of a bounded bibliographic decision procedure.
