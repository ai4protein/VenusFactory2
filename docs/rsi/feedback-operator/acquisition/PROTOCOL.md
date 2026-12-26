# UPCLASS bibliographic identity audit

Only the public PubMed identifier and publication title are needed. This
availability check makes no predictions, creates no splits and uses no
annotation outcomes. The source is the [UPCLASS archive](https://doi.org/10.5281/zenodo.3672781)
by Douglas Teodoro (2020, CC BY 4.0). Read only column two as ASCII from
the local frozen table. Collapse all 483,159 rows to 201,358 canonical
positive decimal PMIDs. Exclude all 1,850,983 earlier IDs and both complete
MGI bibliographic crosswalks (11,880 IDs). The successive reductions are
41,861 and 1,383. Require the exact historical retained-ID digest
`a075dd6dd0057d047254a7263fbcde21a02be9d89938a6ad1aff6141df5ea726`
on 158,114 IDs in numerical order, newline after each. No replacement.

## Acquisition

Freeze the ordered roster, runtime Unicode version, code, source digests
and each request digest before retrieval. Use [Europe PMC REST](https://europepmc.org/RestfulWebService)
MED search via form-encoded searchPOST, ascending disjoint groups up to
1,000 IDs per request, one page per group, 159 groups (last 114).
Use the lite response. Only requested identifiers and title strings are
projected from bibliographic metadata. No queries for abstracts, full texts,
annotations or other identifiers. No per-document classifications leave
the machine. Keep raw titles, lists of identifiers and exclusion reasons local.

Check the first group separately and require complete coverage before proceeding.
Use one worker, at least 1.5 seconds after a reply, timeout 60 seconds,
at most three attempts per group for transient failures with backoff and
Retry-After. Preserve every attempt and its result, successful response
digests and first successful title projections. Refuse redirects, access
denials, incomplete pagination, duplicate or foreign IDs and malformed
fields. A lost process leaves an unconfirmed attempt. Resume from an
intact committed projection or count that attempt as a failure. A partial
file or conflicting digest stops recovery. Never delete failure evidence.

Only if the first POST cannot be transported or the method or query size
is unsupported, preserve the POST evidence and separately freeze the
same roster using the previously used search GET at 150 IDs per group
(1,055 requests, last 14). Access denials do not qualify. Do not switch
after a successful first batch. No parallel variants or response shopping.

## Eligibility

Normalize by Unicode NFKC, case folding, and joining runs of Unicode
alphanumerics with one space, excluding underscores. Before any removal,
count every matching SHA-256 digest of a nonempty normalized UTF-8 title.
Compare with the nine frozen MGI historical layers (1,599,658 distinct
titles) and all 8,126 available MGI titles, including three already in the
historical layers. Require 1,607,781 distinct historical title digests.
Retain all flags and tabulate first reasons in this order.

1. PMID absent from a completed page.
2. Returned title empty after normalization.
3. Historical title match.
4. MGI title match.
5. Within-cohort title collision. Exclude every member.

This screen cannot establish distinctness of uncached historical titles,
translations, corrections, DOI aliases or near duplicates. Equal generic
titles can exclude different articles. No attempt is made to reconstruct
previously unseen historical titles. The final audit requires a complete
ledger and all pages. The aggregate report records counts and hashes only.

## Local replay

Use the original directory layout. Run synthetic tests first.

```sh
python -E -B -S -X utf8 -m unittest test_cache
python -E -B -S -X utf8 cache.py freeze-post
python -E -B -S -X utf8 cache.py first-post
python -E -B -S -X utf8 cache.py fetch-post
python -E -B -S -X utf8 cache.py audit-post
python -E -B -S -X utf8 cache.py verify-post
```

Only first and fetch use the network. Use verify for offline replication.
If the predefined fallback is necessary, substitute get for post in the
five commands after the tests. All outputs remain in this directory.
