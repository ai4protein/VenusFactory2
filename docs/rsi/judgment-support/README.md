# When a document benchmark cannot distinguish upgrade policies

Historical labels helped choose between classifiers. In the comparison restricted to the eight title classifiers, **all 1,120 choices agreed with a fixed ordering**. When the same exercise was applied to actual changes in the procedure for making those choices, the development sample lacked examples of harmful withdrawals in its original order. The separate test papers were not scored.

## Records and exclusions

The [NCBI BioCreative VI evaluation repository](https://github.com/ncbi-nlp/BC6PM) provides the original document judgments. We used the two triage files in its JSON archive. Neither relations nor abstract text were used as features. A request to the repository contents API returned a rate limit error. The [source record](inventory.jsonl) includes the failure, the digest of the published archive and the subsequent title and identifier audit. The first three probes checked the directory listing and field availability. The triage audit parsed the labels and included them in the integrity digest. Its exclusion criteria used only identifiers and titles. The class balance of the retained test papers was not used or reported.

| Original partition | Records | Earlier PMID | Additional earlier title | Remaining |
| --- | ---: | ---: | ---: | ---: |
| Training | 4,082 | 3,067 | 1 | 1,014 |
| Test | 1,427 | 623 | 0 | 804 |

An independent identifier audit used 2,076,451 prior PMIDs and 1,821,332 distinct hashes of normalized titles. No retained identifier or available normalized title exactly matched the prior inventories. Some earlier sources lack titles. Alternate versions, papers about the same study and exposure during language model training cannot be excluded. Publication and topic independence are different requirements.

Only the 1,014 eligible training papers entered the diagnostic. They included 501 positive and 513 negative judgments. The shared reference comprised 414 papers. The other 600 formed 20 blocks of three sets of ten. The [first plan](PILOT.md) specified the split, features, forecasts, controls and eligibility check. The [second plan](UPGRADES.md) followed that diagnostic and preceded the upgrade replay. Neither constitutes external preregistration.

## Choosing a classifier

The [original evaluation](pilot.json) used floating-point cosine similarity for the 15-neighbor vote. Independent review identified ties separated by rounding. Reference ordering changed the predicted probabilities for four papers in the word unigram model. Its Brier loss changed from 0.257514 to 0.257664. The [corrected calculation](corrected.json) orders by an exact fraction proportional to squared cosine for a fixed query. Both versions retain per-set costs. Each document's squared loss was rounded to the nearest trillionth before summation.

| Mean regret per period, percentage points | All nine methods | Eight title classifiers |
| --- | ---: | ---: |
| Trial on a positive first observation, continue on a positive cumulative gain | 1.930364 | 1.978299 |
| Same decisions incorporating the other 19 blocks | 1.094979 | 1.083368 |
| Incorporate the same history and continue every trial | 1.098055 | 1.083368 |
| Incorporate the negative of historical performance | 7.452290 | 7.801176 |

When the constant reference was omitted, the historical forecast reduced mean squared error from 0.015947 for the zero forecast to 0.009907. Every initial branch had beneficial and harmful alternatives in at least 16 blocks. The direction of the result did not depend on including the constant reference. These are retrospective comparisons. The history uses 570 labeled documents outside the focal block and is unavailable to the first row of the table.

A [post hoc comparison](static_sign.json) checked whether either new observation influenced the action. In all 20 folds the eight title classifiers had the same order of historical mean loss. The history policy accepted 560 changes and rejected 560, agreeing in every case with a decision based only on that order. The entire 0.894931 point saving over the first rule was reproducible without revising any decision after trial. In the full comparison only five of 1,440 decisions differed from the historical sign rule, yielding a further 0.000809 points. The [additional calculation](static_sign.py) also omits one block at a time and recomputes the historical means. The earlier deletion ranges removed terms from the reported mean without refitting.

## Choosing whether to replace a learner

The [offers](offers.json) comprise the 48 actual G2–G5 proposals and their incumbent rules from [the five-generation study](../feedback-operator/decisions.json). Each offer was evaluated regardless of its original fate. The diagnostic made no new model requests. A positive saving is the parent's regret minus the candidate's regret. The differences are exact integer totals before conversion to basis points. A single-block fit excludes that entire block. The three-block fit excludes the entire assessment triple. Within each fit the historical mean for a training block excludes that block as well.

Of 48 offers, 43 changed at least one block cost and 32 had both positive and negative savings across the 20 blocks. The 48 vectors of differences contained 41 distinct values. The [three-block evaluation](bridge.json) gave the following counts over six disjoint triples. A benefit is the change in two-period reward if the specified original action is reversed. Multiplying offers by triples gives 288 repeated comparisons, with shared reference models, publications and histories.

| Initial action | Harm from switching | Tie | Benefit from switching | Triples with harm / benefit | Paths with harm / benefit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reject | 23 | 176 | 25 | 6 / 6 | 10 / 11 |
| Accept | 13 | 18 | 22 | 4 / 3 | 8 / 10 |
| Withdraw | 11 | 0 | 0 | 3 / 0 | 8 / 0 |

The decision to begin a trial and the decision to end it answer different questions. All 11 withdrawn trials had already lost value during the trial period. Continuing would have lost more in every case. The original order therefore supplies no example of a mistaken withdrawal. The [support requirement](UPGRADES.md) of at least four triples and eight paths for each sign failed for both acceptance and withdrawal.

### Sensitivity to period order

A [post hoc replay](order.json) assigned all six possible orders to the same three observations within each triple. Each order was used consistently across the six triples. The underlying fits did not change. The digits denote the original periods in the order used for screening, trial and final assessment.

| Order | Withdrawal helped | Tied | Withdrawal harmed |
| --- | ---: | ---: | ---: |
| 123 | 11 | 0 | 0 |
| 132 | 8 | 0 | 6 |
| 213 | 4 | 0 | 3 |
| 231 | 6 | 0 | 6 |
| 312 | 0 | 0 | 8 |
| 321 | 0 | 1 | 0 |

No order met the support criterion. Reordering changes which trials begin as well as which are withdrawn. It does not estimate the effect of reordering a fixed set of withdrawals. The original decision to withhold the test partition stands. None of these development exercises provides evidence of improvement across generations.

## Reproducibility

Run `python -E -B -S -X utf8 verify.py` from this directory. The [checker](verify.py) reconstructs both versions of the initial comparisons from the cost panels, checks the earlier proposals against the previous ledger, refits the historical learners and repeats the order and fixed ranking diagnostics. An independent calculation reproduced 960 single-block and 864 three-block differences. These checks do not independently establish that an annotation reflects the merits of a scientific claim.

Regenerating document predictions requires the local title projections and previous exclusion archives. The original [audit script](overlap.py) is archived for inspection. Its original location was a sibling of the local research checkout and the historical cache directories. The two classifier scripts take a training-only file of ordered triples (PMID, normalized title, binary relevance), encoded as compact JSON with ASCII escapes and a trailing LF. The projection digest is checked before fitting. No article text, test predictions, individual judgments or private caches are distributed here.
