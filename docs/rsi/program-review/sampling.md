# Which program should govern the next journal review?

## New development population

The [previous authors](../decision-updaters/README.md) had to decide
about a proposal in the same request that wrote it. They had an
evaluation of the previous proposal but none of the new one. With
all 27 assessable offers installed we cannot distinguish proposal
ownership, lack of evidence and inappropriate risk tradeoffs. This
experiment holds the program offers fixed. A different agent writes
an executable rule for choosing after seeing evidence of current
performance. It tests review of whole programs, not the ability of
their authors to invent improvements.

Use the [Europe PMC lite search](https://www.ebi.ac.uk/europepmc/webservices/rest/)
for MED records with protein or proteins in the indexed title or
abstract and first publication in 1998 to 2009. Exclude LANG:eng.
The [count](count.jsonl) was 36,109. This filter concerns publication
metadata, not the language of the title returned by the service.
See the [field guide](https://dev.europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf)
and [response format](https://www.ebi.ac.uk/training/online/courses/embl-ebi-programmatically/wp-content/uploads/sites/128/2020/11/Webinar-slides-Europe-PMC-programmatically_2020.pdf).
English MED searches already covered these years in [archive
coverage](../archive-coverage/PROTOCOL.md), [reset](../reset-study/SAMPLING.md)
and other studies. A [non-English search](../learner-revision/LANGUAGE.md)
used counts only. Do not access the separate 2010 transfer sample.
Mutable metadata, other queries and pretraining preclude claiming
no earlier exposure. Check independence by journal and article
**within the new experiment**.

## Sampling and failures

Use consecutive calendar quarters. Bisect windows above 1,000 records
by publication date, matching child and parent counts. A window that
repeatedly fails on transport can also be bisected. Keep all requests
and require the completed sum to match the count. No missing pages,
refill, or silent retries. Record article, normalized title, DOI, PMC
and ISSN digests, publication dates, two binary flags and title feature
IDs in a temporary local projection. No article text is written. Public
data omit identity and word features.

Use the [ISSN parser](../decision-updaters/identifiers.md) with a new
prefix judge-issn/. Reject all owners of an ambiguous journal alias,
and all copies of repeated identifiers or nonempty normalized titles,
DOIs or PMCIDs anywhere in this frame. Require a title, identifier,
in-window reported date, usable journal and binary hasLabsLinks and
hasDbCrossReferences. The labels describe the index at retrieval.
Validate assignment independently. A journal is identified by its
canonical ISSN. The digest interpreted modulo eight assigns residue
zero to fitting the two word models, using all eligible articles
ordered by the digest of judge-train/ and the article digest. Other
journals are ordered internally by date, breaking ties by the digest
of judge-day/ and the article digest. Use only the first 20 records
of journals with at least 20 eligible papers. Preserve ties. The
order does not establish when indexing was first available.

Order these complete journals by digest of judge-order/ and the
journal digest. The first fifth (round down) provide shared support
for all previous programs. Of the rest, deal journals in order to
eight groups by index modulo eight. Groups 0 to 3 are the four
authoring waves. Groups 4 to 7 are a common subsequent test with no
information returned to authors. No test score, label summary or
selector training is permitted before the reviews are locked. On a
failed feasibility screen keep test responses closed. A split within
a single retrospective collection is not an external replication.
No title, identity, single article or test evidence enters authoring.
