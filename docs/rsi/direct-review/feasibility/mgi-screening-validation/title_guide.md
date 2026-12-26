# Title availability in the MGI G screening roster

The [initial audit](README.md) defined 8,126 previously unseen PubMed identifiers. The [sampling and exclusion plan](title_plan.json) was locked before the first Europe PMC request. Its SHA-256 is 66941cd68076c9ac384e1837d741a9ee3531b0eed5606bdf605d396a10e86196. The local timestamps establish the recorded sequence without external certification.

The [Europe PMC search service](https://www.ebi.ac.uk/europepmc/webservices/rest/) supplied MED bibliographic metadata using the lite response. The script requested ascending numeric PMID groups of up to 150. It used one worker and waited at least one second after each response. Only the first successful projection of identifier and title was retained for each page. The public request ledger records request and payload digests along with the local projection digest. No abstract or full text was requested or retained. All 55 calls succeeded and all 8,126 titles were available.

## Exclusion coverage

All titles underwent Unicode NFKC normalization and case folding, followed by extraction of Unicode alphanumeric runs joined with one space. The historical checks used the SHA-256 of normalized UTF-8 titles. Missing records, empty normalized titles, historical title collisions, within-year duplicates and cross-year duplicates were evaluated separately before any title removal. Every member of any duplicate set was ineligible. The private reason file preserves all reasons per identifier. Counts by first reason follow the order above.

| Source added | Additional distinct normalized titles |
|---|---:|
| Original exclusions, indexing and passage caches, GREEKC | 210,918 |
| Full 2023 search and references | 59,786 |
| Full 2022 search and references | 58,000 |
| RELISH cached metadata | 18,420 |
| TREC 2005 ad hoc cached metadata | 16,024 |
| BioASQ reference titles | 50,288 |
| BioASQ candidate titles | 741,337 |
| SYNERGY+ work titles | 444,885 |
| Early record files | 0 |
| Total | 1,599,658 |

The original exclusion stack contributed 328,704 distinct titles. Historical 2025 and 2024 Europe PMC metadata are included in its initial snapshot. The expanded check decoded only dedicated title fields from earlier mixed archives. It found 1,097,200 candidate title fields in BioASQ and 494,201 work title fields across 121 SYNERGY+ archives. Three earlier JSONL inventories have title identifiers only, and seven CSV inventories have no title column. The CLEF judgment rosters lack independent title fields. Historical title coverage is accordingly incomplete. DOI aliases, earlier uncached titles, thematic overlap and model pretraining exposure are unresolved.

## Final roster

The original exclusion stack removed zero additional records after the identifier screen. The expanded check removed three matches to older BioASQ candidate titles, one in 2002 and two in 2003. These records were all in JBC and outside the G selection. There were no empty titles or within-year or between-year title collisions.

| Year | Journal | Available | Selected for G | Outside G |
|---|---|---:|---:|---:|
| 2002 | JBC | 2,686 | 210 | 2,476 |
| 2002 | JCB | 131 | 12 | 119 |
| 2002 | PNAS | 1,049 | 66 | 983 |
| 2002 | Combined | 3,866 | 288 | 3,578 |
| 2003 | JBC | 2,944 | 226 | 2,718 |
| 2003 | JCB | 207 | 25 | 182 |
| 2003 | PNAS | 1,106 | 101 | 1,005 |
| 2003 | Combined | 4,257 | 352 | 3,905 |
| Both | Combined | 8,123 | 640 | 7,483 |

This single curation task can support a temporal comparison. The two years and three journals do not represent independent information needs. The small fraction of positive records in individual journal cohorts limits subgroup precision. This availability check made no predictions and did not evaluate retrieval, learning, or transfer.

## Reproduction

Run from the original local audit directory, preserving the neighboring source cache layout and the frozen scripts. These commands make no network requests. The first reconstructs prior PMID exclusions and confirms the original feasibility report. The second checks the title projection cache. The third reconstructs all historical title hash lists from the original local metadata and checks their immutable summaries. The fourth recomputes every exclusion and table. The fifth is a separate implementation of the joins, using sorted digest lookups and checking all six year-by-journal rows. The last three tests use synthetic records.

```sh
python -E -S -B -X utf8 audit.py
python -E -S -B -X utf8 title_source.py
python -E -S -B -X utf8 title_history.py
python -E -S -B -X utf8 title_audit.py
python -E -S -B -X utf8 verify_title_counts.py
python -E -S -B -X utf8 test_titles.py -v
```

The report SHA-256 is 153b3eb2c927f335ae081b03dd442d8ccd090c7778c5867c49c6a2d25380b9eb. The local verification commands append audit events only. The archival manifest intentionally omits raw ID lists, article titles, individual reasons, historical title hashes and service payloads. Aggregate counts can be reviewed from the public files. Exact source-level replication requires authorized access to the local bibliographic snapshots. A later retrieval can differ.
