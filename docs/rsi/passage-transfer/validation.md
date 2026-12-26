# Audit trail

The [local analysis seal](plan.json) was created on 26 December 2026 at 11:58:33 UTC. Source access, schema checks, label vocabulary, identifier counts and part of title acquisition preceded this seal. Ranking and policy evaluation followed it. This is a local record of analysis order. It is not an external registration. The [inventory](inventory.json) and [evaluation](evaluation.json) record separate digests. The first title collection attempt used a filename pattern that could also select a topic list, stopping on an identifier assertion. Selecting only the judgment files resolved the error. The versioned fetcher uses explicit source names.

## Independence and exclusions

The starting history contained 1,696,792 unique identifiers. The two raw archives shared 2,030 identifiers. Of these, 473 had already been excluded by history. We removed the other 1,557 from the second year before excluding documents shared across topics. Topic IDs differ by year. Related questions, common subjects, pretraining exposure and publication aliases can remain. The historical exclusion set includes only the accessible [2004 assessment file](../withdrawal-value/validation.md). The 2006 topic set draws on an earlier track and contributed only to calibration.

| Stage | 2006 calibration | 2007 assessment |
|---|---:|---:|
| Judged passages | 27,999 | 35,996 |
| Topic and document pairs | 13,933 | 22,913 |
| Distinct documents before exclusions | 11,638 | 19,470 |
| Pairs excluded by historical ID | 3,226 | 3,168 |
| Pairs excluded by previous year | 0 | 1,896 |
| Pairs excluded for multiple topics | 2,828 | 4,817 |
| Unique title requests | 7,879 | 13,032 |
| Missing titles | 28 | 41 |
| Historical titles removed | 1 | 1 |
| Repeated normalized titles removed | 11 | 11 |
| Documents lost to minimum pool size | 73 | 0 |
| Retained topics | 27 | 36 |
| Retained documents | 7,766 | 12,979 |
| Documents with a relevant passage | 600 | 1,330 |
| Documents with both favorable and unfavorable judgments | 291 | 549 |
| Retained topics with no relevant documents | 4 | 3 |

All 140 PubMed pages were received. They contained 20,842 of the 20,911 requested identifiers. The 69 missing entries were excluded before scoring. No cause was assigned to their absence. Documents with mixed passage judgments count as hits. No topic was removed for having zero relevant documents.

## Recalculation and test history

An independent source reconstruction reused only historical text normalization and the five component rank functions. It rebuilt the exclusions, pools, document labels, rank fusion and precision scores. All 9,072 entries agreed exactly. A second implementation checked every fitted review cutoff against an exhaustive search. The [decision checker](../../../scripts/evidence_lab/check_passage_transfer.py) recomputed 4,914 offer observations, 31,104 loss cells and eight adjusted intervals. The maximum absolute deviation was below 7 × 10⁻¹⁸ percentage points. Windows and Linux agreed on both panel and result digests.

The first synthetic pool test assigned an extra fixture document to the wrong topic. The test setup was corrected before the analysis seal. All 18 passage-specific tests passed on both systems. An independent code review confirmed the single ordering, supplier exchange, trial denominators and prespecified decision criteria. The [exploratory decomposition](../../../scripts/evidence_lab/passage_attribution.py) was written after the primary evaluation and checks its accounting against each of the 216 path-by-topic changes. It is excluded from the predefined comparisons.

## Model use and applicability

The first [proposal study](../trial-learning/results.md) and [generator study](../generator-inheritance/results.md) each made 78 physical requests through local Codex. Their known totals were 1,333,618 and 1,349,526 tokens, respectively. Eight timeouts across the two runs have no final usage. Shared proposals are counted once. The combined 2,683,144 tokens cover reported input plus output only. These were equal proposal opportunities with common limits. Realized token counts varied. The requested model was gpt-6.3-astra with ultra reasoning. Service-side model identity was not independently recorded. The indexing, withdrawal and passage evaluations added no model requests.

These are offline studies of previously sampled agents. A new source of judgments supplies independent document outcomes within the stated exclusions. It supplies no independent model population. No production policy was selected from these results.
