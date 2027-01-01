# External article and journal selection

The three [initial searches](capacity.json) returned counts of 4,453,
2,878 and 3,224. Each supplied the expected fields. We did not count or
score the target. The [research question](PROTOCOL.md) fixes the definition
of the link and the restriction to 2026. We can now fix a bounded sample.

## Calendar

Split each month into days 1–5, 6–10, 11–15, 16–20, 21–25 and 26 through
the last day. Use the public works endpoint with `query.title=protein`,
article type `journal-article`, both inclusive publication date filters
and the nine fields in the [query](deposit_service.py). Take the first 900
results or all if fewer, in the order supplied by the service. There are
72 intervals and at most 64,800 records. This is a relevance sample. Count
truncated windows. Do not page beyond the cap or replace sparse windows.
Apply the same access and logging limits as for the three count searches.
Replay all saved responses and their attempt logs before using any record.

## Exclusions in order

1. Require a single DOI of the form `10.` followed by 4–9 digits, a slash and
a nonempty suffix without spaces. Require a complete, valid calendar day in
`published.date-parts` within the queried interval. A less precise date cannot
order two records in an interval. Use the first deposited title after removing
markup with the [earlier text reader](../return-evidence/text_fields.py).
Exclude titles with [notice words](../evidence-availability/access_records.py)
and require the word *protein* or *proteins*. Check every title alias for a
notice, and the first cleaned title for the topic. Case and punctuation follow
the [indexing study](../evidence-availability/ALLOCATION.md).
2. Require a named byline, at least one valid ISSN, a journal title and a
positive integer Crossref member number. Require the publication type in
the request and the response to agree. Use only the family and given fields
of each person or an organization's name. Separate contributors with commas
and replace internal commas with spaces. Omit empty entries. No individual
name or identifier enters a forecast or a release.
3. Exclude every occurrence of works that share a DOI or a detectable title
alias within the collection. Include both raw and cleaned forms for every
title. Apply the same historical title and DOI matching rules as in the
[previous article screen](../evidence-availability/ENROLLMENT.md), including
the preprint intake. Add all 77,209 MED citations screened there and the three
reserved Crossref items. Crossref supplies no MED number in these responses.
A source with only a MED number and no matched DOI or title cannot be checked
against these records. Report this limitation even if no overlap is found.
4. Join journals transitively by valid ISSN and normalized journal titles from
all records, including excluded records. Use the same construction for all
77,209 earlier records. Exclude every journal group with a path to any of the
402 journals assigned in that experiment. Also exclude a group with multiple
distinct member numbers among its otherwise eligible Crossref articles to
give it an unambiguous member for the dependence analysis.

## Group allocation

Within a group with at least eight different dates, take one work per day
by lowest order digest on the case-folded DOI using the domain `work`.
Select eight at the [same date quantiles](../evidence-availability/ALLOCATION.md).
Exclude groups with a repeated normalized contributor name between their
first four and last four selected articles. Use the complete normalized
byline entry, including supplied initials. Do not select a substitute article
to keep a journal in the sample. Name strings can conflate people or miss
matches. This screen targets repeated strings within a journal.

Sort groups by the digest of their smallest journal key in the domain
`role`. Digest domains and arguments use [this study's order function](deposit_service.py).
Assign the first third, rounded down, to fit the reference forecasts. Assign
the remainder to assessment. Record any exact normalized name match between
a journal and the fitting groups as a sensitivity indicator. A separate
check uses family name plus initials and MED's printed byline strings for
contact with the 187 fitting and teaching journals of the earlier study.
It cannot certify independence of research teams.

Require 32 fit and 64 assessment journals. Stop before any use of the link flag
if either threshold is missed. Require 32 outcomes of each class in the fit
groups after all writing is complete. Stop before assessment on a shortfall.
Do not restrict groups by the prevalence of links or prior decision errors.
Verify the exclusions, journal connection graph, date choices and assignments
independently. Retain intermediate totals and failure reasons. The next stage
uses the [transfer criteria](TRANSFER.md).
