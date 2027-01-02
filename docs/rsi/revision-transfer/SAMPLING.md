# Revision alerts after a gap in the historical record

A literature service that revisits a preprint may have to refresh a
citation. This study asks whether a reviewer learns to use four earlier
observations and to decide when to accept, decline or reverse an update
to a probability forecast. The outcome is the appearance of version 2
in the same bioRxiv subject feed within 180 days of version 1, including
both endpoints. This measures index activity. An absent version in one
feed does not establish that no revision exists elsewhere.

## Why change the years and subjects?

In the [previous study](../revision-alerts/RESULTS.md), every development
event matched an earlier [multiple-version inventory](../citation-refresh/INTAKE.md).
That file covers 2016–2018 and 2020–2022. Excluding known papers had
selected against the outcome of interest. Keep all exclusions and use
new first-posting periods outside those years. Use 2019 for initial
estimation and 2023 for learning from errors. A long interval between
these periods makes the initial estimates susceptible to calendar drift.
Compare reviewers on exactly the same later papers.

Use bioinformatics for development and within-field testing and cancer
biology for transfer. These subject feeds differ in focus and both
contain papers that mention proteins. They share a provider and calendar.
Neither feed supplied the two previous samples. The provider's
[monthly totals](https://api.biorxiv.org/reports/content_summary)
and [annual category totals](https://api.biorxiv.org/reports/category_summary)
extend through 2026. We inspected these aggregate sizes before selecting
the dates. We have not counted topic matches or revisions in this sample.
These totals cannot determine its eligibility.

## Retrieval and identity

Use the [bioRxiv JSON API](https://api.biorxiv.org/) to collect each
calendar quarter in 2019, the first two quarters of 2020 and all quarters
from 2023 through 2026. For each interval read bioinformatics first,
then cancer biology. There are 44 listings. The 2020 pages and the
last half of 2026 supply follow-up and identity checks only. First
versions from 2020 cannot enter any analysis. No window for a 2019
first posting crosses the gap in retrieval.

Use a single request at a time with at least two seconds between starts
and at most 2,000 successful pages. Respect throttling and retain every
failed attempt. Check the response category, dates, server, DOI format,
version, cursor, row count and total. Follow the returned page size.
Stop on a missing page, conflicting total or failed reconstruction.
A repeated DOI and version within a page must agree in all retained
fields. Preserve repeated rows but exclude the whole connected group.
Stop on a repetition across pages or on conflicting projections.

Keep dates and version numbers, hashed identity keys, lengths and word
indicators. Discard text and names. Use the normalized primary DOI as the
work key. The API server field establishes provenance. Accept a syntactically
valid DOI without assuming a single registrant prefix across years.
Use all returned versions for identity matching. Exclude connected groups
that intersect **any of 24 prior inventories**, including the complete
first and second intakes, and groups with ambiguous candidate identities.
Keep records from unused periods in the contact inventory. No earlier,
rejected or reserved paper can be reinstated. The checks reduce reuse
across studies but cannot rule out exposure during model training.

Require a nonempty first title and abstract. Match complete alphanumeric
tokens after HTML cleanup, Unicode normalization and case folding. Use
the [earlier protein vocabulary](../citation-refresh/INTAKE.md) in
either field. It contains the singular and plural of protein,
glycoprotein, enzyme, peptide, antibody, immunoglobulin, kinase,
protease, phosphatase, polymerase and collagen. The title indicator
used for forecasting and matching remains restricted to protein or
proteins. The identity of other matched words is unavailable to the
forecaster. A mention alone cannot establish the focus of the paper.

## Roles and decisions

| First version | Bioinformatics | Cancer biology |
| --- | --- | --- |
| Jan–Sep 2019 | Fit and example library | Earlier observations |
| Oct–Dec 2019 | Earlier observations | Earlier observations |
| Jan–Jun 2023 | Four successive teaching waves | Earlier observations |
| Jul–Dec 2023 | Earlier observations | Earlier observations |
| Jan 2024–Jun 2026 | Targets and earlier observations | Targets and earlier observations |

The four waves begin 1 January, 15 February, 1 April and 16 May 2023
and end the day before the next wave, with the last ending 30 June.
They contain 45, 45, 45 and 46 calendar days. The full 180-day window
of every teaching paper closes before the first test month. All waves
are used retrospectively. The teaching dates define order, not a claim
of prospective operation during 2023.

Use the [previous allocation algorithm](../revision-alerts/PRIOR.md)
with these dates. Retain its key prefix, fitting fraction, target caps,
strata, timing and exclusive use of supporting observations. Keep the
first 64 eligible teaching targets in each wave or all if fewer. Require
60 fitting cases, 30 examples, 40 targets per wave, four earlier days
per assigned example set, and in each evaluation field at least 230
targets in at least 24 months and 60 groups. Each target receives
four earlier observations. Preserve unfilled groups. Stop if any
minimum fails. Never move papers or dates to repair a shortfall.

Apply the [original admission criteria](../revision-alerts/ADMISSION.md)
to the development partition only. A failure stops this study before
any model requests or evaluation. The [primary criteria](../revision-alerts/HYPOTHESES.md),
[writing limits](../revision-alerts/WRITING.md), matched, latest-only,
displaced and withheld feedback conditions, shared first generation,
nine writing blocks, five generations and 30-month analysis are retained.
Use January 2024 through June 2026 in chronological order wherever the
earlier protocol uses July 2022 through December 2024. Keep all scheduled
slots, failures and reported token use. No score may be computed on
a later target until the complete decisions and forecasts have been
frozen and independently replayed. Any claim of transfer must pass
in both fields. No outcome changes the production policy.
