# Which earlier searches are excluded?

The article, not the journal, is the unit of this historical screen.
No new retrieval outcome, citation model or candidate gate enters it.
A journal can have appeared in an earlier study. Within this study its
connected component must have only one role.

## Recoverable records

* [legacy.py](legacy.py) replays the existing
  [keyword inventory](../keyword-choice/inventory.json) offline. It
  compares the two collection script directories with the checked-in
  scripts and reproduces every entry of
  [earlier commitments](../keyword-choice/earlier_commitments.json)
  before extending the sets. Include every PMID returned for that
  keyword frame, whether used or not, and the comment and correction
  links, normalized titles and DOI signatures available in the metadata
  receipts. No keyword label file is read. The release records the
  lengths and hashes of the combined lookup tables in
  [legacy.json](legacy.json). No local identifier file is published.
* [additional.py](additional.py) matches the later review corpus against
  the digest and count of the union of its annual PMID searches. It
  checks title and DOI fingerprints from each completed
  [screening batch](../screening-frame/retrieval.jsonl) and reconciles
  the multisets of saved projection digests for program review, transfer,
  decision updaters (both passes) and program audits. The two terminal
  files in the transfer directory are derivatives of these source data
  and are excluded. Use only bibliographic identity fields. The codes
  used across these screens differ. Test the exact PMID and lowercased
  PMC identifier signatures where available, both title normalizations
  (ASCII and Unicode) and the normalized DOI. [Additional counts](additional.json)
  overlap other sources. Do not add these counts to estimate unique papers.

The first attempt to export the combined lookup stopped on the numeric
identifier assertion after writing 30,825,349 bytes (SHA-256
`d0a702581b354d208b8e2f64cf0baf5effe1e59fa479748b2f29432021b90bb4`).
The partial file remains private and unused. Its replacement uses a
new directory, retains every ASCII key and reports key types. Of the
3,514,050 keys, 3,485,512 match the MED-number format and 28,538 contain
the prefix PPR followed by digits. The identifiers belong to distinct
namespaces. Do not treat a preprint number as a MED number by removing
its prefix.

A diagnostic initially replaced digits by an alphabetic placeholder
before reducing runs of letters and misclassified the PPR keys as
alphabetic. The first screen rejected this assumption before writing
any allocation. A second pass with a non-alphabetic placeholder
identified one mixed format. The screen now validates the full key
against separate MED and PPR patterns, checks both counts against the
original lookup, and matches only exact identifiers.

## Restricted periods

The [table retrieval study](../linked-tables/README.md) covered publication
years 2015 to 2017. The initial [stability screen](../stability-review/README.md)
used 2025. The [structured abstract](../section-review/README.md) sample
and [return study](../return-learning/README.md) used 2026. Several of
these screens retain only aggregates and no invertible article key.
Before a full text request, restrict first publication dates in this
study to **2018 through 2024**. Confirm the years stated in article
metadata during XML processing. Exclude missing publication years
and articles with a publication year outside this interval.

The [second catalog sample](../catalog-review/sample.py) used the closed
access flag in the overlapping years. The open access catalog pilot used
2008 to 2010. Count-only queries, changes in access or publication dates,
missing signatures, other versions and historical *cited* documents can
escape overlap detection. A match to a prior paper is grounds for
exclusion even when the study question is different. No assertion of
complete historical or pretraining novelty is possible. New refers to
the held-out citation decisions, subject to these screens.

## Reproduction boundary

These scripts require the original protected inventories in sibling
directories. In a clean process with that access, use `python -B -E -S
legacy.py --audit` and `python -B -E -S additional.py --audit`.
The initial build commands use `--build` and refuse to overwrite the
existing reports. A public reader can compare the recorded commitments, verify
flow arithmetic and downstream numerical analyses but cannot validate
identity overlap against unpublished sources without the protected
inventories.
