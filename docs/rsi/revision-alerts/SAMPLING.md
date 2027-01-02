# Do preprint lists need a second check?

## Target

A literature service indexes a first preprint and can schedule a later
check for revisions. We ask whether a second version appears in the same
subject feed within 180 days of the first. This is an offline question
about an index. We make no inference about review quality, the novelty
of the science or the success of any experiment.

Use the [bioRxiv metadata service](https://api.biorxiv.org/) through its
[dedicated machine access channel](https://www.biorxiv.org/tdm).
The two feeds are biochemistry and biophysics. Use the former for method
development. Reserve the latter for transfer. These are related subjects
at one provider, with shared calendar periods. They are not independent
publishers. The [earlier eLife study](../assessment-changes/README.md)
examined a different outcome and selected papers that already had two
versions. Keep that population closed.

## Sampling frame

Read each calendar quarter from January 2020 through June 2025 in full
for both subjects. The last half year supplies follow-up. Use only first
versions dated from 1 January 2020 through 31 December 2024 as possible
targets. Two January 2018 pages used to inspect the interface are outside
this frame. Only counts and field types were examined there.

Request the JSON details for each server, category and date interval.
Record the request, its timing, response digest, reported cursor and total
and the digest of the minimal projection. Use the returned page length
to advance the cursor. Check server, category, dates, quarter totals and
the uniqueness of version keys. A truncated page sequence cannot supply
negative labels. Preserve attempts that fail and require a complete,
consistent frame before using it. Make one request at a time. Hold
requests at least two seconds apart. Respect service throttling.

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
the SciFact title screen and the earlier eLife input screens. Include
ineligible candidates when the corresponding key is available. Exclude
a linked component if any of its members matches a previous input. Exclude
a component that contains distinct candidate works rather than dividing it
between periods or fields. No match establishes only the absence of a
known shared key. It cannot establish an absence of related studies or
of earlier exposure by the writing model.

Use the biochemistry first versions in 2020 and 2021 for development only.
The first six months of 2022 separate development from evaluation. On
1 July 2022 every development case has had 180 days of follow-up. Reserve
July 2022 through December 2024 in both subjects for later evaluation.
Earlier biophysics records can supply prior observations only after their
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
