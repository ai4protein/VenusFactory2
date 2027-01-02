# Revision alerts in molecular biology and cell biology

## Target

A literature service indexes a first preprint and can schedule a later
check for revisions. We ask whether a second version appears in the same
subject feed within 180 days of the first. This is an offline question
about an index. We make no inference about review quality, the novelty
of the science or the success of any experiment.

The [first intake](FIRST.md) failed its version-key check. No paper
from that frame is an eligible target or teaching observation here.
We use two different [subject collections](https://www.biorxiv.org/collection)
that cover complementary levels of description and are large enough
to justify checking their suitability. We have seen the response format
and page totals in January 2018 only. We have no membership, performance
or outcome counts for this new frame at the time of specifying it.

Use the [bioRxiv metadata service](https://api.biorxiv.org/) through its
[dedicated machine access channel](https://www.biorxiv.org/tdm).
The two feeds are molecular biology and cell biology. Use the former for method
development. Reserve the latter for transfer. These are related subjects
at one provider, with shared calendar periods. They are not independent
publishers. The [earlier eLife study](../assessment-changes/README.md)
examined a different outcome and selected papers that already had two
versions. Keep that population closed.

## Sampling frame

Read each calendar quarter from January 2020 through June 2025 in full
for both subjects. The last half year supplies follow-up. Use only first
versions dated from 1 January 2020 through 31 December 2024 as possible
targets. These dates match the earlier planned window.

Request the JSON details for each server, category and date interval.
Record the request, its timing, response digest, reported cursor and total
and the digest of the minimal projection. Use the returned page length
to advance the cursor. Check server, category, dates, quarter totals and
the identity of every repeated version key. A truncated page sequence
cannot supply negative labels. Preserve attempts that fail and require a complete,
consistent frame before using it. Make one request at a time. Hold
requests at least two seconds apart. Respect service throttling.

A version key is a preprint DOI and version number. Preserve all rows
in the page receipts. An exact repeated projection within one response
does not create another paper. Exclude the entire work and every work
linked to it, even if the repetition concerns an ineligible version.
Require matching subject, date and all projected fields. Never use
these repeated works for fitting, support, teaching or scoring. Stop the
intake if a version key occurs on separate pages or if repeated copies
disagree on a projected field. A repeated projection does not excuse
missing pages, conflicting page totals or an incomplete quarter.
Keep separate counts of repeated pairs, extra rows and additional
candidates excluded because of these repetitions.

A first version must have a DOI, a readable title and abstract, and the
word protein or proteins in the title or abstract. Count whole
alphanumeric tokens after Unicode compatibility normalisation and case
folding. The title-only subset is descriptive. A simple lexical screen
can miss relevant papers and admit incidental mentions. Exclude an item
with ambiguous or incompatible version dates. Follow the first DOI only
within its starting feed. The event is the presence of version 2 dated
from day 0 through day 180 inclusive in that feed. Absence means that the
event was not observed there. A transfer to a different category may go
unrecorded, and later updates to the provider's index can change results.

Retain dated, digest-based linkage keys and integer or categorical metadata
locally. Do not save author lists, text, contact details, journal references
or raw responses. Hash category-independent paper identifiers and title
aliases for the exclusion screen. Include the published DOI where one is
available for matching. The published DOI, subsequent title, later date,
number of versions, submission type, licence and publication status are
unavailable as predictors. A writer may receive aggregate numerical
teaching records only.

## Earlier contact and timing

Check the titles and DOIs against the [20 earlier inventories](../reference-linkage/HISTORY.md),
the SciFact title screen, the earlier eLife input screens and every row
of the rejected biochemistry and biophysics intake. Use 23 inventories.
Include ineligible candidates when the corresponding key is available. Exclude
a linked component if any of its members matches a previous input. Exclude
a component that contains distinct candidate works rather than dividing it
between periods or fields. No match establishes only the absence of a
known shared key. It cannot establish an absence of related studies or
of earlier exposure by the writing model.

Use first versions in molecular biology in 2020 and 2021 for development only.
The first six months of 2022 separate development from evaluation. On
1 July 2022 every development case has had 180 days of follow-up. Reserve
July 2022 through December 2024 in both subjects for later evaluation.
Earlier cell biology records can supply prior observations only after their
follow-up has elapsed. Later targets cannot teach one another. Keep support
and scoring cohorts disjoint, enforce strict temporal availability and
retain the actual months. Group uncertainty by calendar time and writing
history. A writing block does not supply another independent paper.

## Order of decisions

Fix this screen before querying the study period. First ask whether
reliable pagination and a disjoint time split are feasible. Do not
tabulate the outcome on any scoring manuscript while evaluating capacity.
The metadata service necessarily returns version fields. Limit extraction
and eligibility checks to the mechanical operations above, keep those
records away from the writer, and distinguish this from prospective
collection. Freeze sample size requirements, decision rules, negative
controls, time and token limits and estimands before authoring. Use no
previous assessment outcome as a new target. A failed eligibility check
ends the proposed series without a model call. Retain a record of the
failure, including missing parts of the frame.
