# Can aligned feedback improve decisions about a preprint index?

This is a new sample of **bibliographic metadata**. We test whether a
reviewer learns from harmful installations, harmful returns and missed
opportunities. Each forecast concerns a paper's next recorded version.
We do not predict biological properties or judge the paper's quality.

The [preceding experiment](../revision-transfer/interruption.json)
ended at its first reservation. No writer started. All three failures
remain in that record. Its later targets will never be scored here.
This study has different subjects, its own contact inventory, a new
eligibility check, a separate writer schedule and a preflight that
checks the response schema under the actual file restrictions.

## Sampling frame

Use the immunology feed for development and within-field assessment,
and plant biology for transfer. We chose two previously unused categories
using only the provider's [annual totals](https://api.biorxiv.org/reports/category_summary).
In 2019 they listed 949 and 989 papers respectively. In 2023 they listed
1,700 and 1,436. These counts precede topic and identity screening. They
cannot tell us the numbers of eligible targets, revisions or decision
errors. The subject contrast shares a provider, calendar and writer
histories. It cannot establish transfer across providers.

Adopt the [previous calendar and rules](../revision-transfer/SAMPLING.md)
with the following substitutions. The earlier within-field category
becomes immunology and the transfer category becomes plant biology.
Preserve the four teaching waves, chronological allocation, the same
22 topic words and the title indicator. Exclude **25** historical
inventories. No source may be dropped. No date, field, split or threshold
can change in response to an observed shortfall. No other subject will
be added to this sample.

Use the [bioRxiv public API](https://api.biorxiv.org/) in this order.
Read each quarter of 2019, the first two quarters of 2020, then all
quarters of 2023 through 2026. Read immunology first and plant biology
second in each quarter. The 44 listings must reconstruct exactly.
Allow at most 2,000 successful pages, one request at a time and at
least two seconds between starts. Keep all failed attempts. Respect
throttling. Retain counts, version dates, binary word indicators and
identity fingerprints. Discard names and text.

| First posting | Immunology | Plant biology |
| --- | --- | --- |
| Jan–Sep 2019 | Fit and reference library | Earlier observations |
| Oct–Dec 2019 | Earlier observations | Earlier observations |
| Jan–Jun 2023 | Four teaching waves | Earlier observations |
| Jul–Dec 2023 | Earlier observations | Earlier observations |
| Jan 2024–Jun 2026 | Evaluation and earlier observations | Evaluation and earlier observations |

The remaining quarters provide follow-up and identity checks only.
An event is version 2 recorded in the same feed from day 0 through day
180 after version 1. A paper becomes usable as an earlier observation
only after its full follow-up window. All periods are retrospective.

## Decisions and safeguards

Apply [allocation](PRIOR.md) and [development admission](../revision-transfer/ADMISSION.md)
before any authoring. Stop on any failure. Keep the [writing protocol](../revision-alerts/WRITING.md),
[primary comparisons](../revision-alerts/HYPOTHESES.md),
[earlier observation analysis](../revision-alerts/observations/METHOD.md)
and [pace contrasts](../revision-transfer/PACE.md) with the dates and
categories above. The primary margin remains 0.002 Brier units. Retain
the 0.001 threshold for individual decision errors. Use the same month
order, block count, numerical rules and 50,000 paired resamples.

Use nine writing blocks. Each shares its first draft across matched,
latest-only, displaced and withheld feedback. Request 36 drafts
at each of G2 through G5. Each of the 153 slots permits one local Codex
turn requesting `gpt-6.3-astra` with `ultra` effort, 1,200 seconds,
24,000 ASCII input bytes and 8,000 reply characters. Retain every
reservation and failed response. Report actual token use and its
missingness separately. No repeats, model substitution or hidden retries.
Keep the same tool restrictions. The writer receives only numerical
summaries and an equation specification. No article text, identifiers,
subject labels or evaluation outcomes are available to it.

Before reserving work, exercise the schema write and read in a disposable
directory under the same access restrictions as dispatch. Require this
directory to be separate from the protected research tree and the private
archives. A failed check must leave the ledger unopened. No reservation
can be reused. Incomplete delivery stops the study.
If writing succeeds, seal all forecasts and decisions and verify them
with a second interpreter before computing any test outcome. Results
from either field alone cannot support a claim of transfer. No result
modifies the live service.
