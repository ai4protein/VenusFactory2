# Can a later procedure learn more from the same feedback?

**The proposed empirical study stopped before fitting or evaluation.** The new sample supplied 666 eligible journals, 42 short of the requirement for independent update feedback. A separate simulation also failed the planned sensitivity check. We kept the projected answers closed. There were no model calls or model tokens for this study. It supplies no new estimate of how an agent performs.

The [question](IDENTIFICATION.md) is whether an inherited procedure can improve a common starting rule more effectively with the same evidence. Three results inform that question without answering it. First, in the old development data, correct feedback could look better than shuffled feedback while both yielded worse decisions than the original rule. Second, the order of the evidence often changed the direction of apparent gains. Third, a difference in the value of linking outcomes can be easier to detect than an improvement in actual decisions.

## The new sample

The [sampling frame](SAMPLING.md) was fixed at `34ae704`. The [search log](search.jsonl) reconciles 216 monthly searches with 18 annual totals. The [identifier screen](identifiers.json) was frozen at `c60d7bb` before requesting individual records. It covered 320,600 annual observations and 312,646 distinct identifiers. There were 225,372 possible observations after removing identifiers from the prior history and every remaining occurrence of a multi-year identifier.

The table shows mutually exclusive exclusions in order of application. It counts annual observations, so repeated identifiers can contribute more than one exclusion. Missing DOI was not an exclusion by itself. Of the raw observations, 29,725 had no DOI key.

| First exclusion or final status | Annual observations |
|---|---:|
| Historical identifier | 84,696 |
| Identifier repeated across years | 10,532 |
| Historical normalized title | 431 |
| Title collision in this frame | 1,066 |
| DOI collision in this frame | 21 |
| Indexing method not explicitly manual | 39 |
| Completion date outside the window | 1,418 |
| Earlier development or evaluation journal | 164,986 |
| Ineligible set of assigned headings | 7 |
| Included | 57,404 |
| Total | 320,600 |

The [inventory](inventory.json) covers 3,205 journals. Of the 666 with at least 24 eligible papers, 150 had not supplied training records in either of the previous two sampling exercises. The 1,471 complete blocks are clustered within journals. A further 15,638 papers in lower-volume journals could have been used for fitting. None were used. The period counts below overlap by journal. The number of journals represented in all three periods was 496 among the 666 eligible journals.

| Publication years | Included papers | Journals | Journals among the 666 | Papers from earlier fitting journals |
|---|---:|---:|---:|---:|
| 1990–1995 | 18,096 | 1,677 | 574 | 8,920 |
| 1996–2001 | 19,496 | 1,903 | 627 | 12,748 |
| 2002–2007 | 19,812 | 2,332 | 585 | 16,691 |

## Two separate stopping conditions

The original census required 564 journals and 2,500 other papers. Its `eligible` field describes only that floor. It provides 360 development journals and two scoring panels of 102. It leaves no separate feedback sample at the floor. During acquisition, before knowing the final census and before reading any outcomes, [the precision plan](PRECISION.md) at `d721559` added 12 six-journal feedback groups per panel. Thus the full design requires at least 708 eligible journals. After reserving development and scoring, the observed sample leaves 102 journals, enough for 17 of the required 24 feedback groups. No exclusions were relaxed, no extra years were added and no papers were reassigned to satisfy the condition.

The [planning analysis](POWER_RESULTS.md) independently found that the reference design did not reach 80% joint detection at an assumed effect of 0.10 Brier basis points per two generations. Additional study paths alone did not resolve that limitation in simulation. The [order sensitivity analysis](ORDER_RESULTS.md) kept the scoring groups intact and integrated the same decisions over 90 assignments. The resulting simulation also fell short. Neither simulation measures the actual improvement of an agent. Both failures are recorded in [the study decision](decision.json).

## Verification

The [retrieval log](retrieval.jsonl) includes 1,790 completed requests and two HTTP 500 responses. Both failures were followed immediately by successful identical retries. The failures occur on lines 1,763 and 1,768 of that file, or 1,997 and 2,002 after prefixing the search log. All 1,790 registered input pages passed the [receipt checks](check_receipts.py) after collection ended. The [frequency filter](reset_census.py) and [independent collision check](census_check.py) agreed on every year's set of eligible identifiers and the capacity counts. Both depend on one XML projection. These checks cannot verify the original source's human decisions or the unopened answer files.

Run `python -B -S verdict.py` to reconcile the public counts, receipt ordering and two stopping rules. The no-access and model-usage fields are records of how the study was conducted. They cannot be inferred from aggregate counts alone. The numerical comparison is reproducible separately, without private article data. See [controls](PLANNING_RESULTS.md), [software checks](SOFTWARE.md), [acquisition checks](VALIDATION.md) and [revision rule interface](RULES.md). The [manuscript review](CLAIM_REVIEW.md) and [methodological comparisons](CONTEXT.md) place these observations in context. Neither the production policy nor the manuscript was modified.
