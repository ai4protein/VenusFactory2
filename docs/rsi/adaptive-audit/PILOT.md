# Can an agent choose more informative checks of its own revisions?

Courtesy of the U.S. National Library of Medicine. The [PubMed annual files](https://pubmed.ncbi.nlm.nih.gov/download/) are historical. More recent information may be available. No endorsement is implied. See the [terms for use](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html).

## Motivation

In the [previous article evaluation](../journal-results/README.md), 401 of 557 suboptimal decisions in the third generation had equal visible gains across the legal actions. In 345 of these 401 decisions all eight retrieval methods tied. An additional post hoc analysis scored more questions at the same decision points, used more observations and did not carry those decisions forward.

This separate study asks whether an agent can improve the evidence it chooses to acquire, while holding the number of observed labels constant. The application is bibliographic record linkage. Each question asks which title belongs to a given citation record described by index terms. We will compare the choice of a question before disclosure with a randomized choice. Future decisions must inherit the actual results of earlier decisions. Retrieving a recorded link does not test the scientific validity of a paper or the utility of a biological intervention.

## Calendar and source pilot

A public directory query at 10:21 UTC on 30 December 2026 returned 1,334 XML files and 1,334 companion checksums for the 2026 distribution. The listing had 232,607 bytes and SHA-256 `5d6100531856fec89b7d02d398c717fc68632d2e52681fe58035a30b3f292379`. A file number does not specify a publication year.

Use parts 595, 703, 811, 919, 1027 and 1135 to estimate the calendar distribution, manual indexing fraction and availability of records. These six parts are disjoint from the previous linkage frames and may never enter this study. Restrict the target to 2010 through 2019. Use the journal issue year, manual MEDLINE indexing, English language and the previously archived protein subject hierarchy. Count records without the literal terms protein or proteins in the earlier exclusion fields. No author, title, subject text or study outcome will be written. Retain private digests of pilot record identities for exclusion.

Use the original binary reader, companion verification, independent file digest, serialized requests and error ledger. Bound a compressed file at 96 MiB and an expanded file at 850 MiB. Preserve every failed request. An explicit denial, rate limit or unresolved integrity error stops acquisition. Only verified completed parts can be reused on resume. Choose the main sampling calendar and its size after this pilot and before examining features or scores. Retain a shortfall as a feasibility finding. This is a new sample with a different intervention. It cannot reopen or complete an interrupted cohort.
