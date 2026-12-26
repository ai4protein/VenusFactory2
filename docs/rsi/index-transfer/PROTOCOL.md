# Does feedback have to match the decision being learned?

## Motivation and scope

The [first trial](../trial-learning/results.md) showed that a rule could lose less on choices between rankers while losing more when judging its own replacement. Both levels used the same rule. Trials became more frequent and the cost of premature withdrawal rose. The [inheritance study](../generator-inheritance/PROTOCOL.md) tests the effect of assigning costs to the rule in use at each stage. This extension tests whether calibrating a generator on a different kind of decision changes its ability to judge substitutions.

Freeze this plan while the inheritance study is running, before inspecting its external losses and before scoring the indexing task. No further LLM calls, sampling of favorable trajectories or targeting of particular subjects are permitted in this evaluation. It reuses trained agents and asks a separate transfer question. A new document source does not create an independent population of agents. The first trial motivated this test, so it is not independent of that finding.

## Population and title retrieval

Use the English MEDLINE journal records returned for 2008 publication dates and titles containing the term protein or proteins. Use the union of four quarterly PubMed ESearch results and check its size against the annual count. Retrieve records by identifier with EFetch. Store the identifier, title, indexing method, year of indexing completion and two sets of descriptor identifiers. The XML response can contain additional fields, including abstracts. Do not retain or use those fields for scoring or send them to a model.

Include only records marked Manual with a completion year of 2008, 2009 or 2010, and with the exact term protein or proteins in the normalized title. Exclude historical identifiers and all identifiers and normalized titles in both review searches and their original bibliographies. Exclude every alias with a normalized title repeated within the annual collection, even if another copy would be ineligible. Never use a topic label to select a query, a pool or a group.

Sort by ascending SHA-256 of `vf-index|PMID`. Keep complete groups of 204. Use the first six titles as queries, leaving 198 candidates per group. Sort candidates by `vf-index-pool|PMID` using SHA-256, then assign by position modulo nine. Each pool contains 22 records. Use the hash of `vf-index-tie|PMID` as the order for ties. Use the same sixteen title rankers and top-ten depth as the [citation study](../trial-learning/sources.md). Each document has one role in one group. Disjoint documents can still share research subjects and language.

A query and a candidate receive credit for an intersection of their major subject identifiers. For the primary definition include a descriptor with its own major flag and a descriptor with at least one major qualifier. The second case indicates the importance of a particular aspect of the subject. For a sensitivity analysis use only the first case. A title with no qualifying descriptor has an empty set and remains in the evaluation. Credit is zero for no intersection and 10,000 basis points otherwise. Mean credit across the first ten results is measured in basis points. A common subject is an indexing relationship, not an expert judgment that the article answers a question. Do not infer that uncoupled articles are irrelevant. Neither retrieval nor decision accuracy in this setting identifies an intervention for patients or proteins.

## Paired calibration

Use consecutive pairs of groups and omit the final unmatched group if present. In each pair, calibrate on A and score on B, then reverse the roles. Use the 78 physical changes from the first trial as a separate supply of candidate substitutions. Train on the 39 changes from paths 1 to 3 and test on the 39 changes from paths 4 to 6, then swap suppliers. Cross the two directions with these two supplier splits. Average within the four assignments for one paired observation. No proposal from a held-out supplier enters that calibration. Rejected, withdrawn, repeated and failed changes retain their slots. A failed proposal has zero change. Different suppliers can produce the same numerical rule.

Compare two kinds of training record on exactly 1,404 equally weighted two-period decisions.

1. **Direct** uses the first 13 alternatives relative to the common reference, three periods, six permutations and six review-sized queries. Here each query is the title of one indexed article.
2. **Substitution** uses all 39 training substitutions, six permutations and six queries. Every substitution signal compares the two rules on the same 90 inner ranking decisions per period, using all 15 alternatives and the original rounding rule. The test uses only the complementary suppliers on the held-out document group. Generating a substitution observation costs more arithmetic than generating a direct observation.

For each generation from G0 to G5 and each of six learning paths, refit the retained active, frozen and state generators from the inheritance study on one new calibration block. Use the same five positions and clipping. A missing generator uses G0. Fit the empirical optimizer on each training type separately. Include G0, unconditional use and unconditional refusal. In a matched comparison, retain the initial gate of the active generator fitted on substitutions and force every trial to continue. The outcome is loss in percentage points on held-out rule substitutions under the two-period formula of the first trial. Lower is better.

## Inference

Require 30 complete pairs and at least ten original groups each with favorable and unfavorable changes. Keep tied groups and report support, including the fraction of nonzero signals and mean absolute signal sizes at both levels. Use the chain-by-pair means. Within each endpoint sum the sample variances of the six chain means and of the group-pair means after dividing by their respective counts. Use approximate t intervals with five degrees of freedom and two-sided Bonferroni correction for eight comparisons. Report single-chain and single-pair deletion ranges. The bank of suppliers is fixed for these intervals. Report whether the broad and strict definitions lead to different directions. The strict analysis is descriptive.

All contrasts are comparator loss minus G5 active loss after calibration on substitutions. Use these eight comparators.

1. G5 active fitted on direct ranking decisions.
2. Empirical fitted on substitutions.
3. G0.
4. Unconditional use in both periods.
5. G5 active fitted on substitutions with no withdrawal.
6. G5 frozen fitted on substitutions.
7. G5 state fitted on substitutions.
8. G1 active fitted on substitutions.

Require a positive adjusted lower bound on the first contrast to support the value of matching training and decision level in this task. Require a positive lower bound on the fifth contrast for evidence that allowing withdrawal helps. Require positive lower bounds on the sixth and seventh for evidence of an incremental advantage of the active history. To support sustained improvement require all eight lower bounds above zero, decreasing mean active substitution loss at every step after G1 and concordance with the separate inheritance study. This test cannot overturn its primary outcome. An effect here could arise from differences in training scales, the mix of decisions or the distribution of gains. It cannot by itself establish general learning ability or automated scientific discovery.
