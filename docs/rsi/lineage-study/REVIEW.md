# What the evidence can support

## Relationship to the draft

The local article *Evaluating recursive self-improvement in a scientific agent for protein research* and its supplement match the two source hashes in the [earlier comparison](../feedback-operator/REVIEW.md#manuscript-comparison). They are working files outside this code revision. Their contents cannot establish the current contents of an online editor.

The abstract and introduction ask whether a scientific agent becomes better at improving its search. The original policy study in the main text (lines 71–106 and 145–152) and Supplementary Note S10 use a numerical search task. The reported decline over four changes and the small number of reversals do not demonstrate sustained improvement. The separate literature endpoint in that draft is prediction of a review label. The present experiment concerns recovery of cited papers and selection of upgrade proposals. The denominators, units and decisions differ across these studies.

A shared theme is the distinction between having a better solution and being better at finding one. On [earlier panels](../feedback-operator/results.md), preserving the correspondence between observations and outcomes improved scores relative to a shuffle but did not outperform a simple historical prior. In an [indexing analysis](../review-inheritance/results.md#did-the-second-observation-guide-withdrawals) the observed reduction in loss was 0.002287 percentage points. Uniformly reallocating the observed withdrawals within strata gave an expected reduction of 0.002250. Such a comparison motivates the separate [withdrawal analysis](MATCHING.md) here. The previous results are neither a common-unit meta-analysis nor independent replications of the present experiment.

## What changed in the experiment

The feedback loop now carries five actual generations of proposals. The model proposes coefficients for a generator and two trial decisions, together with a rule for choosing successors. The inherited rule can change what later generations receive. A fixed supervisor with a shadow gate provides an explicit comparator. The same proposals can also be judged from a common starting point. These comparisons answer different questions. One follows the consequences of choices, while the other holds the choices available to the judge constant.

Updating a parameter vector is an incomplete measure of adaptation. The sequence from a different parameter vector to a different decision, a different successor, a different prompt and finally a different offer is observable in the [development histories](development.json). This sequence bounds the number of paths that could provide evidence about downstream adaptation. The common-offer comparison cannot generate the missing descendants.

## Evidence by claim

| Claim | Observed evidence | Interpretation |
|---|---|---|
| Later programs perform better than the first | G5 exceeded G1 on both years for retained procedures and offers scored without selection. | Supported on the two historical citation screens under the study budget. |
| The method improves at each update | Means increased in all four conditions. One of eight adjacent changes in adaptive ranking credit passed. No G5 versus G3 credit comparison passed. | Cumulative improvement does not establish reliable gains at each step. |
| The model learns from action-specific error histories | G5 differences from blind and mixed feedback were unresolved. The within-group value of memory did not grow consistently. | The incremental contribution of the error tables is unresolved. All conditions still saw some history. |
| The supervisor improves decisions on common offers | G5 reduced regret against the original fixed gate in both years. Its savings relative to G1 cleared the adjusted bound in 2020 only. | The choice of comparator matters. Unconditional acceptance had lower observed regret than G5 in both years. |
| The supervisor learns when to reverse an acceptance | G5 reversed no G1 retention. The share of withdrawals that lost terminal credit increased in both years. None of ten secondary targeting contrasts passed. | Changes to the mix of decisions do not establish better withdrawal targeting. |
| Gate evolution improved subsequent search | Only three paths met the required sequence of changed decisions and descendants. On nine paths, the adaptive and fixed conditions shared the call for the G5 offer. | Exposure was insufficient. On the three divergent paths earlier decisions and stochastic proposal generation both contribute to any later difference. |

## Limits on the scientific claim

The use of earlier publication years provides disjoint bibliographic records after filtering. Both samples use the same retrieval service, eligibility criteria, rankers and citation endpoint. The filters removed a substantial fraction of citations and some reviews. Citation identity does not determine whether an article is scientifically persuasive. This evidence does not extend to experimental success or prospective discovery.

The common bank contains 192 logical upgrades from 147 distinct requests. Offers that fail, repeat or give the same payoff vector remain in the bank by design. In each year 137 group gain vectors are distinct. The number of independent paths remains twelve. The resampling analysis conditions on the realized offers and does not reproduce the entire stochastic data-generating process. The most extreme interval limits depend on a small number of draws. Comparisons close to a threshold should be reported with their estimates and intervals.

The paper can distinguish better search results from evidence about the process of improvement. The first is supported for the first and fifth checkpoints of this study. A central claim of sustained recursive improvement would require reliable incremental effects of feedback, enough changes propagated through actual successors, and a clear advantage over inexpensive rules. The available data do not meet those requirements.

## A discriminating next experiment

Before collecting further assessment data, compare the candidate gates on completed development histories. Count how often an available alternative would change inheritance, especially when the current gate would retain an offer. The [reachability analysis](reachability/README.md) separates an inadequate proposal set from a gate family that cannot alter a given decision. The [one-step correction](repair/README.md) illustrates why historical fit alone is a poor eligibility criterion.

A prospective test could randomize which eligible decision rule acts at comparable, observed points of disagreement. Follow both branches through later proposals under the same resource ceilings, retaining failed calls in the assigned arm. Define the eligible population using information available before observing trial or terminal outcomes. Report outcomes across all visits as well as the conditional effects among disagreements. Treat forced disagreement as a separate intervention. It would change the scientific question if substituted for spontaneous adaptation.

Test the resulting prediction on an independently obtained task with substantive expert judgments. Keep a simple query-specific strategy, unconditional acceptance, identical trials without withdrawal and rate-matched attribution. Determine the number of independent paths using development variation and the smallest meaningful change. A fresh evaluation needs its own protocol and independent data. Neither more resampling of the present offers nor selecting one of the more favorable orders supplies those data.
