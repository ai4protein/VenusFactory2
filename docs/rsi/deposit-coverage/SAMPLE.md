# Journal sample for the external comparison

The [sampling rule](SAMPLE_PLAN.md) allowed one relevance page per interval.
Across the 72 intervals, the service reported 35,215 hits and returned
27,173 records with 27,173 distinct DOIs. We did not retrieve the remaining
8,042 hits. All 12 truncated windows covered days 1–5 of a month.
The sample may therefore underrepresent articles at the start of each month.
A complete date was also required to order articles within a journal.

| 2026 | Hits across intervals | Retrieved |
| --- | ---: | ---: |
| January | 4,453 | 2,191 |
| February | 2,591 | 2,094 |
| March | 2,747 | 2,298 |
| April | 2,704 | 2,290 |
| May | 2,656 | 2,212 |
| June | 2,878 | 2,335 |
| July | 2,689 | 2,435 |
| August | 2,481 | 2,270 |
| September | 3,030 | 2,263 |
| October | 3,025 | 2,297 |
| November | 2,737 | 2,215 |
| December | 3,224 | 2,273 |

The [collection log](intake.json) lists 72 requests for the article sample.
The [three feasibility requests](capacity.json) were separate. Replaying the saved
responses reproduced the counts and checksums. A later retrieval may differ.

## Exclusions and overlap

The [screening record](sample.json) gives overlapping and exclusive counts.
The table uses the first applicable reason. For example, all three reserved
works matched, but an earlier screen had already excluded one. Repeated
titles can match despite distinct DOIs. Of the 585 records matching earlier
Europe PMC articles, 62 were first excluded by that check.

A MED number without a matching title or DOI cannot be resolved against
these responses. The [reader history](READERS.md) documents an interruption
during the comparison with the archived data and its resolution.

| First reason | Records |
| --- | ---: |
| DOI format | 0 |
| Incomplete, invalid or out-of-window date | 8,010 |
| Notice in a title | 414 |
| No required title word | 124 |
| Missing byline | 460 |
| Missing journal name or valid ISSN | 43 |
| Missing valid member number | 2 |
| Repeated work in this collection | 288 |
| Reserved Crossref item | 2 |
| Earlier Europe PMC collection | 62 |
| Other historical source | 683 |
| Journal used by the earlier experiment | 4,782 |
| Journal group with multiple members | 42 |
| Eligible before journal size and byline checks | 12,261 |

Of 3,971 groups with eligible articles, 3,746 had fewer than eight dates.
We removed 11 more groups with at least one contributor name in both halves.
The remaining 214 journal groups supplied 1,712 articles.

| Role | Journals | Minimum | Articles |
| --- | ---: | ---: | ---: |
| Fitting | 71 | 32 | 568 |
| Assessment | 143 | 64 | 1,144 |

The assessment allocation included 29 Crossref members, of which
9 also contributed to fitting. The largest accounted for 41
of the 143 journals (28.7%). Name comparisons marked 95 journals for a
possible match to the Crossref fitting groups and 127 for a possible
match to the earlier teaching or fitting groups in MED. The two checks
flagged 94 of the same journals. Of the 143 journals, 15 had neither kind of match. The
second comparison uses abbreviated names and is especially sensitive
to shared surnames. Neither comparison identifies individual authors.

The allocation met both group requirements. The [transfer analysis](TRANSFER.md)
still requires a complete writing experiment and at least 32 articles
of each class in the fitting sample. The 143 assessment journals supply
572 early articles and 572 later articles. None of their flags enter writing.
