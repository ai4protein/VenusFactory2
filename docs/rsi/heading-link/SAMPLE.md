# Record linkage from controlled subject headings

**Courtesy of the U.S. National Library of Medicine.** The sample is a
historical extract of the 2026 baseline. More recent or more accurate
information may be available. No endorsement is implied.

## Scope and question

Can a system learn from wrong decisions to keep, install or restore
a retrieval policy? Match a set of subject headings to **its own**
title in a panel of 12 titles from a single journal. All titles in
that panel come from the same broad indexing scope. A query uses
ordinary subject words with the supplied major-topic flags. No author,
title text, publication number, journal or paper identifier goes to a
writer. The label is the record link in the annual distribution.
A second title can be equally relevant. The task tests bibliographic
record linkage, without measuring general relevance, the correctness
of indexing, or the scientific merit of an article.

The [2008](../index-transfer/PROTOCOL.md) and
[2009](../review-inheritance/TRANSFER.md) studies ranked other titles
using a title as a query and shared major topics as the endpoint.
Here the query and target represent different fields of the same
record. There are no shared writers, trials or fitted title coefficients
with those tests. The parser and numerical interface borrow existing
code. Do not pool these results. No cross-study replication claim
is possible on this design. The [calendar pilot](PILOT.md) and
[parser stop](CHECKSUM.md) precede the choice of this sampling grid.
There is no repair of earlier citation or indexing studies.

## Fixed acquisition

Use the 84 parts numbered 224 through 556 at intervals of four
of the [NLM baseline](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/).
The pilot's modal dates were 1970, 2000 and 2006 for the three excluded
parts. Part numbers do not identify a publication year. The systematic
interval bounds the size of acquisition. The sample is neither random
at the publication level nor an annual census. Do not add parts or
resample any completed request. Use the [tested reader](baseline_parts.py),
the published companion file and a separate SHA-256 digest for every
download. Stop at an unresolved error, rate limit, denial or mismatch.
Keep all failures. The sampling run can resume only at a completed,
verified part boundary. No score, label opening, or writer call is
permitted during acquisition.

The early period is 1980 through 1999. The later period is 2000 through
2006. Use the issue publication year, and exclude missing or ambiguous
years. Do not extrapolate to recent publishing. Omit years outside this
interval, including 2007 with an earlier information probe. Exclude the
three calendar probes in full. Historical indexing and terminology may
have changed since publication.

1. Require English-language MEDLINE records with explicit manual
   indexing. Require an assigned descriptor in the Proteins branch,
   using the [audited 2026 hierarchy projection](../action-credit/PROTEIN_FRAME.md).
   Check the exact original hierarchy digest and the 3,851-key set.
   Membership denotes indexing scope alone.
2. Reject a literal word protein or proteins after Unicode normalization
   in the title, any abstract or author keywords. This exclusion separates
   the study from earlier title and title-or-abstract collections across
   overlapping years. It changes the population. It cannot substitute for
   checking all available historical keys.
3. Require a journal key, a valid serial, a journal title, at least one
   recoverable author signature, a normalized title and three to sixty
   filtered words in the title. Require explicit major flags. A
   descriptor is major if its own flag or that of a qualifier is Y.
   Keep only descriptor words. Do not include qualifier words. Sort
   within each priority by a fixed digest of the descriptor name. Use
   the first 26 major words with the nearest ten drawn from the start
   of that list and up to 12 other words. Require at least six across
   both lists. Omit the query-wide protein token. Neither overlap with
   the true title nor performance affects admission.
4. In a private directory retain only identity fields for exclusion and
   the filtered word sequences and role keys needed for later projection.
   No full text, abstract, affiliations, contributor names, original
   titles or raw XML are saved. Keep signatures for all rows, even those
   that were not admitted. Report counts and checksums. Exclude every
   duplicate article across the sampled parts before any allocation.

## Before fitting

Audit historical exclusions across the [available inventories](../citation-feedback/COVERAGE.md),
all 36,000 GeneRIF capacity records, the calendar pilot and both citation
frames, including unused articles, matching aliases where possible.
Treat different versions conservatively. Resolve journal components
jointly across periods. Keep every journal component, paper, author
signature, title and candidate panel disjoint between roles in the new
experiment. Count overlap with older journal inventories separately.
New articles and new assessment decisions do not imply unseen journals
across the full history or unseen material during pretraining.
No earlier writer submission or late outcome can be used here.

Require at least 200 early components, including 20 for conventional
fitting and five independent 36-journal feedback waves. Require at least
128 later components including 24 adaptation and at least 104
assessment journals. Every component supplies two disjoint title
panels of 12 and 12. The first panel supplies eight queries, the
second nine. No outcome may be inspected to alter sample size. Apply
the [capacity checks](../citation-feedback/CAPACITY.md) on the first
four fresh teaching waves before any author call. Use the same resource
and decision thresholds across all three histories in a separate
series. Freeze the allocation, exact calendar and error checks before
computing any utility. Do not start that series unless the citation
transfer feasibility assessment has ended and its decision is recorded.
The samples, endpoints and accounting remain separate.
