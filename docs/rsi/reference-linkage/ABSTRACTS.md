# The 2023 pilot and the historical 2026 searches

## Empty pilot

The [identity screen](frame.json) covered 4,618 records. All 1,220 positions from 2023, all 1,144 from 2024 and all 1,175 from 2025 matched the older inventory on each of the five identifiers. Thus no paper could enter the original 2023 pilot. No article was requested. Of the 1,079 positions from 2026, none matched that inventory. After exclusion of 71 incomplete records, 1,008 positions remained in 321 journal components. These are counts before the additional historical searches.

## Structured abstracts

Three earlier studies indexed structured abstracts with a first PubMed record date in 2026. They used the [January and February](../section-review/catalogue.py), [March to June](../section-review/pilot.py) and [July to November](../section-review/transfer/acquire.py) rosters. Their published commitments are SHA-256 hashes of the full month to identifier map, with numeric ordering within each month.

Reconstruct all eleven monthly searches with the original conditions. Use only the [NCBI ESearch endpoint](https://www.ncbi.nlm.nih.gov/sites/books/NBK25499/), identifiers only, retmax 9,999, no key, one call at a time, at least one second apart. Keep the [source usage policy](https://www.ncbi.nlm.nih.gov/home/about/policies/) and the [attempt limits](PILOT.md). Count and discard neither duplicates nor overflow silently. Do not request abstracts. Record all attempts. Commit the protocol before the first request. Store only aggregate counts and digests publicly and the ordered set of exclusion identifiers privately. Do not repeat a completed request.

Check the resulting three digests against [January to February](../section-review/flow-ee98cd211714.json), [March to June](../section-review/coverage-20744caa060c.json) and [July to November](../section-review/transfer/sampling-1977071ed12d.json) separately. A mismatch is a result of the check. A refreshed index cannot then certify historical membership. Exclude hits in every case. Report discrepancies and use an independent exclusion by query scope or mark affected candidates as having incomplete historical coverage. None of these counts informs retrieval performance.

## Remaining checks

The [return study](../return-learning/DESIGN.md) used the singular search term across 2026. It retained aggregate summaries, so it requires a separate restriction. The [program audit](../program-audits/collect.py) selected a different set of terms between February and July. The earlier [catalogues](../citation-feedback/COVERAGE.md) and the two citation frames also require identity screening. Neither a date restriction nor the absence of a match in one frame proves novelty. These stages have no access to the writing process, predictions or endpoints.
