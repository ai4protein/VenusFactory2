# Earlier records accounted for every revision in the development sample

A literature service may need to revisit a citation after a preprint
changes. We planned to predict the appearance of a second version in the
same bioRxiv subject feed within 180 days of the first. The check for
previously encountered papers removed **all 194 revisions** in the
development windows. The 345 papers assigned to fit and teach the
reviewer contained no examples of a revision. We stopped before fitting.

The 956 later targets remain unscored. Neither learning from new
observations (RQ3) nor decisions to accept, decline or reverse a change
(RQ4) can be estimated from this sample. Both this study and the
[first intake](FIRST.md) used zero model requests and zero model tokens.

## Where the events went

After the [stopping decision](admission.json), we revisited first
versions from the development periods in molecular biology. We required
a title and abstract and a whole word match for protein or proteins in
either. We counted events directly from version dates, before applying
the historical exclusions or assigning a role.

| First version | Papers | Second version within 180 days | No direct match to earlier records | Events with no direct match |
| --- | ---: | ---: | ---: | ---: |
| Jan–Jun 2020 | 363 | 70 | 93 | 0 |
| Jan–Mar 2021 | 178 | 30 | 60 | 0 |
| Apr–Jun 2021 | 188 | 35 | 64 | 0 |
| Jul–Sep 2021 | 194 | 31 | 73 | 0 |
| Oct–Dec 2021 | 170 | 28 | 79 | 0 |
| **Total** | **1,093** | **194** | **369** | **0** |

The [earlier preprint inventory](../citation-refresh/INTAKE.md) came from
the multiple-version file of [PreprintToPaper 2.0.0](https://zenodo.org/records/17992421).
Its two collection periods included 2020–2022. A study of changes between
versions had used this source to find papers with repeated observations.
Here, a second version was the event to predict. Excluding that inventory
therefore selected papers according to the outcome.

An independent comparison using just the original deposit DOI found
242 of the 1,093 papers in the multiple-version file. They included all
194 events and 48 papers without an event in the specified window. Of the
194 events, 70 matched this inventory alone. The others matched at least
one more source. No event required title matching to identify the overlap.

Across the 23 inventories, 724 papers matched directly and 369 did not.
The latter group had no positive examples even before assignment. The
calendar limits and sample caps therefore cannot explain the absence
of revisions. These counts apply only to the development periods. They
do not give the event rate among the later targets.

## What the prespecified checks found

The [first intake](FIRST.md) in biochemistry and biophysics stopped on
ten repeated DOI and version pairs. All of its records entered the
historical screen for the [second intake](SAMPLING.md). In molecular
biology and cell biology the [collection](collection.json) covered 44
quarterly listings. There were 993 successful pages in 994 attempts.
A retry recovered one HTTP 503 response. The 29,222 rows contained
29,214 distinct DOI and version pairs. Eight extra copies occurred on
their original pages. We excluded the affected papers and their linked
records. This rule removed no additional eligible candidates.

Of 10,018 candidates, 4,372 belonged to groups with previous contact and
10 belonged to groups with ambiguous identity. Six met both conditions,
leaving 5,642. We [assigned](eligibility.json) 2,257 and left 3,385 unused.
The 956 later targets comprised 476 papers in molecular biology and 480
in cell biology. They had 956 distinct earlier observations. The two
fields shared a provider and calendar.

| Development role | Papers | Events | Minimum for each outcome |
| --- | ---: | ---: | ---: |
| Fitting | 62 | 0 | 16 |
| Example library | 31 | 0 | No minimum |
| Wave 1 | 60 | 0 | 6 |
| Wave 2 | 64 | 0 | 6 |
| Wave 3 | 64 | 0 | 6 |
| Wave 4 | 64 | 0 | 6 |

The fitting set and all four waves failed the
[admission criteria](ADMISSION.md). We did not measure the availability
of useful choices or the frequency of erroneous decisions. Including
papers already present in a prior study would have changed the definition
of the sample.

## Reproduce the counts

Run this command at the repository root with Python 3.11 or later.

```bash
python -B -S scripts/rsi/evaluation/audit_alerts.py
```

The [reader](../../../scripts/rsi/evaluation/audit_alerts.py) checks the
two intake records, disjoint role totals, admission thresholds and
[development contingency tables](development_trace.json) against the
[stop record](stop.json). Use `--json` for the summary. The public counts
support arithmetic checks. Reconstructing membership requires the dated
local index and earlier matching records. See the [study guide](README.md)
for the source check and the separate simulation tests.
