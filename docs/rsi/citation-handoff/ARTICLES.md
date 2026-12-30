# Article schedule and projected identities

## Priorities

Lock all inputs before requesting article XML. Use the [accepted
roster](SCREEN.md) and the two [time periods](SUCCESSOR.md). Each
journal must have at least two different publication dates within a
period. Order journal components within each stage by the digest of
a fixed stage label and its final identifier at screening. Use early-only
components first, then dual-period components up to 220 early journals
in total. Offer the unused eligible components to the late stage with a
cap of 1,500 journals. The late order does not depend on the early-stage
priorities. If one period lacks its minimum possible number, stop.

Within each component retain at most ten papers by a separate hash of
the MED identifier. First take one per distinct date, then fill any
remaining slots in hash order. Request every scheduled article in this
order, including in components where a pair might already be possible.
This fixes the number of scheduled articles before XML extraction,
prevents the order of responses from changing which records are linked,
and makes it possible to detect late connections across both periods.
Never substitute an additional paper for a failed request.

## Collection

Use the same version 1 [public PMC article
location](../citation-feedback/open_data.py), identification, CC BY and
[article restrictions](../citation-feedback/FORMAT.md) as the earlier
screen. The [shared reader](../citation-feedback/access_xml.py) permits
three requests in flight, starts at least one second apart,
at most three attempts per article and no redirects. Preserve the
public attempt ledger, including interruptions and failures. Stop on a
permission or rate denial. Reverify the exact per-article schedule and
the identities of completed requests before a resume. Retain no title,
passage, name, article number, query text or raw XML in a results file.
An article's response digest is computed before extraction.

## Identity and numerical projections

For an article that passes the front-matter, bibliography and document
checks, project a second set of comparable identity signatures while the
XML is in memory. Link the citing work's MED, DOI, normalized title, and
ASCII title keys with the keys from the metadata frame. Derive reference
aliases both in the prefixed namespace used by older citation targets
and, where a value exists, in the metadata namespace. Keep those links
for each eligible entry separately. An article's entire bibliography
does not represent one work. A title-only alias can conflate works with
the same title. Report unmatchable fields. Keep the article's serials and
author signatures even if it yields no usable citations.

With eight or more usable citations, also compute the original
[numerical similarity projection](../citation-feedback/SIMILARITY.md)
and salt the position commitment with a new independent random nonce.
For fewer than eight, only identities are needed. Keep positions and
designs in separate private directories. Verify each retained design by
its digest without reading the corresponding position file. Reject any
extra or missing file, malformed digest, mismatched slot or attempt
after completion. The public replay can check request and slot accounting
but cannot re-identify the private roster or verify XML extraction.

The [decision plan](SUCCESSOR.md) fixes panel sizes. The remaining
article-pair and target assignment procedure must be committed before
pair selection. This collection never scores decisions.
