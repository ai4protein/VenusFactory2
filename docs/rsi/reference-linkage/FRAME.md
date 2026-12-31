# Which reviews are new?

The [count queries](calendar.json) describe an index. The [earlier inventory](../citation-feedback/IDENTITY.md) covers a wider search in 2016 through 2025, with considerable scope for overlap. Test membership before sampling documents. Exclude matches to that entire metadata inventory, including any records which were never used as examples. Membership does not imply an earlier assignment.

## Metadata only

Request the four years in order, starting at the first cursor for each. Use the same query and source as the [calendar](PILOT.md) and a page size of 1,000. A change in a count, repeated cursor or inconsistent page stops the collection. Retain only the identity projection, cursor for the next page and checksums privately. Keep the ordered retrieval ledger publicly. No abstract, citation, XML, target or relevance metric is an input. A completed position cannot be issued a second time. A failure requires review before any subsequent data collection.

Reconstruct the earlier 100,197 identities from their offline metadata only, reconciling saved pages with the earlier receipts, each annual count and the published population digest. A historical match uses the MED number, PMC accession, normalized DOI, Unicode title or ASCII title. Report matches before any filtering as well as mutually exclusive reasons for exclusion.

Require a complete review record, including a publication date, one or more valid ISSNs, journal name and all five identifiers. Exclude all owners of a duplicate identifier in this four-year frame. Exclude every surviving historical match. Unite journal aliases transitively across old and new records by ISSN or normalized journal name. Count a journal once per connected component.

A record passing this step is a **candidate**. Subsequent screens must check earlier sources outside this inventory before an article can be assigned. The four dates are not four replications. The 2023 stratum is reserved for feasibility and cannot supply test articles. If no 2023 article remains, report zero and do not sample a different year under the original pilot protocol. No decision here depends on relative performance.

## Replay

Use `python -B -E -S -X utf8 -W error frame.py --verify PIN` with the SHA-256 of [frame.lock](frame.lock). Verification reads the two private metadata archives and the receipts. The public files permit checking attrition and provenance without exposing identities. An external reader without the private projections cannot independently reconstruct the exact historical state of the live index from the hashes alone.
