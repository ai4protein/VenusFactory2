# Learning when to revise a forecast

**[Outcome and verification](RESULTS.md)** · The development sample
passed admission. The first three reservations failed before a model
turn started. All 960 later targets remain unscored.

A literature service may need to revisit a preprint when its authors
post a new version. This study asks whether Scientist can learn from
errors on earlier papers to improve two decisions about later papers.

- **RQ3** asks whether later drafts make better use of four completed
  observations. Each draft predicts the same event before and after
  receiving those observations. We also compare its prediction with
  the forecast obtained by averaging over possible outcomes for the
  four observations.
- **RQ4** asks whether a later reviewer makes better choices among
  keeping an existing forecast, accepting a proposed replacement and
  restoring its predecessor. Reviewers face identical alternatives.
  A separate analysis lets an accepted draft take responsibility for
  subsequent decisions.

The outcome is a listing of version two in the original bioRxiv subject
feed within 180 days of version one. The sample includes preprints
mentioning proteins or related terms. This task measures a change in
a bibliographic record. It provides no direct measure of protein
properties, experimental success or scientific quality.

## What can change

Within a four-step sequence, the reviewer can update the weight it
gives to accepting and reversing changes. After each of the first three steps,
it sees how available alternatives would have performed. Across
generations, a writer can revise six numerical expressions for the initial forecast,
the correction after observations, acceptance, reversal, credit and
selection of examples. The [instructions](../revision-alerts/writer.md)
and [reviewer](../../../src/agent/scientist/evidence_lab/dated_review.py)
fix the available inputs and how the expressions are evaluated.

Comparing successive reports can be misleading when each covers a
different set of papers. The matched history replays past drafts on
the same newly completed cases and shows both corrected and newly
introduced errors. Three controls separate access to those comparisons
from other information.

| Writing history | What the writer sees after the first draft |
| --- | --- |
| Matched | A report on the latest draft plus a comparison with past drafts on the same cases |
| Ordinary | A report on the latest draft alone |
| Displaced | The matched format with case outcomes rotated within the teaching wave |
| Withheld | Earlier drafts without grades |

The protocol shares one first draft across histories in each of nine blocks. Five
generations therefore require 9 + 4 × 4 × 9 = 153 slots. Each slot has
the same input, output and time limits. Actual token use can differ.
The [writing protocol](../revision-alerts/WRITING.md) describes the
requested client, failures, accounting and order of presentation.
The writer receives numerical information without article text or names.

## How to read the evidence

| Question | Record |
| --- | --- |
| Why change the years and subject feeds? | [Previous exclusions](../revision-alerts/RESULTS.md) and [sampling plan](SAMPLING.md) |
| How are papers kept separate? | [Identities and dates](PRIOR.md) and [prior inventories](history.json) |
| Are there enough errors and opportunities to learn? | [Development checks](ADMISSION.md) |
| How are gains, losses and decision errors measured? | [Primary criteria](../revision-alerts/HYPOTHESES.md) and [scoring order](../revision-alerts/EVALUATION.md) |
| Could the forecasts ever differ enough to reach the planned margins? | [Bounds before scoring](../revision-alerts/POSSIBLE.md) |
| How does the value of feedback vary with the number of observations? | [Observation counts](../revision-alerts/observations/METHOD.md) |
| Does improvement persist beyond the third generation? | [Early and late gains](PACE.md) |
| Can the procedure run without an account? | [Offline reproduction](REPRODUCE.md) |

Use the dates and fields in [this sampling plan](SAMPLING.md) wherever
the earlier methods refer to their original sample. The new evaluation
calendar runs from January 2024 through June 2026. Bioinformatics
supplies the teaching waves. Cancer biology tests transfer. The fields
share an index, a calendar, fitted reference forecasts and writing
histories. A transfer claim requires support in both fields.

The admission checks precede all requests. For a completed study,
an independent implementation must reproduce the predictions before
any target is scored. All decisions in this study are offline and leave
the deployed policy unchanged.
