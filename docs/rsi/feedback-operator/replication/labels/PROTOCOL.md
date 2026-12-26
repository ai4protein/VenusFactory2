# Feasibility of a bibliographic evidence-code inventory

This audit is restricted to citation identifiers and evidence categories.
It makes no title requests, predictions or treatment recommendations. No
models are fitted. No annotation subjects, terms, sequences, or biological
attributes are selected or saved. No full GAF or raw response is retained.

## Sources and rights

- The [GAF 2.2 specification](https://geneontology.org/docs/go-annotation-file-gaf-format-2.2/)
  defines 17 tab-separated fields. Field 6 can contain pipe-separated
  aliases for one reference. Field 7 is one evidence code.
- The [GO evidence guide](https://geneontology.org/docs/guide-go-evidence-codes/)
  defines six broad types. Keep all individual codes, including electronic
  evidence, separate. One publication can support more than one type.
- The [download list](https://geneontology.org/docs/download-go-annotations/downloads/)
  provides filtered files for individual species. Use the same identifier
  convention for all six, exactly one UniProt-centric file per species.
  Never request other variants, a pooled archive or a second release.
- The [current metadata](https://current.geneontology.org/metadata/release-date.json)
  and the [release index](https://release.geneontology.org/) both indicated
  2026-08-05 in the documentation lookup. Freeze the
  [dated archive](https://release.geneontology.org/2026-08-05/annotations/gaf/index.html)
  and its [dated DOI record](https://release.geneontology.org/2026-08-05/metadata/release-archive-doi.json),
  [10.5281/zenodo.21844811](https://doi.org/10.5281/zenodo.21844811).
  The search service had an older cached DOI for the changing current alias.
  The dated metadata controls. Two direct search-service directory/metadata
  lookups gave no page. The published directory index and its linked
  date/DOI files supplied the version. No GAF was opened in this lookup.
- Data © 1999–2026 Gene Ontology Consortium. [GO citation policy](https://geneontology.org/docs/go-citation-policy/).
  Data supplied under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
  without warranties. For the [disclaimer see section 5](https://creativecommons.org/licenses/by/4.0/legalcode.en).
  Transformations here are field selection, canonicalization, deduplication,
  exclusion and aggregation. Cite [Ashburner et al.](https://doi.org/10.1038/75556)
  and the [Consortium update](https://doi.org/10.1093/nar/gkaf1292) with
  the release and source URLs in any use.

## Frozen retrieval and exclusions

Before retrieval, reconstruct the old identifier union from identifier
columns and previously frozen rosters. Require 1,850,983 historical IDs,
1,859,109 after both complete MGI crosswalks, and 2,017,223 after the
entire 201,358-ID UPCLASS set. This includes every former UPCLASS omission.
Compare historical digests and freeze this union and code before contact.

Use one HTTPS GET per archive in MOUSE, HUMAN, YEAST, ARATH, DROME, CAEEL
order with the suffix `-uniprot.gaf.gz` under the dated archive directory.
One worker, two seconds between attempts, 75-second socket timeout, 150 s
total per source, no redirects and no retries. Log requests before sending
and every outcome. An access denial ends that source. Do not fetch a
replacement. Project the gzip stream directly into a set of (PMID, code)
pairs per source. Check file-format and date metadata if present. Only
extract the sixth and seventh fields of data rows. Record aggregate counts
for no PMID, malformed/ambiguous PMID and unrecognized evidence codes.
Discard these rows. A failed file contributes no records. Keep only local
identifier/code pairs, counts, source metadata and digests.

Report the counts of distinct cited PMIDs and distinct PMIDs per code
within each source before and after removing known IDs. Remove every
remaining PMID observed in multiple successful sources for the disjoint
summary. Report the pooled deduplicated union separately. Include zero
counts. Verify that the pooled, shared and source-exclusive counts balance.

Code presence records how the cited work was used in this release. Missing
codes do not establish that a paper lacks a method or a finding. Sources
are not random samples. Coverage may differ by organism and editorial
practice. PMID matching alone cannot rule out duplicate studies or aliases.
Incomplete access limits the cross-source check to successful files.
