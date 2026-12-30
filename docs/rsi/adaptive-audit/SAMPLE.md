# Sampling for a fixed-budget audit of bibliographic search strategies

Courtesy of the U.S. National Library of Medicine. These historical extracts may differ from current records. No endorsement is implied. The source is the [2026 PubMed annual distribution](https://pubmed.ncbi.nlm.nih.gov/download/). The study uses [the NLM terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html).

## Sampling interval

The [calendar pilot](PILOT.md) examined six non-study files. The modal issue years were 2008, 2011, 2014, 2017, 2020 and 2022. After the preliminary date, language, indexing, subject and literal-word screens the corresponding counts were 3, 3,936, 3,149, 2,421, 52 and 0. These are feasibility counts. No scores or model responses informed the interval.

Use every fourth file from 660 through 992 inclusive, in ascending order. These 84 files span the central portion of the pilot's date range and omit every pilot file. The selection is systematic at the file level. It is neither a census of the period nor a simple random sample of publications. Require 30,000 records per part, giving 2,520,000 input records before exclusions. Retain only unambiguous issue years from 2010 through 2019. The [earlier linkage frames](../journal-transfer/SAMPLE.md) ended at year 2006. Their inventory can contain other years, so disjoint dates alone are insufficient.

## Acquisition

Freeze the file numbers, reader, parser, calendar pilot results and screening code before fetching the first study file. Download one item at a time and leave at least one second between starts. Record all attempts, received byte counts, dates, status codes for HTTP failures and separate content digests. Check the provider's companion before parsing each file. The reader permits two further attempts after transient transport failures. Retain denials, rate limits, missing files and integrity failures as terminal observations. Never replace a failed file. An interrupted collection can resume at a verified boundary with the same protocol digest. Require at least 1.25 GB of available disk before each new part.

Each private file contains a two-field compressed projection. The count of retained input records is the value of its `n` field, also written to the `records` field in the public receipt. Independently check the compressed object, decompression length, source count, canonical bytes and projection fields. Keep the article identity fields needed to remove duplicates and link journal aliases even if a paper is ineligible for evaluation. Delete no failure receipt. No XML, full abstract, original title, person name or affiliation is written. Filtered token lists for later matching stay private. Writers receive numerical feedback only.

## Eligibility before assignment

Use the [previous field projection](../heading-link/heading_projection.py) with the new dates. Require English, manual MEDLINE indexing and a descriptor in the previously archived protein hierarchy. Retain the existing exclusion of literal protein or proteins in the title, abstracts and keyword lists. Require journal identifiers and usable author signatures, 3 to 60 filtered title words, and at least 6 words across the two subject lists. No measure of overlap between an article's title and subject terms enters eligibility.

Screen against all prior linkage rosters, including articles reserved but never used. Exclude their available author signatures. Check for duplicate record, archive, DOI and title identities within the new files and across the previous 249 files. Include the older literature inventory and the six pilot exclusions. Build journal components before assigning roles. Separate journals and author signatures across roles. Measure whether each journal appeared in earlier allocations and preserve coverage of previously unseen journals where available.

The next stage may use identities, panel capacity and calendar counts to fix the allocation. Freeze it before calculating retrieval similarities, fitting a rule, generating offers or observing the result of any decision. A low sample yield or a failed collection cannot be repaired by moving the date boundary after observing retrieval performance. Historical failures and the still sealed late outcomes of the earlier cohort are outside this study.
