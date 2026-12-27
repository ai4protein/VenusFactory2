# Which protein literature is independent of earlier indexing studies?

Courtesy of the U.S. National Library of Medicine. This is a dated snapshot. It may differ from current records. No endorsement is implied.

The [bibliography](https://www.ncbi.nlm.nih.gov/gene/about-generif) contained 1,075,083 distinct publication numbers. Of these, 314,513 matched historical numbers. The 760,570 unmatched numbers form an upper bound before record linkage, subject selection and exclusion by journal. The [receipt](index_capacity.json) identifies the compressed input and projection. A separate reconstruction of the historical roster counted 2,350,934 original numbers and another 230,638 from the previous 18-year census. Adding those years removed a further 14,163 numbers from this candidate pool.

The [sample design](PROTEIN_FRAME.md) selected 36,000 numbers before article metadata retrieval. We obtained all 36,000 records. The [201 successful requests](scope_log.json) covered one vocabulary file and 200 bibliographic batches. There were no failed requests in this collection. No record counts per publication in the source bibliography, expert ratings or previously reserved labels were used.

| Sequential exclusion | Removed | Remaining |
|---|---:|---:|
| Starting sample | 0 | 36,000 |
| Not English or lacking MEDLINE status | 769 | 35,231 |
| No descriptor in the protein branch | 2,974 | 32,257 |
| Historical normalized title match | 9 | 32,248 |
| All other article, alias and missing venue checks | 0 | 32,248 |
| Earlier development or assessment journal | 22,583 | 9,665 |

Among the retained records, 309 lacked a DOI and five had no simple publication year. A total of 167 had a literal title match. The [protein subject branch](https://meshb.nlm.nih.gov/record/ui?ui=D011506) includes articles with a protein-related heading, even if another subject is more prominent. This definition differs from the previous literal title requirement. See the [complete counts](scope.json).

| Nested sample | Records | Journals | Journals with ≥24 | Records outside previous fitting journals | Such journals | Such journals with ≥24 |
|---|---:|---:|---:|---:|---:|---:|
| Protein indexed | 9,665 | 1,829 | 55 | 718 | 297 | 3 |
| Also manual | 7,841 | 1,603 | 37 | 434 | 208 | 1 |
| Also literal title match | 75 | 66 | 0 | 8 | 6 | 0 |

While 26.85% of sampled numbers remained in the broadest stratum, only 1.99% remained outside previous fitting venues. The 24-record counts describe concentration within this sample. They cannot be multiplied by the inverse sampling fraction, transferred into the previous design, or treated as evidence that a new task is sufficiently powered. Keep this entire sample for availability checks only.

## Limits and consequences

The roster contains available keys. [Early search responses](../decision-memory/exclusions.md) could not all be reconstructed. Before the title indexing pilot some inventories had only citation numbers or title keys. The combined history has 2,342,092 distinct title keys and 493,723 DOI keys. These totals do not measure per-record coverage. Distinct identifiers may refer to related reports. In the source bibliography one record can cite multiple papers. Flattening the citation field loses those links. Before allocating a later study, reconstruct common-source groups under a matching source digest and exclude groups connected to the historical or survey lists. Otherwise common-source independence remains unknown.

The sample is conditioned on the presence of an entry in the bibliography. It cannot support a classification of unlisted articles as expert rejections. Any count of entries in a snapshot would measure documentation volume rather than staff time or a future change. Publication counts and editor ratings from the [separate publisher inventory](PEER_INVENTORY.md) cannot be combined. There is no new Scientist performance estimate in this survey.

## Reproduction boundary

In the original private environment, run `python -B scope_report.py` to replay without network access and `python -B -S check_scope.py` to reconstruct the sample order, history overlaps, individual projections' digests, exclusion order and capacity counts independently. The two checks share the historical input readers. Neither can reconstruct unretained XML from its digest. The repository includes aggregate counts and event receipts only. A later download can change and requires a separate snapshot.
