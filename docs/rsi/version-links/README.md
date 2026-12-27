# Learning when to refuse or withdraw an update

An earlier version of the decision rule transferred better than either of its descendants. The decline had two different causes on the observed comparisons. Revision 3 withdrew promising updates that revision 1 would have kept. Revision 5 improved some continuation choices but declined useful trials. In a separate experiment, the initial policy refused every proposed change to its own decision rule.

These are development findings about offline supervision of bibliographic screening. The outcomes measure recovery of catalogue links and squared probability error. No experiment measured research productivity, changes to a biological system or the quality of a scientific discovery.

## The experiment

A model rewrote a pair of arithmetic expressions after each of five rounds of decisions on a historical [literature indexing task](../action-credit/README.md). One expression decided whether to try a proposed change and the second whether to keep it. Each revised rule could use the past costs of refusing beneficial changes and accepting harmful ones. All valid expressions entered the next round automatically. A trial that was declined still had an observable outcome in the offline record.

The [training comparison](REVISION.md) varied access to the prior program and the attribution of outcomes. The three branches shared their first revision within each of three request sequences. The second branch saw a zero starting expression at each rewrite but retained the earlier decision history. The third saw the current program with reassigned outcomes. Reassignment affected both stored evidence and the summaries sent to the model. Each program pooled summaries from three historical sources. These are shared exposures.

The [record of requests](revisions.json) contains all 39 numerical deliveries from local Codex. All passed validation, yielding 33 distinct pairs of expressions. The requested configuration was `gpt-6.3-astra` with `ultra` reasoning. The CLI did not identify the serving model or cost. Input accounted for 585,866 tokens and output for 35,724, a total of 621,590. The 91,392 cached input and 29,054 reasoning tokens are subsets. The three branches had the same number of opportunities, 720 seconds per request and the same response checks. Actual expenditure differed. A separate [synthetic delivery test](PREFLIGHT.md) used 78,381 tokens. No synthetic program entered the study.

## Transfer to a new task

The new task was to decide when to change the estimated probability that a proposed preprint and a journal record correspond. [Screening](screen.json) retained 5,328 reciprocal pairs from 24,234 journal records. All met a broad title or abstract query. The title of the journal article contained one of the two literal search terms in 784 cases. Previous evaluation journals, available historical aliases and ambiguous families were excluded. Title versions and corpus statistics come from a retrospective catalogue. See the [collection and exclusion audit](EXECUTION.md).

Two measures left little scope for improvement.

* [Closed library](ceilings.json). BM25 recovered 5,284 of 5,328 reported counterparts at rank one. Eleven others fell outside the candidate union, leaving at most 33 recoverable errors. This falls below the [planning threshold](RETRIEVAL.md) of one extra link per hundred queries. Restricting the analysis to the 2,031 pairs with changed titles would change this conclusion and the population.
* [Title-limited library](library.json). Of 3,090 queries in 2021, 452 had a counterpart in the smaller library. A fixed fusion method recommended the correct counterpart for 449. A ridge logistic estimator selected on 2020 made 18 classification errors, all missed matches. The [fixed review queue](LIBRARY.md) of 309 captured all 18, leaving no additional classification errors to cover. We stopped both superiority claims.

The [transfer comparison](TRANSFER.md) targets a separate, continuous outcome. Four alternative estimators were fitted without 2021 labels. The 2021 records formed seven disjoint groups of journals with five waves each. Of 832 journal keys, 401 also appeared in the earlier fitting or selection years, accounting for 2,358 queries. Each wave used two preliminary batches, a trial batch and a final audit batch. All revisions began each group with empty history and received the same opportunities. The first wave provided experience. Later waves measured how well each program could use that experience.

### Did later revisions improve more?

One Brier basis point equals a reduction of 0.0001 in squared probability error. Declining earns zero. Withdrawal earns half the trial gain, and retention earns half the sum of the trial and audit gains. The table reports mean returns per scheduled offer in waves two through five. Each cell averages across the same seven groups and three program sequences. These comparisons share offers and evidence.

| Program-writing condition | Revision 1 | Revision 3 | Revision 5 |
|---|---:|---:|---:|
| Inherit the program | 1.703774 | 1.605821 | 1.572560 |
| Reset the program in the prompt | 1.703774 | 1.537876 | 1.464580 |
| Inherit with reassigned feedback | 1.703774 | 1.330239 | 1.461078 |

The inherited fifth revision exceeded the fixed supervisor (−0.426601) and the earlier statistical learner (1.224050) but fell below always withdrawing after a trial (2.152076). Both increments were negative. The [development criteria](transfer_results.json) failed. A comparison of the final policy against the fixed rule alone would have suggested improvement.

[Decision attribution](attribution.json) located the first decline in 14 decisions to withdraw instead of retaining, all costly. They arose from five distinct offers in four journal-group waves. The second decline involved 31 changes of admission and six changes of continuation on common admissions. Dropping one journal group could reverse the second decline. Correctly linked feedback for the fifth revision beat reassignment by 0.075036 basis points. One changed choice accounted for that entire difference among 336 paired positions. Its audit batch contained 23 records from one journal.

[Exchanging the two expressions](exchange.json) and replaying each hybrid with its own history yielded contributions of 0 and −0.097953 for entry and continuation in the first interval. In the second they were −0.096907 and +0.063646. Each contribution averages the two orders of substitution. It includes effects transmitted through subsequent evidence. These diagnostic analyses followed inspection of the aggregate results.

### Could the incumbent govern its own replacement?

The [replacement experiment](REPLACEMENT.md) used each proposed program as a change to the decision procedure itself. Each of the first five journal groups evaluated one revision. The last two groups evaluated the final installations. This reuses the transfer groups. All proposal programs had already been generated. The installation path could change the next comparison but could not change the next proposal's content.

On the [observed path](replacement.json), every writing condition refused all 15 replacement opportunities. The three shared first proposals would have earned positive returns under their contemporaneous continuation decisions. The other twelve in each branch had no strictly positive trial value. With the initial zero correction still in place, the policy could store these errors but could not act on them. No rollback of an installed successor occurred.

The [post hoc checks](BOOTSTRAP.md) found 480 of the 2,520 ordered five-group schedules yielded no admission on any of the three sequences within a branch. A forced first installation still led the inherited programs to reject all twelve subsequent proposals. These [counterfactuals](bootstrap.json) show sensitivity to exposure. They do not establish that choosing a different order would improve outcomes.

## Reproduce the calculations

From this directory in a complete checkout, use Python 3.12 or later with the standard library.

```sh
python -B -S verify.py
```

The public numerical replay checks the [historical attribution experiment](CREDIT_RESULTS.md), [decision support](SUPPORT.md), training paths, aggregate offers, transfer decisions, replacements and diagnostics. Independent implementations reconstruct the decisions from the published expressions. The 8,400 transfer decision rows and 405 replacement rows reuse the same seven groups. They are verification counts.

A holder of the original protected projections can separately replay the upstream stages with `python -B screen.py`, `python -B residue.py`, `python -B -S ceilings.py`, `python -B -S library.py` and `python -B -S transfer.py --freeze`. Historical exclusion checks also require the earlier private inventories and their original runtime dependencies. Local transcripts permit revalidation with `python -B -S revision.py`. Public files omit raw prompts, answers and article-level records. Catalogue membership, token usage and model identity cannot be independently reconstructed from aggregate outcomes alone. No replay command requires a live model request.

The evidence supports further study of error attribution and of the first installation decision. A test of recursive improvement still requires independent episodes, interventions that reliably change both decisions, and new proposals that depend on which rule the system actually adopted.
