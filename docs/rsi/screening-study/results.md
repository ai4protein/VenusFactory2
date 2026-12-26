# Learning to screen studies and learning to change the screening rule

## Finding

The main gain came from the first ranking update, before any chain could use past decision errors. Subsequent rounds did not establish a benefit from feedback. When the same grading rule was applied to two different sets of review families, five of the six third-round decisions changed from apparently correct refusals to missed improvements. This is a case of poor transfer of the admission evidence. It does not identify a universal point at which recursive learning fails.

[Protocol](PROTOCOL.md) · [Data sources](sources.md) · [Independent checks and reproduction](README.md) · [Earlier decision benchmark](../decision-study/baseline_audit.md)

## Study population

We used final inclusion decisions from the [SYNERGY+ archive](https://github.com/asreview/synergy-dataset/tree/d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f). The 119 label files contain 494,338 review–article pairs. Across reviews, metadata totals differed from the corresponding labels in 43 record counts and eight inclusion counts. We followed the labels. There were 171,990 matches with open access and at least 20 indexed abstract positions. Fourteen reviews failed the size or inclusion requirement. Removing 8,944 occurrences of 4,112 articles found across eligible families caused three further exclusions. No group was redrawn.

The remaining 102 reviews comprised 156,952 records, 149,053 unique works and 4,010 inclusions. A work could remain in multiple reviews of the same family. For 364 works the final label varied across those reviews. No retained work spanned families. The development sample contained 48 reviews from 38 families. The 54 test reviews belonged to 25 different families. We used family averages to limit the influence of related reviews.

Within each review one known inclusion initiated retrieval. We charged it to the screening budget and excluded it from recall. The test set had 88,165 records, 1,713 additional inclusions and a total budget of 17,611 records per path. The common prefix retrieved 958 of the additional inclusions. Retrieved counts and macro recall weight reviews differently.

## Ranking and admission

The table reports macro recall in percent. Each generation is evaluated on the same held-out families after freezing the paths. The candidate row scores proposed rankings even when the admission rule declined them. Within each of the six chains, the three arms shared the first proposal.

| Ranking | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| History, retained | 67.06 | 69.96 | 70.13 | 70.13 | 70.13 |
| History, proposed | 67.06 | 69.96 | 69.77 | 72.28 | 69.91 |
| History masked, retained | 67.06 | 69.96 | 70.15 | 70.15 | 70.15 |
| Fixed admission, retained | 67.06 | 69.96 | 69.96 | 70.44 | 70.44 |

The development-selected positive centroid scored 73.82%. It averaged the TF-IDF vectors of included records from the common prefix and ranked unread articles by cosine similarity. An equal-weight combination of the six scores reached 69.02%. Static seed cosine and BM25 achieved 67.06% and 57.25%. In a [supplementary comparison](active_reference.md) the ASReview components with one or four updates achieved 68.92% and 71.84%. The latter used new labels after each batch within the same reading allowance. These are observed values in one sample.

The history arm at G4 missed 320, 348, 343, 317, 323 and 339 inclusions on the six paths (mean 331.7). The one-pass and iterative ASReview references missed 356 and 269. The family-weighted difference between G4 and the iterative reference was −1.707 percentage points (descriptive 95% interval −6.063 to 2.649). The corresponding comparison with the one-pass reference was +1.218 (−2.755 to 5.192). Article counts give greater weight to larger topics. The family averages and counts need not place methods in the same order.

We evaluated admission separately on identical directed pairs of rankers. Regret measures how much recall a decision lost relative to choosing the better method on a third family. Smaller values are better. The history rule improved from 3.460 percentage points at G0 to 2.848 at G1. It then scored 3.007, 2.954 and 3.162. Masking past reports produced 2.940 at G4. The two constant decisions both scored 5.415 by construction because every proposed change was also evaluated in reverse. The [external comparison](external/PROTOCOL.md) relaxes this symmetry.

| Endpoint at G4, history relative to comparator | Difference (pp) | Simultaneous interval (pp) |
|---|---:|---:|
| Recall vs G0 | +3.075 | −4.948 to 11.097 |
| Recall vs masked history | −0.017 | −1.402 to 1.369 |
| Recall vs fixed admission | −0.309 | −3.016 to 2.398 |
| Recall vs positive centroid | −3.688 | −12.962 to 5.586 |
| Regret reduction vs G0 | +0.298 | −0.364 to 0.959 |
| Regret reduction vs masked history | −0.222 | −1.021 to 0.576 |

Positive differences favour the history arm. Intervals use family and chain deletion, with Bonferroni adjustment over six comparisons and five degrees of freedom. There are six paired paths and one development partition. The 579,600 combinations of decisions and families per rule are dependent. The intervals cannot establish equivalence. The late minus early improvement was −3.075 points for recall and −0.608 for regret reduction. Neither endpoint showed sustained improvement.

## When did the feedback mislead the system?

All six G1 updates passed. The G2 history paths produced two acceptances, one rejection and three reversals. On the subsequent development block, each type of error occurred once. In G3 the rule rejected five proposals and reversed one. On the two feedback families, five decisions prevented a loss and one tied. On the held-out families, four rejections and one reversal instead lost recall.

For example, the third chain rejected a G3 change after gains of −11.11, +11.11 and 0 points on its three gate families. A strict requirement for positive mean gain stopped the change. The development feedback suggested the change would cost 11.76 points. On the held-out families it would have gained 3.55 points. This was a decision on a particular pool of articles. Each chain saw the same families, so the six decisions do not constitute six independent replications.

An exploratory [one-step replay](diagnostic.json) preserved all subsequent proposals. At G3 the observed rule lost 2.273 points compared with 0.129 for accepting every proposal. At G4 the direction reversed, with losses of 0.043 and 0.270 points. Automatically accepting all changes would have been harmful in that last round. Removing a single gate or audit family could change the action in four of six G3 paths. The [subset analysis](sensitivity.md) quantifies how often a small sample would disagree with the remaining families. It cannot attribute the observed reversal to sample size alone.

## What can be inferred

The study evaluates retrospective literature selection with a known positive seed. Availability of abstracts and the assisted start condition the result. It does not measure time saved in an actual review. Each path received the same number of screening and proposal opportunities. Full development feedback requires archived labels beyond the reading allowance. The masked arm retained its current state, which can convey past choices. Independent review labels were withheld from the proposal process, but the source data are public.

The study separates improved retrieval from improved decisions. It gives no evidence about protein design, clinical performance or the success of scientific experiments. It also leaves open whether self-modification can improve the admission policy itself. The original paths carried the proposed rule forward even when they rejected the new ranking. The [subsequent experiment](governance/PROTOCOL.md) instead makes a change of rule conditional on its own measured performance.
