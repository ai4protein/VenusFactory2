# Learning admission decisions from delayed outcomes

**Decision quality did not improve consistently.** The learning rule changed which procedures were retained in three of 48 decisions relative to applying a frozen rule to those same proposals. One change helped in the next cohort and two hurt. In an independent set of twelve new proposals, both rules avoided every loss. The live learning arm finished with a lower mean 2025 prediction loss than the frozen arm. One of four tasks accounted for that advantage. These observations distinguish a functioning update mechanism from evidence of sustained self-improvement.

## Study population and comparisons

The [primary sample](provenance.json) contained 9,000 unique MED articles from 2011–2025. Panel A used the queries protein content, concentration and levels. Panel B used protein kinase, degradation and family. The two outcomes were the presence of a PDF flag and five or more citations in Europe PMC at the time of retrieval. Citation counts depend on publication age. Index records can change, and the study does not reconstruct what was known on the publication date.

Each panel and endpoint gave a separate task. Three proposal prompts emphasized stability of small groups, interactions or temporal variation. Within each draw the four tasks shared a decision rule. The two arms shared the first proposals and saw their own subsequent histories. The learning rule adapted admission thresholds to past errors. Its comparator kept the initial adjustments fixed at zero. Both arms could change their active search procedure and its threshold for future proposals. Model parameters were unchanged.

A positive gain denotes a reduction in Brier loss. Regret is the loss incurred relative to choosing the better of the proposal and its parent on the follow-up sample. A correct decision or an exact tie has zero regret. All effect sizes below are in **millionths of Brier loss**, with journal-clustered standard errors in parentheses where applicable.

## Decision errors in the live search

There were 84 unique proposals. The evaluator accepted 30, rejected 32 and rolled back 22. On the following year's articles, 37 decisions were supported, 16 tied and 31 were wrong. The errors comprised 18 harmful acceptances, eight beneficial proposals rejected and five beneficial proposals rolled back. Every attempted proposal and its later effect appear in [decisions.csv](decisions.csv).

The first 12 decisions are shared. They appear in both arms below and only once in the preceding counts. Each subsequent row contains 12 decisions per arm. The numbers in the error columns are false acceptances, false rejections and false rollbacks, in that order.

| Generation | Learning errors | Frozen errors | Learning regret | Frozen regret | Learning advantage on its own proposals |
|---|---:|---:|---:|---:|---:|
| G1 | 6 / 0 / 1 | 6 / 0 / 1 | 1,321 | 1,321 | 0 |
| G2 | 2 / 2 / 1 | 2 / 0 / 2 | 710 | 11 | −23 (52) |
| G3 | 2 / 2 / 0 | 3 / 2 / 0 | 112 | 593 | +32 (32) |
| G4 | 1 / 1 / 0 | 2 / 1 / 1 | 129 | 29 | −36 (27) |
| All rounds | 11 / 5 / 2 | 13 / 3 / 4 | 568 | 488 | −7 (17) |

The two live arms can encounter different proposals and parents. Fewer mistakes need not entail lower loss. The learning arm made 18 errors in 38 non-tied choices, compared with 20 in 42 for the frozen arm. Its mean regret was higher. The last column instead compares the learning decision with the frozen decision on the **same** learning-arm proposal, parent and follow-up articles. The mean advantage was −6.59 (16.70). The study provides little evidence that the update improved selection. See [error counts](errors.csv) and [states](states.json).

### Why a correction can become another error

Three retention changes occurred in the paired replay. Each entry below compares the proposed procedure with its original parent, independently refitted at the indicated date. Positive values favour accepting that proposal.

| Proposal | Frozen → learned | Follow-up year | Follow-up gain | 2025 gain |
|---|---|---:|---:|---:|
| B citations, draw 1, G2 | Accept → reject | 2018 | +272 | −5,757 |
| A PDF, draw 2, G3 | Accept → roll back | 2021 | −389 | +1,816 |
| A citations, draw 1, G4 | Roll back → accept | 2024 | −434 | −801 |

For the last case, the two searches tied in the audit after both selected a constant. Feedback on an earlier false rollback raised the audit score just above zero. The newly accepted proposal increased loss in both subsequent comparisons. Removing only the false-rollback increments prevented this change in the [exploratory omission analysis](omissions.csv). The same analysis holds observed histories fixed. It cannot recover a different subsequent sequence of model responses.

The first two examples highlight a limitation of using one later year to label an error. In a post hoc check of the 84 proposals, 66 had nonzero gains at both follow-up and the 2025 evaluation. Of these, 33 changed sign and 33 retained their sign. The sign changed in 10 of 12 at G1, 10 of 17 at G2, 4 of 18 at G3 and 9 of 19 at G4. These counts compare the signs of the two gain columns in [the decision table](decisions.csv) using the protocol floor. The observations share articles, and the contrasts change with the refitted search and the evaluation cohort. They cannot determine how much of the change arose from temporal drift, reselection or sampling error.

## Can later generations improve the search more effectively?

We evaluated each retained checkpoint against the founder on the same 600 articles from 2025 across 370 journals. The last column compares the gains of the proposals **before** admission, each measured against its own current parent. See [all trajectories](paths.csv) and [paired contrasts](contrasts.csv).

| Checkpoint | Learning gain | Frozen gain | Learning advantage after selection | Difference in proposal gain |
|---|---:|---:|---:|---:|
| G1 | 1,873 | 1,873 | 0 | 0 |
| G2 | 1,619 | 635 | +984 (442) | −441 (261) |
| G3 | 2,478 | 612 | +1,867 (740) | −1,438 (682) |
| G4 | 2,582 | 1,835 | +747 (544) | −1,758 (526) |
| G4 minus G2 | +963 | +1,200 | −237 (263) | −1,317 (569) |

The learning arm gained a further 104 at G4, whereas the frozen arm gained 1,223. The resulting contraction in the gap was 1,119 (321). The frozen arm caught up despite starting the round behind. This is distinct from a decline in absolute performance. The raw proposal comparison also depends on how much room remains for improvement over the current parent.

The G4 advantage was −575 (334) for A PDF, −116 (267) for A citations, −290 (623) for B PDF and +3,969 (1,908) for B citations. Excluding B citations gives a descriptive mean of −327 across the remaining tasks. Across draws, the four-task mean was −123, +924 and +1,441. These three draws used different prompt emphases. The clustered errors condition on the fitted programs and do not represent variation across independent model samples.

## Independent decisions

The [transfer sample](transfer/provenance.json) contained 3,000 previously unused articles from 2021–2025. Panel C covered protein abundance, sequence and production. Panel D covered recombinant, membrane and plasma proteins. Twelve fresh proposals used the founder as their parent. Each was evaluated once at each of five checkpoints for each of three learners. The 600 final articles spanned 351 journals.

All twelve proposals increased 2025 loss, by 3 to 3,424 in the scaled units. The initial rule rejected ten and rolled back two. Every later checkpoint did the same. The primary contrast in mean regret between G0 and G4 was exactly zero. The G4 minus G2 change was also zero. The baseline already achieved the lowest attainable regret on these proposals. The test could detect harmful adoption but had no opportunity to measure recovery of a missed beneficial update. The 180 [evaluations](transfer/decisions.csv) are repeated applications to twelve proposals. See the [paired comparisons](transfer/contrasts.csv).

## Supplementary comparison of both directions

We added one [exploratory challenge](challenge/PROTOCOL.md) after observing the ceiling in the independent sample. Three thousand additional articles came from six new queries, with 600 articles from 368 journals in the evaluation year. Panel E covered serum protein, dietary protein and protein intake. Panel F covered protein homeostasis, turnover and metabolism. We kept all rule versions unchanged.

For each of four tasks we compared the founder and three fresh proposals in all six pairings. We also reversed the direction of each comparison. Each of the 24 pairs thus supplied one choice in each direction, with the threshold of the current parent. This design can assess discrimination between better and worse choices. It cannot estimate the prevalence of useful updates among model proposals. Three pairs were tied on the evaluation cohort. The remaining 21 pairs supplied 42 non-tied directions, each evaluated by three learners. The resulting 126 choices per checkpoint share programs and articles.

| Rule version | Correct among 126 | Mean regret | Reduction vs G0 (SE) | Reduction vs previous version (SE) |
|---|---:|---:|---:|---:|
| G0 | 51 | 901.75 | 0 | — |
| G1 | 53 | 853.19 | +48.56 (21.07) | +48.56 (21.07) |
| G2 | 55 | 841.40 | +60.35 (23.27) | +11.79 (9.42) |
| G3 | 54 | 889.37 | +12.38 (9.52) | −47.96 (20.87) |
| G4 | 51 | 901.45 | +0.30 (0.61) | −12.08 (9.45) |

The largest improvement occurred at G2. By G4 the difference from G0 was only 0.30 (0.61). Regret increased by 60.05 (23.17) from G2 to G4. The G4 reductions for the three learners were −71.95, +72.84 and 0. The similar pooled losses therefore conceal opposing changes. [Full comparisons](challenge/contrasts.csv) include task and learner estimates.

### Which updates erased the early advantage?

The G3 decline in this challenge came from three changes in a single task, citation counts in panel F. A false rejection on the A PDF task in each of learners 1 and 3 increased the gate adjustment for proposals that changed the selected partition. Learner 1 also recorded a harmful acceptance in A citations. For two F citation comparisons, the combined gate scores rose from −0.03077 to +0.00871 and from −0.02962 to +0.03436. Both decisions switched from rejection to acceptance. Both audits favoured the change. The 2025 losses nevertheless increased by 3,453 and 3,496. A third newly accepted change saved 43. Summing the effects over the 144 evaluations, including ties, gives the 47.96 increase in mean regret.

At G4, an accepted A citation change that subsequently lost ground lowered learner 1's adjustment for unchanged audit partitions. The adjusted score for a tied audit fell from +0.00042 to −0.03535. Three useful changes previously retained by that learner were rolled back, with foregone gains of 158, 1,539 and 43. A fourth reversed proposal tied. Another change from rejection to rollback left retention unchanged. The [transition table](challenge/changes.csv) gives the contribution of every changed choice. The [horizon comparison](horizon.csv) summarizes how often later evidence contradicted the feedback that drove learning.

These observations identify a specific problem with sharing a single correction across tasks. A short-term error on one endpoint can move a marginal decision on a different endpoint across zero. The evidence does not establish that a different pooling strategy would perform better. The timing of the decline also differs between the live search and this fixed comparison. No generation can be identified as a general point of failure.

## Resources and scope

The desktop client requested `gpt-6.3-astra` at `ultra` effort using Codex CLI 0.180.0-alpha.5.1. Each request had a 360-second timeout, a common response format and four candidate partitions plus a constant comparator. The historical arms had equal request and evaluation budgets. Actual token use differed. The client did not return an independent model identifier or a price.

| Allocation | Calls | Input tokens | Output tokens | Total tokens |
|---|---:|---:|---:|---:|
| Common G1 | 12 | 173,838 | 5,564 | 179,402 |
| Learning G2–G4 | 36 | 534,797 | 18,286 | 553,083 |
| Frozen G2–G4 | 36 | 534,709 | 18,970 | 553,679 |
| Independent proposals | 12 | 173,854 | 5,844 | 179,698 |
| Supplementary proposals | 12 | 173,856 | 5,720 | 179,576 |
| Total | 108 | 1,591,054 | 54,384 | 1,645,438 |

All 108 proposals had usage records. The totals include 379,648 cached input tokens and 38,991 reasoning tokens within the corresponding columns. See the [initial 96 calls](usage.csv) and [additional 12 calls](challenge/usage.csv). The same 12 shared first proposals are counted once. A decision error is distinct from a failed request. All model requests returned usable responses. All mistaken decisions remain in the analysis.

This study evaluated adjustment of search decisions on retrospective literature metadata. It does not show that repeated correction improves the ability to improve, and it provides no estimate of protein engineering performance. The learning rule remains optional in the private notebook. The original admission rule remains the default.
