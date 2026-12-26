# Independent citation inventories for 2021 and 2020

This protocol fixes a bibliographic survey before retrieval. No review
title, reference title or outcome enters a model prompt. All document
records, source identifiers and page caches stay local. Eligibility depends
on identifier and title availability alone. The endpoint concerns recovery
of recorded citations. It cannot establish relevance, biological knowledge
or independence from model pretraining.

## Scope and history

Use the [Europe PMC public REST service](https://europepmc.org/RestfulWebService)
and the [earlier inventory design](../../direct-review/PROTOCOL.md).
Use both years, in order 2021 and 2020. Before requesting either year,
check the archived inputs and freeze the full pre-screening history.

1. Require the 2,017,223 distinct prior PMIDs including MGI and UPCLASS.
   Add the entire 130,440-ID GO bibliography to reach 2,076,451 unique
   PMIDs. Use all available normalized title digests in the historical
   layers, MGI, UPCLASS and GO, including exclusions, for 1,821,332 keys.
2. Add all 5,509 NCBI BC6PM training and test bibliographic identities,
   using only the stored identifier and normalized title. Ignore judgment
   fields entirely. Require 2,078,270 identifiers and 1,823,448 title keys.
3. Add first-column PMIDs from all three sheets of the [OHAT supplement](https://pmc-oa-opendata.s3.amazonaws.com/PMC4877757.1/13643_2016_263_MOESM1_ESM.xlsx).
   Verify SHA-256 `0d326731f82e41a665a036bcca3d72ce1ee2b3d4af9e783a3dea319c31556462`.
   Project only PMID cells. Do not retain the workbook or inspect judgments.
   Check sheet sizes 7,700, 6,331 and 48,638. Reconstruct the earlier
   6,045-ID request roster. Add all available title keys from its seven
   cached pages, including excluded items. Prior identifiers with no
   cached titles remain blocked by identifier.

Use Unicode NFKC followed by case folding and join Unicode alphanumeric
runs excluding underscore with one space. Compare SHA-256 of normalized
nonempty UTF-8 titles. A roster hash sorts canonical decimal PMID strings
numerically with an LF after each. A title-bank digest concatenates sorted
distinct 32-byte keys. Pin source, code, Unicode and history digests and
this protocol. A separate receipt binds both completed review selections
before any reference request. Time stamps are local.

## Retrieval

Use HTTPS GET on the Europe PMC search endpoint. Substitute the year in
both date boundaries in this exact expression.

~~~text
SRC:MED AND PUB_TYPE:"Review" AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:[YYYY-01-01 TO YYYY-12-31] AND OPEN_ACCESS:Y
~~~

Use JSON, resultType lite, pageSize 1,000 and cursorMark starting at *.
For each selected PMID use MED/{PMID}/references with JSON, pageSize
1,000 and page starting at one. Require stable hit counts, complete
pagination, no duplicate search identifiers, no duplicate cursors and at
most 20 pages per list. Retain search id, source, title, firstPublicationDate,
isOpenAccess and hasReferences, and only id, source and title for references.
No requests for article content, other article fields or alternate indexes.

The supplement uses a single public HTTPS request before the history lock.
Log its request and result as well. Make no more than four concurrent
Europe PMC requests, with at least 0.75 s between starts across both
years. Use a 60 s socket timeout and at most four total attempts per page.
Retry only temporary transport errors, status 408, 429, 500, 502, 503
or 504. Wait 6, 12 and 24 seconds and honor larger Retry-After values.
Refuse redirects. Stop on access denial, missing resources, malformed
responses, nonretryable failures or exhausted attempts. Preserve every
request and failure. Never replace failed reviews. Keep completed
projections and require their digests to match before reuse. Every
attempt is logged before transmission. A missing completion stops replay.

## Symmetric selection and grouping

Enumerate both review searches before selecting either cohort. Require
canonical positive decimal MED PMIDs, both availability flags Y, dates
in the specified year, and the whole token protein or proteins in the
normalized title. Remove prior IDs and titles and any match by ID or
title in the opposite year's entire search. Sort by the SHA-256 of ASCII
`vf-lineage-review|YYYY|PMID` ascending. Keep the first review per
normalized title and take the first 600 per year. If either year has
fewer than 600, retain the failed inventory and stop before retrieving
references. Do not pool years or change the query to fill a shortfall.

Retrieve all 1,200 bibliographies. For each year, block **all** identifiers
and normalized titles in the opposite year's entire search and every raw
bibliography. This includes citations without a usable title, titles
without a usable PMID, and records removed at any stage. Drop a selected
review matching the opposite year even if this loses a group. Never draw
replacements. Keep all 600 lists in within-year collision checks.

Accept only canonical MED references with nonempty titles. Deduplicate an
ID within a review. Exclude any prior match, any match to either entire
review search, an ID with conflicting titles, a normalized title shared
by multiple IDs, and any ID cited by multiple reviews. A missing title
can still establish multiple owners. Require at least 30 remaining papers
per review. Form consecutive groups of six eligible reviews in the frozen
order, discarding any incomplete final group. For each group sort the
union by SHA-256 of `vf-trial-pool|PMID`, distribute cyclically over nine
pools and sort each by SHA-256 of `vf-trial-tie|PMID`. Each pool requires
at least 20 distinct citations. Both years require at least 60 groups.
Record each shortfall and do not use it as grounds for a substitution.

## Verification and access

Before collection, check coverage sensitivity on the already exposed
2023/2022 bibliographies, with their own retrievals left out of the
history. This diagnostic does not tune the sampling rules or count
toward the new inventory. After retrieval, check source files, pagination
and receipts and independently reconstruct the retained groups and
identity hashes for both years. Check that there are no retained records
in the opposite year's full raw inventory or earlier history.

Only after the separate candidate and evaluation freeze may an explicitly
authorized scoring run use the same 16 title ranking methods, the same
top-ten citation credit, and the same six by nine by sixteen layout as
the earlier panels. No inventory, audit or test command requests scoring.
No model fitting or selection on these two years is part of acquisition.
Overlap through aliases, inaccessible older titles, shared topics,
related publications and model training cannot be ruled out.
