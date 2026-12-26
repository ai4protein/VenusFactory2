# TREC Genomics 2005 external literature inventory

## Source and scope

The [OHSU archive](https://dmice.ohsu.edu/trec-gen/data.html) makes these materials available for research. The [2005 file guide](https://dmice.ohsu.edu/trec-gen/2005data.html) distinguishes the complete assessments from the positive-only file. The [track overview](https://trec.nist.gov/pubs/trec14/papers/GEO.OVERVIEW.pdf) describes expert pooling, topic types and the omission of topic 135 from evaluation. The [NIST index](https://trec.nist.gov/data/t14_genomics.html) also lists the collection. The two files used here were obtained from OHSU.

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| [genomics.qrels.large.txt](https://dmice.ohsu.edu/trec-gen/data/2005/genomics.qrels.large.txt) | 661626 | `62479267ad56ecca0f9a37d1c898a16207aa492c0d8b7f74daed6d659a3d2256` |
| [adhoc2005narrative.txt](https://dmice.ohsu.edu/trec-gen/data/2005/adhoc2005narrative.txt) | 5551 | `2887065f9bb3ed86a23c108af8e36df038147f468f7f70d83bb57c0ecfca1a83` |

This analysis concerns bibliographic relevance within an assessed candidate set. The query comes from each official narrative. The eligible range is 110–139, with 135 absent from the assessments. The range covers three topic types and is broader than protein-specific retrieval. No unjudged document enters as a negative. Human judgments concern literature relevance and cannot establish the truth of a claim.

## Closed inventory

From the research checkout, use `root = Path("../memory-validation/trec05")` and `history = Path("..")`. The RELISH v1 archive is in `root.parent`. The raw history inventories follow the [RELISH exclusions](../decision-memory/exclusions.md) layout. Local files include the two pinned inputs, acquisition attempts in `root / "log.jsonl"`, cached title pages in `root / "metadata"` and request records in `root / "events.jsonl"`. Keep source text and raw title caches local.

`trec_inventory.roster(root, history)` returns integer topic keys and lists of decimal PMID strings. Only the identifier prefix of each assessment row is parsed. The history exclusion joins all previously inventoried PMIDs with every seed and candidate in the RELISH archive, regardless of screening or relevance. Both identifier sets are checked against their pinned digests. The union contains 1,525,666 unique identifiers.

Use a single union of all roster IDs for the title cache. The existing `fetch_relish.pages` helper sorts unique strings lexicographically and uses groups of 150 for Europe PMC MED title metadata. The archived inventory spans 110 pages. The inventory reader always passes `online=False`. A missing cache page stops processing. A missing record within a complete page counts as a missing title.

| Stage | Removed | Remaining pairs |
| --- | ---: | ---: |
| All assessed topic–PMID pairs | — | 39,958 |
| Restrict to the 29 eligible topics | 15,336 | 24,622 |
| Remove historical PMIDs | 2,568 | 22,054 |
| Drop all occurrences of PMIDs shared among eligible topics | 5,587 | 16,467 |
| Remove PMIDs also present in out-of-scope topics | 777 | 15,690 |
| Remove unavailable or empty normalized titles | 8 | 15,682 |
| Remove repeated normalized titles | 120 | 15,562 |
| Drop three topics with undersized pools | 401 | 15,161 |

The exclusions in this table are sequential. Title multiplicities are computed over all returned roster titles before any title-based exclusions. Every copy of a repeated title is removed, including matches within a topic or to a title in a topic later dropped. Normalization uses `attribution_corpus._normal` for titles and queries. Historical screening operates on identifiers. It cannot rule out unlinked duplicate publications, historical aliases, related topics, or exposure in pretraining.

## Assignment and scoring

Within each topic, sort the remaining PMIDs by the ascending SHA-256 digest of ASCII `vf-period|topic|pmid`. Assign zero-based position modulo nine to a pool. A topic qualifies only if every pool has at least 20 articles. Retain each qualifying pool in full. Sort each pool by the digest of ASCII `vf-withdraw|topic|pmid` to resolve ties. Both topic and PMID are decimal strings without leading zeros. The 26 retained topics supply 234 disjoint document pools. Repeated comparisons within a topic share a query and must be analyzed at topic level. The nine pools are artificial partitions without chronological interpretation.

`trec_inventory.build(root, history)` returns aggregate inventory metadata without decoding the assessment column or ranking titles. SHA-256 values below cover compact UTF-8 JSON with sorted keys, literal Unicode and no trailing newline.

| Object | SHA-256 |
| --- | --- |
| Roster, topic to lexicographically ordered PMIDs | `0138436bfd3e53b23712450458aacd461d03a96b5eb478c571ca606bebb6875c` |
| Returned PMID to normalized title | `f43ba27fcc1d4814610f9df6602d9cfa28cd4ce18167e1dcb3249cdbb7e51046` |
| Retained topic to nine pools of tie-ordered PMIDs | `dc43441f7f95af758b07ed430aa0b6b4db3b7dfdedb19fa350e70d908bbecbe7` |

Only the explicit `score=True` call decodes grades, after checking the title and assignment digests. `relish_corpus.ranks` runs separately on each pool. Each article contributes seven integers in order, the one-based BM25, coverage, trigram, TF-IDF and Jaccard ranks, then graded and strict relevance. The official grades 0, 1 and 2 map to 0, 5,000 and 10,000 basis points respectively. Strict relevance gives 10,000 only to grade 2. The output contains `meta` and `rows`. Each row has an integer `topic` and nine `pools`. The source inventory provides no estimate of ranking performance or learning.
