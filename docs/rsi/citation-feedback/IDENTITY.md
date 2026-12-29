# Article identity before citation retrieval

The [counts](counts.jsonl) contain 100,197 articles across ten annual
queries. The 10,634 indexed reviews are a subset. These totals are not
numbers of independent observations.

Request the identical annual population in one-month intervals by
first publication date from January 2016 to December 2025, lite results
with a 1,000-record page. Divide an interval returning more than 1,000
articles into consecutive halves. A transport failure after the bounded
retries can be divided on the same dates. Denials cannot be divided.
Log all parent and child requests. Require each successful parent to
reconcile its count with the leaves. If a day exceeds the page limit,
stop for a separate cursor protocol. Do not silently substitute records.
Check annual sums against the inventory. Any discrepancy must be
reported and resolved before the population can be used.

Only keep identifiers needed for duplicate and overlap checks, normalized
title and DOI signatures, journal aliases, date and publication type in
a private index. Store no titles, abstracts, author names, experiment
details, responses or identifier lists in the public archive. Record
one digest of the response and one of its private projection. Do not
use outcomes for selection.

Reject missing or malformed MED, PMC, DOI, title, date, journal and
serial identifiers. Exclude every owner of a repeated PMID, PMC,
normalized title or DOI, across all dates. Parse the semicolon-delimited
serial list, checking the ISSN check digit. Link journals transitively by
either a shared serial or an identical normalized journal name. A single
component cannot be split between development and assessment, even if
the period or journal title changes. This can conservatively combine
two unrelated journals with the same name.

Use the [prior commitments](../keyword-choice/earlier_commitments.json)
and later inventories available locally to test article overlap.
Specify the actual coverage, missing comparisons, identifier cutoffs
and exclusions before choosing articles for full text. An unseen
article is distinct from an unseen journal. Require journal separation
in this new experiment. A historical article that appeared as a cited
target in some earlier task might still occur in a new bibliography.
No claim about pretraining exposure follows from this design.
