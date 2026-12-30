# Feasibility of a separate bibliographic linkage benchmark

**Courtesy of the U.S. National Library of Medicine.** This study uses
a historical extract and may not reflect current NLM records. No
endorsement is implied. See the [annual distribution](https://pubmed.ncbi.nlm.nih.gov/download/),
[metadata](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/el-MedlineCitation.html),
[repository](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/README.txt)
and [conditions](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html).

## Question

Can versions of a learning rule use feedback to retrieve the **specific**
journal record associated with an anonymous set of indexing terms?
The prospective question concerns matching two representations of a
single bibliographic record. It differs from the [2008 title-to-title
test](../index-transfer/PROTOCOL.md), where indexing overlap defined
the relevance of other records. Here indexed descriptors supply the
query, not relevance labels. The analysis measures exact historical
linkage rather than topical relevance. The [citation](../citation-feedback/STOP.md)
and [transfer](../citation-handoff/TRANSFER.md) studies keep their own
stopping rules and samples. No observation from this source can fill
a missing slot in either experiment.

## Three advance directory and transport checks

At 12:26 UTC on 29 December 2026 the public directory listing contained
1,334 compressed XML parts of the 2026 baseline. The 232,607-byte
listing had SHA-256
`5d6100531856fec89b7d02d398c717fc68632d2e52681fe58035a30b3f292379`.
The central part numbers have no documented correspondence to years in
the listing. Test three parts **outside** the intended systematic
sample, 181, 359 and 557. Check the provider's file checksum before
parsing. Count only records, available publication years, language and
indexing status for transport and date feasibility. Do not access
individual heading values or titles for this pilot. Exclude the three
parts and every identifier returned there from any later evaluation.
Keep the identifier keys offline for exclusion only. The raw file is
held in memory during this pass. Do not store the source text.

Record every request including failed or interrupted transfers. Use
sequential requests separated by at least one second, a bounded
payload, no redirect, an identifiable client, and at most three
attempts per object. Stop on access refusal, rate limiting, a bad
checksum, a parser error, or an unrecovered transport error. No
replacement files. No change to the prior studies' records or release
conditions. No service, model, manuscript or deployment is involved.
