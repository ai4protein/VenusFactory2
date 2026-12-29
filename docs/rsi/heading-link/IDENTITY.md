# Historical identity and allocation

**Courtesy of the U.S. National Library of Medicine.** Historical
data may differ from the latest indexing. No endorsement is implied.

## Separation from earlier analyses

Do this only after the [record frame](SAMPLE.md) and the independent
[citation linkage check](../citation-handoff/RECHECK.md) are fixed.
Use all 84 scheduled parts and account for every row. No scores or
citation positions enter the identity screen.

* Reproduce the [older inventories](../citation-feedback/COVERAGE.md).
  In particular, replay the 200 returned blocks in the
  [36,000-record indexing audit](../action-credit/PROTEIN_FRAME.md).
  Require every identifier, normalized title key and DOI key in that
  audit to be in the protected inventory. Check the subsequent keyword,
  bibliography and review projections by their receipts. Compare
  unprefixed historical probes against identifier, title and DOI keys
  where applicable. Include the three withheld calendar probes.
  Verify the earlier scope's NLM journal keys and flag their components.
  Older venue overlap is measured only for these keys and the two
  citation frames. Earlier author checks are limited to the two
  citation collections. This is not a complete history of people
  or journals across the repository.
* Include both earlier citation metadata frames in full, including
  withheld dates, preserved article aliases and the previous target
  identities. Include all recoverable bibliography entries from the
  second frame even if they only served as distractors. Use only
  bibliographic identity fields in private receipts. Exclude a match
  through the normalized title, the ASCII title, the DOI, a MED number,
  a known PMC key or a compatible alias. An unknown or incompatible
  namespace cannot certify absence. No source is identified by an
  author surname alone.
* Rebuild a joint journal graph on every metadata row. Link NLM
  journal keys, valid serials, full names and journal abbreviations
  on each new row. Include new serials from earlier article projections.
  Report which selected venues were known to the older metadata, pilot
  or request schedules. Their presence alone does not exclude them.
  Earlier journals are not treated as independent replications here.
* Use all retained author signatures from both citation studies.
  Compare exact ORCID signatures and normalized full given name plus
  surname where available. Within the new study also compare surname
  plus the recorded initials, including middle initials when supplied.
  A name variant or missing signature can hide shared authors.
  Homonyms can remove eligible papers. Earlier initials often cannot
  be matched to full names. Record the signatures used and do not
  infer the absence of scientific relationships.

## Exclusions and allocation before any performance calculation

For the 84 parts order each observation by part and by its zero-based
position within part. Use the canonical MedlineCitation PMID and issue year
as preserved by the reader. The projection does not compare the
additional ArticleIdList publication number, inspect a separate
version attribute or retain CommentsCorrections relationships. A
different record with a different title and DOI can escape detection.
These data do not support a claim of work-family independence.
Require one unambiguous projected MED identity, at most
one distinct PMC identifier and at most one DOI per article. Exclude
every occurrence of a duplicated key, including a match to a rejected
record in any part. Compare nonempty title (both normalizations),
MED, PMC and DOI keys. Missing DOI or PMC alone is not disqualifying.
Reject all recoverable historical article matches and then all prior
author overlaps. Keep overlapping counts and ordered losses. A
previously compared paper is unavailable as a distractor too.

A journal component can serve only one period. For each period,
consider components with at least 24 articles. Separate those eligible
in one period only from components eligible in both. First consider
single-period journals in digest order, alternating early and late
and continuing after one list ends. Then consider each shared
component once in digest order. Try the period with the smaller
fraction of its required count first, with ties going to the early
period. If the first period cannot form a panel, try the other one.
Once both minima are met, give preference to late assessment. Do not
assign more than 200 early journals or 320 late journals. Retain all
unused counts. Never relax either minimum or borrow an author's second
paper to reach it.

Within a journal visit the available papers in a fixed hash order.
Keep the first 24 papers with mutually disjoint signatures also
disjoint from previously selected components. Failed attempts do not
reserve papers or authors. Order the 24 by issue year and then by
a second digest. The first twelve form panel A and the next twelve B.
This creates an ordered split. A shared year is possible. It is not a
claim that publication days within a year are known. Use a third order
to select eight queries in A and nine in B. Each panel contains all
twelve candidate titles, including nonquery distractors. All order
keys are SHA-256 digests of the literal prefixes in the accompanying
code and the anonymous component key or the MED number, with the
original key as the final tiebreaker. Shuffle candidates independently
of queries. Do not inspect any similarity or outcome when allocating.

Rank the successful components separately in each period using a new
digest order. Reserve the first 20 early components for fitting. Split
the next 180 into five waves, each with four batches of four and a
separate 20-journal assessment. Reserve the first 24 later journals in
four batches of six. Keep all remaining selected late journals for
assessment. The first four waves cannot use the fifth anchor. For
each reassignment use the cyclic successor within the same batch or
assessment group only. Commit the identities as anonymous assignments
and digests. Require independent checks of articles, journal closure,
positions, rotation, complete exclusions and data flow. If either count
fails, do not issue requests or reveal any answers.
