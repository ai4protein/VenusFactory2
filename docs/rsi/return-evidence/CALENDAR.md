# Independent calendar sample

Use [Europe PMC's public search fields](https://www.ebi.ac.uk/europepmc/webservices/rest/fields?format=json) for a separate set of bibliographic records. The plan covers 2016 to 2025 inclusive. Use the following expression, replacing the date with the selected day.

```text
SRC:MED AND LANG:eng AND HAS_ABSTRACT:Y AND PUB_TYPE:"Journal Article" AND (ABSTRACT:protein OR ABSTRACT:proteins) AND FIRST_PDATE:YYYY-MM-DD
```

## Sample of days and publications

The string seed is `return-history-27-a`. Hash a compact ASCII JSON array starting with the seed and domain, followed by the listed arguments, with a single line feed at the end. Order by the hexadecimal SHA-256 digest. In each calendar month select one day from 2 to 14 and one day from 15 to 28. Minimize the digest with domain `day` and the ISO date as the only argument. The two windows apply in all months, avoiding the first day to reduce the influence of imputed monthly dates. These are two samples of indexed publication dates. They do not represent every calendar day or every article about proteins.

Retrieve the list of publication numbers only for each of these 240 dates. Use JSON with result type idlist, page size 1,000 and cursor pagination when necessary. Check the reported total, all pages, the echoed query, the MED source, the uniqueness of the returned identifiers and the number of records. A date with no records remains empty. Stop if enumeration is incomplete. Remove every occurrence of a number present on more than one day. Within each month use the union of both days. Keep up to 240 numbers in order of the digest with domain `sample`, the YYYY-MM string and the publication number as a string. Break any digest tie by number. Keep fewer where necessary. Do not replace a shortfall, overlap or ineligible article. This gives a ceiling of 28,800 records before exclusions.

The date list and search code must be locked before the first listing. Article metadata can be collected only under a separate request manifest after the identifier frame is sealed. Eligibility and prior-use checks cannot use match yields. The two term checks concern only the abstract. Do not query on the keyword list, title or a measure of retrieval quality.

## Access and audit

Only the public EMBL-EBI search service is in scope. Use a single connection at a time, no API credentials, at least five seconds between the end of one attempt and the next request, and the archived replies for repeat checks. Retain raw replies and digests in a separate private directory. Publish only aggregate counts, hashes, times, HTTP status and attempt categories. Do not include publication numbers, author fields, query links containing identifiers, raw text or opaque cursors in a public record.

Retry only a transient connection or server failure. Use at most three attempts per request, waiting at least 45 seconds and 120 seconds before attempts two and three. Halt on a quota, access denial, unexpected redirect, persistent failure, inconsistency or unclosed attempt. Never overwrite an earlier response. A new run may continue only after reviewing the stop and recording what changed. A successful request is never repeated.
