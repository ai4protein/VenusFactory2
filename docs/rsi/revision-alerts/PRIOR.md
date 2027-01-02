# Allocation and eligibility for a revision alert

This is the second part of the [sampling plan](SAMPLING.md).
The calendar, allocation, size and accuracy requirements are unchanged
from the [stopped intake](FIRST.md). Keep the same ordering keys, writing
limits, [decision criteria](HYPOTHESES.md) and [range calculation](POSSIBLE.md).
The writer has no teaching or evaluation outcomes from the new subjects
when this plan is set. The shared ordering prefix is retained to keep
the allocation and launch rules comparable across intakes.

## Contact screen

Use every available version for linkage. For each paper retain a key for
its primary DOI. Match the lower-case DOI and the DOI with a version
suffix, plus a published DOI if supplied. Hash both the lower-case ASCII
word form and the Unicode normalised word form of each title. Include
both the supplied string and a form stripped of markup. The three title
and two DOI key conventions follow the [earlier check](../reference-linkage/HISTORY.md).
Neither study membership nor absence from the prior screen establishes
that a model has or has not seen an article.

Include the complete rejected first intake as the 23rd inventory.
If a page repeats the same projection, retain its aliases but mark
the whole work and all connected works as excluded. Count the extra
exclusions after earlier contact and ambiguous components so that no
candidate is subtracted twice. Check these counts by direct set equality
and by following shared aliases independently.

Check all quarters for missing pages, duplicate DOI and version pairs,
changed page totals and out-of-range dates. Fail the frame on unresolved
pagination errors. Remove papers with incompatible version order.
Use the primary DOI as the paper unit. Link all units sharing an alias,
including those without an eligible first version. Remove every component
with an earlier match and every component with multiple eligible papers.
Check connected components by two algorithms. Report losses at each
stage before any score. Keep only group counts and checksums in a
public release.

## Roles fixed before measuring outcomes

Use the SHA-256 digest of the compact ASCII JSON array
`["alert36",role,key]`, without a trailing newline, to order papers
within a role. The key is the local paper digest. Use the key to break
ties. Use the field and first posting date from version one.

| Date of first version | Molecular biology | Cell biology |
| --- | --- | --- |
| Jan–Jun 2020 | Fit and teaching examples | Unused |
| Jul–Dec 2020 | Prior observations for evaluation | Prior observations for evaluation |
| Jan–Dec 2021 | One teaching wave per quarter | Unused |
| Jan–Jun 2022 | Prior observations for evaluation | Prior observations for evaluation |
| Jul 2022–Dec 2024 | Separate targets and prior observations | Separate targets and prior observations |
| Jan–Jun 2025 | Follow-up only | Follow-up only |

Order the first half of 2020 by `fit`. Use the first floor(2n/3) for
fitting and the rest as a teaching library. Use the first 64 eligible
targets by `wave` in each quarter of 2021, or the whole quarter if fewer.
Use at least 60 fitting and 30 library papers, at least 40 teaching
papers per wave and at least four distinct eligible support days.
The latter half of 2020 supplies no examples to a writer. The whole
development library has 180 days of follow-up by the first teaching wave.

Within each later calendar month and field, order by `holdout`. Take the
first min(16, floor(n/2)) as targets and keep the rest as possible prior
observations. The cap limits concentration in large months and permits
an explicit upper bound on the number of trial histories. Unused items
cannot replace a target. Target labels are unavailable as future
observations, including within a month. No transfer task or transfer
outcome enters development.

## Matching completed cases

The six matching strata cross the presence of the word protein or
proteins in the title with abstract lengths under 125, 125 to 199, and
200 or more words. Number the lengths 0, 1, 2. Add three when the title
matches. In the teaching set, find four library papers on four distinct
days for each target. Rank first by agreement on the title flag, then
by absolute difference in length stratum, then by the digest with role
`teach/` followed by the target key. Teaching examples can recur.

In each evaluation field, process months in chronological order. Order
targets in a month by stratum then by `bundle`. Form consecutive groups
of four targets with a possibly shorter final group. Assign four prior
observations to each group in the same field. Compare their stratum to
the lower median target stratum of the group. Only use records whose
first date plus 180 days strictly precedes the first day of the month.
Rank by the same two stratum criteria, most recent posting date, then
`support`. Take the first four from different days. In all cases reveal
the four observations in chronological order. Reserve them exclusively
for this group. Thus each prior paper supports at most four targets within
one calendar month, and never supplies a second month. Calendar
resampling must retain all the targets in a month together.

Require at least 230 later targets in each field, at least 24 nonempty
months per field, at least 60 distinct groups per field and four prior
days for every group. The first threshold matches the number of later
papers in the earlier assessment study. The calendar and group minima
exclude a small number of dominant periods or repeatedly used examples.
These are coverage requirements. They cannot guarantee small uncertainty.
If a requirement fails, preserve the allocation, reason and any unfilled
groups. Do not change a date or reassign a paper to repair the sample.

## After a satisfactory allocation

First freeze the method, fixed forecasts and opportunity calculation.
Use development cases only for the admission decision. Do not open the
later targets if the number of events or genuine alternatives falls
short. Before a model call fix the contrasts, numerical thresholds,
budget, negative controls, failure handling and independent replay.
Before a terminal score require agreement between two implementations
of the predictions. These data concern publication metadata alone.
