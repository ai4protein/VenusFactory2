# Recovering citations from review titles

## Bibliographic source

This task asks how often the first ten records returned for a review title appear in its indexed bibliography. The [acquisition script](../../../scripts/evidence_lab/fetch_trial_titles.py) uses the [Europe PMC REST service](https://www.ebi.ac.uk/europepmc/webservices/rest/) for bibliographic metadata. Its search expression is

```
SRC:MED AND PUB_TYPE:"Review" AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:[2025-01-01 TO 2025-12-31] AND OPEN_ACCESS:Y
```

The local snapshot contains 1,596 search results. The selector checks source, identifier, first publication date, the title term, open access and availability of references, and excludes earlier PMIDs. There were 1,308 eligible records with 1,308 distinct normalized titles. In ascending SHA-256 order of `vf-trial-seed|PMID`, keep the first occurrence of each title and select the first 600. The resulting list in `cohort.json` fixes review order before the bibliography filters.

The search uses cursor pagination with up to 1,000 results per page. For each selected review the endpoint `MED/{PMID}/references` supplies the indexed bibliography. The cache retains the reference identifier, source and title. The study does not use abstracts, full texts, molecular sequences, experimental procedures or model predictions about protein properties.

The search flag for open access applies to the selected reviews. It does not document the licensing of the cited works. The cached fields do not establish individual reuse rights or a blanket licence to redistribute titles. Keep title caches and individual citation links local. The reproducible outputs are the selection rules, aggregate counts, checksums and numerical scores. A later query can differ as indexing and reference matching change.

## Inventory and exclusions

From the repository root, `trial_citations.build(Path("../trial-validation"))` reads the frozen search pages, review cohort and reference pages in offline mode. The cache reader verifies request identities and pagination. The selector reconstructs the ordered review cohort and requires equality with the saved list. Missing or incomplete pages stop construction. The default call reports inventory metadata only and never ranks titles. Review and article identifiers are omitted from its output.

The historical exclusion set uses the [earlier identifier inventories](../decision-memory/exclusions.md), all RELISH seeds and candidates, the complete [TREC 2005 assessment inventory](../withdrawal-study/sources.md) and every PMID in the pinned 2004 `04.qrels.txt` file. The 2004 file is used only for identifier exclusion. Neither year contributes relevance values here.

Apply the following filters before forming groups.

1. A candidate must have source `MED` and a positive ASCII decimal PMID with no leading zeros. Use the existing title normalization in `attribution_corpus._normal`, including Unicode NFKC, case folding and token extraction. Omit entries with empty normalized titles. Count repeated titled instances of a PMID only once per bibliography.
2. Build the PMID-to-review map across all 600 bibliographies before dropping any review. A canonical PMID in a second bibliography still establishes reuse if its title is missing there. Build both directions of the PMID-to-title map from all nonempty normalized titles before excluding historical records or reviews.
3. Remove earlier PMIDs and all review PMIDs returned in the current search. Exclude every instance of a PMID with inconsistent normalized titles or more than one citing review in the sample. Remove every normalized title associated with multiple canonical PMIDs, and any title matching a review in the entire search. The removal counts are mutually exclusive in this order.
4. Require at least 30 distinct surviving references per review. Maintain the order of the selected list. Group consecutive qualifying reviews in sixes, omitting any final incomplete group. Each group thus contains at least 180 unique articles.

Sort each group's union of references by the ascending SHA-256 digest of `vf-trial-pool|PMID`. Assign zero-based position modulo nine to a pool. Keep every article. Each pool has at least 20 articles. Sort within each pool by the digest of `vf-trial-tie|PMID` to determine tie order. A PMID in these strings is its canonical decimal representation.

The inventory hashes compact UTF-8 JSON with sorted object keys and literal Unicode. `cohort_sha256` covers the reconstructed cohort, `source_sha256` the search records and selected bibliographies in their cached order, `titles_sha256` the retained review and article title maps, and `assignment_sha256` the ordered groups and pools together with the retained article-to-review mapping. These checks identify the prepared snapshot. They cannot recover a changed source from a digest alone.

## Outcome and interpretation

Only `score=True` evaluates the fixed rankings. Each of the six review titles queries each of its group's nine pools. The five ranks from `relish_corpus.ranks` are BM25, word coverage, trigram cosine, TF-IDF cosine and word Jaccard similarity. Each component rank $r$ contributes $\lfloor10^9/(60+r)\rfloor$. Sum these values using the fixed binary method weights. Resolve ties by the preassigned order. The first method is coverage alone. The other fifteen follow `decision_memory.BANK` order after removing coverage alone.

Give 10,000 basis points to each article cited by the query review and zero to other candidates. The score is the average over the first ten positions. Each group yields six arrays of nine pools with sixteen integer scores per pool. A pool can contain no citation from a given review. It remains in the analysis. Assignment and ranking never balance pools by observed citation frequency.

An uncited candidate can still be relevant. Citation reflects authors' choices, availability and index coverage. Removing shared citations emphasizes references unique to one sampled review. Restricting reviews to sufficiently long, indexed bibliographies further changes the population. The six queries reuse the same candidate sets and their comparisons are dependent. The group is the sampling unit. These synthetic pools provide no chronological sequence and no independent expert judgments of relevance.
