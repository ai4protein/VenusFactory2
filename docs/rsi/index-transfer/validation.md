# Reproduction and exclusions

## Sources and failed access

The first candidate for an independent judgment source was the Scientific Abstracts assessment task from the TREC Precision Medicine track. The NIST assessment files for [2017](https://trec.nist.gov/data/precmed2017.html), [2018](https://trec.nist.gov/data/precmed2018.html) and [2019](https://trec.nist.gov/data/precmed2019.html) returned HTTP 403 during acquisition. A directory request also returned 403. Two public alternative dataset listings contained references to loading code. A third returned HTTP 401. No TREC Precision Medicine judgments entered the study. The [preparation log](requests.jsonl) also records small metadata schema probes. These checked field availability, not ranking performance.

For the separate indexing task, the union of four quarterly searches returned 24,691 unique records. The annual search count agreed. All five search requests and 206 EFetch pages were logged in the [request ledger](metadata.jsonl). Each page is bound to the digest of the received response and of the projected metadata. Only the latter are retained locally. See [source notes](README.md) for the year, record fields, and NLM references.

## Accounting for the source records

| Step | Excluded at this step |
|---|---:|
| Indexing method other than Manual | 8 |
| Indexing completion outside 2008 to 2010 | 118 |
| Missing the title term | 0 |
| Historical PMID | 3,688 |
| Historical title after PMID removal | 0 |
| Repeated normalized title within year | 29 |
| Final incomplete group | 40 |

The exclusion inventories contained 1,675,807 identifiers and 132,396 normalized titles. Identifier exclusions cover more historical inventories than title exclusions. The latter cover both review samples and their complete source bibliographies. After filtering, 20,848 articles were eligible. The 102 complete groups used 20,808 articles as 612 queries and 20,196 candidates. No document occurs in two groups. Subject matter can recur across groups, and broad headings induce dependence among query outcomes.

## Order and verification

The [analysis plan](plan.json) was locally sealed on 26 December 2026 at 11:04:58 UTC while the generator study was still in development. Its checksum was `36b52bbc8f1a62b0f0d125c400b314bf35f40b709e427c35ad3fd622cd8f4b35`. This predates review transfer scoring. The [inventory](inventory.json) was computed without inspecting subject labels for inclusion. Scoring required complete histories from both preceding experiments and the sealed evaluation of the second. Local receipts are not an external registration.

The complete Windows regression selection passed 469 tests and 274 subtests. The Linux selection passed 919 tests and 274 subtests. Its two skipped optional ASReview tests ran on Windows. Both selections include the title-panel checks and the independent supplier and document fold tests. No production default changes were included.


An independent reconstruction from the archived source projection checked 176,256 ranking scores (88,128 under each definition), with zero discrepancies. A separate implementation checked 44,064 numerical cells and 16 adjusted intervals. Its largest absolute discrepancy was below 2.09 × 10⁻¹⁷. The Windows and Linux verification reports agreed after JSON parsing. These checks address the numerical implementation. Scientific relevance judgments would require a different source.

| Artifact | SHA-256 after LF normalization |
|---|---|
| [Title ranking scores](panel.json) | `70bc987fa98cd9862b5d105ed1c559da1ba47fc67e31fe1d335ee46e195ff600` |
| [Losses and comparisons](results.json) | `e1dc12e8ba8e4b31be89c9fd92e668597800dc7daa4ca5f00423b8f77d7e03b2` |
