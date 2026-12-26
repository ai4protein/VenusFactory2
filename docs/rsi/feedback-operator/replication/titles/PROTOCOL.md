# GO bibliography title availability

Rebuild the source-exclusive subset of the six previously projected
single-species files in the [2026-08-05 GO release](https://doi.org/10.5281/zenodo.21844811).
Use only the PMID keys. The GO Consortium supplies these data under
[CC BY 4.0](https://geneontology.org/docs/go-citation-policy/) without
warranties. The bibliography audit documents the projection, source URLs
and full attribution. This audit is limited to title availability and
identity checks. No topic labels, evidence codes, outcomes, splits or
ranking enter the selection, requests or reports.

## Before collection

Require the same complete 2,017,223-ID prior union and the same source
hashes as the GO bibliography audit. Remove all shared PMIDs. Require
55,543 distinct canonical PMIDs, with SHA-256
`cd7f72f197888c5a7cdbb7fec1150a0e9ff7b415ebc05ff8be2ca167a911044d`
on numerically sorted ASCII IDs with an LF after each. Do not substitute
IDs. Freeze the roster, method digests, Unicode version, source digests
and ordered request hashes before obtaining any titles.

Verify all 1,599,658 distinct cached historical title keys and all 8,126
MGI title keys, including three historical overlaps. Add all 158,111
returned UPCLASS titles, including prior omissions. Their 158,103 distinct
keys have 49 earlier matches. Require 1,765,835 distinct historical keys.
Historical coverage is limited to the available snapshots.

## Requests and preservation

Use the same [Europe PMC REST](https://europepmc.org/RestfulWebService)
form-encoded HTTPS searchPOST path and lite projection as the preceding
audit. Submit only SRC:MED and the public EXT_IDs. In ascending PMID order,
send 55 disjoint groups of 1,000 followed by 543. Set pageSize to the
group size. See the [Europe PMC training materials](https://www.ebi.ac.uk/training/online/courses/embl-ebi-programmatically/wp-content/uploads/sites/128/2020/11/Webinar-slides-Europe-PMC-programmatically_2020.pdf).
No queries for titles as search terms, full texts, abstracts, annotations
or other content. From the response project only PMID and title.

Check the first group separately and require complete coverage before
proceeding. Require full enumeration of each result page, only MED records
with requested IDs and no repeated IDs. No alternate transport or source.
One worker, 60-second socket timeout and at least 1.5 seconds between
responses and subsequent requests. Try a group at most three times on
transient errors, respecting Retry-After and backoff. Stop on denial,
redirection or an unexpected payload. Record each attempt before sending,
retain all failures and never re-request a successful projection. A lost
process leaves an unconfirmed attempt. Recover a committed page or retain
the interruption as a failure. Incomplete files or digest conflicts halt
the audit.

Use immutable, local UTF-8 JSON with sorted keys, compact separators and
a terminal LF. Store the roster and exclusions under ids-private and all
title projections under post/pages-private. No public outputs include
individual records. Do not modify pre-existing snapshots.

## Eligibility

Normalize with Unicode NFKC, then case folding, then join runs of Unicode
alphanumerics excluding underscores by single spaces. Compare SHA-256
digests of nonempty normalized UTF-8 titles. Count duplicate sets over
all six sources before filtering. Preserve every applicable reason.
Tabulate first reasons in the following order for accounting.

1. PMID absent on its completed page.
2. Empty normalized title.
3. Match to a historical title key before MGI.
4. Match to an MGI title key.
5. Match to any returned UPCLASS title key.
6. Repeated title in this entire audit. Exclude all members.

Report overall and per-source counts and retained-ID digests. Do not
claim this excludes all translations, near-duplicates, corrections or
studies reporting related findings. Identical generic titles can be
distinct papers.

## Local commands

Run in order on fresh inputs. Only first and fetch use the network.
Use verify alone for later offline checking.

~~~sh
python -E -S -B -X utf8 -m unittest test_cache
python -E -S -B -X utf8 cache.py freeze-post
python -E -S -B -X utf8 cache.py first-post
python -E -S -B -X utf8 cache.py fetch-post
python -E -S -B -X utf8 cache.py audit-post
python -E -S -B -X utf8 cache.py verify-post
~~~
