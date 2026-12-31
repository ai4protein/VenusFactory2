# Transfer from subject headings to references in reviews

## Question

The [writing experiment](../adaptive-audit/WRITERS.md) generates numerical rules for retrieving a paper title from subject headings and for judging subsequent revisions. Can those same rules resolve references in reviews when the query comes from the text that cites a paper? The target is the title linked by the authors' citation. A different reference could also support the statement. This task measures document linkage.

This feasibility study begins while the original authors are still writing. It cannot alter their schedule or instructions. It cannot open any of their assignments, drafts or test scores. The software for this pilot contains no policy, scorer, similarity features or model calls. All pilot reviews and their cited targets are ineligible for the later transfer test. The model calls, histories and program language would be shared across tasks. An external application would test transport of already written programs, without a new sample of writers.

## Source and calendar

Use the [Europe PMC literature service](https://dev.europepmc.org/RestfulWebService) and the [documented field list](https://www.ebi.ac.uk/europepmc/webservices/rest/fields?format=json). The [open access subset](https://dev.europepmc.org/downloads/openaccess) includes articles with different rights. Require an explicit [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) article license in the XML for processing, in addition to the search restriction. Each count is a dated observation of the index. Retain attribution locators and digests outside the public checkout. Do not distribute text, training material or identities with numerical records. The publisher and the index have not endorsed this use.

Use the following query, replacing both YYYY values with the year.

```
SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND HAS_FT:Y AND HAS_REFLIST:Y AND LANG:eng AND PUB_TYPE:"Review" AND (TITLE:"protein" OR TITLE:"proteins") AND FIRST_PDATE:[YYYY-01-01 TO YYYY-12-31]
```

Request a count for 2023, 2024, 2025 and 2026, in that order, requesting only IDs and discarding the first ID. Do not infer that a partial year is complete. Use 2023 for planning. The remaining three years are candidates for a new evaluation. Do not read any evaluation XML in this pilot.

## Order and stopping

1. Record the request schedule and software checksum before any search. Count-only queries can determine whether a second stage is feasible. Record the aggregate result even if it is zero. Keep every failure and partial receipt.
2. Before reading pilot articles, specify and commit an auditable sampling rule and parser. Sample up to 48 different journals using only the 2023 metadata. Count suitable titles and unambiguous citation links, without comparing them lexically or evaluating a prediction. Use no text to estimate policy utility.
3. Choose the transfer design using sample counts, attribution, structural ambiguities and overlap feasibility only. Record the criteria and assignment before exposing numerical similarity values. Reaching this stage is not evidence of transfer.

Use one connection at a time, with at least one second between request starts. Allow two more attempts on a transient network failure or HTTP 500, 502, 503 or 504. Record each attempt. A denied or rate-limited request stops acquisition. Never use alternative credentials or providers. An unavailable article may be logged as such without substituting another article. Preserve interrupted acquisitions for review and do not issue a second request for a completed position.
