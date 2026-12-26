# OHSU TREC 2005 MGI literature triage feasibility

The [OHSU research archive](https://dmice.ohsu.edu/trec-gen/data.html) permits research use. The [file guide](https://dmice.ohsu.edu/trec-gen/2005data.html) separates the categorization track from the ad hoc relevance task. This audit uses the G subtask of categorization. The 2004 categorization corpus uses the same papers. Reusing it would not provide another independent collection. See the [2005 protocol](https://dmice.ohsu.edu/trec-gen/2005protocol.html) and [track overview, Tables 7 and 9](https://trec.nist.gov/pubs/trec14/papers/GEO.OVERVIEW.pdf).

## Source verification

Only these four files from the [official 2005 directory](https://dmice.ohsu.edu/trec-gen/data/2005/) were requested. The first connection was blocked by the local sandbox. One authorized retry and the three other requests returned HTTP 200. The local request ledger records the start and completion or failure of every attempt. No authentication or redirects were used.

| Local file | Bytes | SHA-256 |
|---|---:|---|
| train.crosswalk.txt | 204728 | 17b5e8bb86468e03faeaa8a0f3ce140308261ea19aea912f3570ada7d6ed9766 |
| test.crosswalk.txt | 197166 | b04cb7184fc893a4d0d4f4b5837bcc2c45ed7bbabf1f75adbec21f8145c557ff |
| Gtrain.txt | 4158 | 074e34110b7709f841d0a5f03b89ab0a9b5978bfe9bdef66501c4443c6cd1e4c |
| Gtest.txt | 4662 | cebeb8483d794a96e74bce138992d651ff47dfea176ba685f92eee63797445d8 |

Each crosswalk consists of four tab-separated fields in the observed order Highwire filename, PMID, journal code and year. The protocol lists PMID before filename in its description. Use column two for the identifiers. Both identifiers and filenames were unique within each year. The journal counts matched the official three-journal subsets in both years. Each G file lists one distinct PMID per line. All listed identifiers were present in their own crosswalk. No PMID was shared between years.

The positive class denotes selection for further GO curation. Negative means absent from that year's G list within the verified crosswalk. The distinction applies to this particular screening decision. A paper outside the cohort has no label under this rule. These are historical curation assignments, with no inference about the truth or importance of any scientific claim.

## PMID exclusion

| Year | Initial total | Initial positive / negative | Prior overlap | Overlap positive / negative | Remaining total | Remaining positive / negative |
|---|---:|---:|---:|---:|---:|---:|
| 2002 training | 5,837 | 462 / 5,375 | 1,970 | 174 / 1,796 | 3,867 | 288 / 3,579 |
| 2003 test | 6,043 | 518 / 5,525 | 1,784 | 166 / 1,618 | 4,259 | 352 / 3,907 |
| Combined | 11,880 | 980 / 10,900 | 3,754 | 340 / 3,414 | 8,126 | 640 / 7,486 |

The history starts with the prior exclusion snapshot, then adds the complete 2008 indexing inventory, both 2006 and 2007 passage rosters, the entire GREEKC roster and all 2009 index records. We recomputed the 2023 and 2022 additions from all MED identifiers in the two complete searches and every reference in the 600 selected bibliographies in each year. Rejected documents still contribute to the exclusions. The historical union contains 1,850,983 PMIDs. The SHA-256 digest of sorted decimal strings in compact JSON is ee9144c7904bbe6bbf289b2dfed754fde01e4139a13cab64cc299e3c3a4f8c5a. The retained set digests use sorted decimal IDs, one per line with a final LF. The full exclusion counts and digests appear in the local feasibility report.

## Replay

Run the following from the directory containing this note. The original acquisition and initial record step are complete. The default operations below read the cached inputs only. The final check appends one verification event to audit.jsonl.

```sh
python -E -B -S -X utf8 acquire.py
python -E -B -S -X utf8 audit.py
```

The replay requires the neighboring venus-research checkout and the original historical metadata cache directories. Its source and response digests must agree with feasibility.json. The report SHA-256 for this local run is c027246a124a940cbb574a7a08c79fbcfd05adc8b9abd543d7d811e159ec37d1. A fresh acquisition in a separate directory can invoke acquire.py with --fetch and audit.py with --record after placing the scripts alongside the expected historical caches. Fresh timestamps give a different ledger hash. Compare the four source hashes, history digest, journal counts and retained set digests across acquisitions. Keep the raw source files private to the working directory.

## Interpretation

This inventory establishes the available size after PMID exclusion only. No new article titles, abstracts or full text were requested. Title aliases, DOI overlap, later metadata availability and related subjects remain unresolved. A subsequent title-only retrieval assessment would require a separate design, including a locked query from training material and an assessment of missing or repeated titles. The G outcome provides one screening topic in three journals. Pool partitions, rankers and repeated queries cannot increase the number of independent topics. No ranking, model request, policy fit or decision evaluation is part of this audit.
