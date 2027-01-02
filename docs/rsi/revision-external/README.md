# Learning when to keep, accept or reverse an index update

A literature index must decide which preprints to revisit. We ask whether
reviewing past mistakes helps a writer improve its forecasts on later
papers. The task concerns a new listing within 180 days of first posting.
The subject feeds are immunology and plant biology. Protein-related words
define eligibility. The index forecast cannot establish a change in
biological function or in the quality of a discovery.

## What changes after each report?

The writer specifies six numerical functions. Two estimate a probability
before and after four completed observations. Two score installing a
proposal and returning to a previous version. The others update credit
for earlier choices and select examples for the next report. Keeping
has a fixed score of zero. All functions operate on counts and summary
statistics. The [interpreter](../../../src/agent/scientist/evidence_lab/dated_review.py)
decides which options are currently available.

Each of nine writing blocks starts with a shared draft. Over four later
generations the matched history compares earlier drafts on the same
fresh cases. A latest-only history grades just the current draft. A
displaced history rotates the grades within a wave. A withheld history
retains earlier drafts without feedback. All four have the same number
of opportunities and the same ceilings. Actual consumption can differ.

| Question | Evidence required |
| --- | --- |
| Do later drafts use observations better? | [RQ3](../revision-alerts/HYPOTHESES.md) compares the change in squared error with the corrected forecast itself and an average over possible observation outcomes. |
| Does the reviewer make better decisions? | [RQ4](../revision-alerts/HYPOTHESES.md) evaluates advice on common options and tracks missed changes, harmful installations and harmful returns. |
| Does improvement continue past G3? | [Early and late gains](../revision-transfer/PACE.md) compare consecutive intervals. They cannot substitute for the primary tests. |
| How much history is useful? | [Shorter histories](../revision-alerts/observations/METHOD.md) restrict each reviewer to one, two, three or four earlier observations. |
| What changed at a particular step? | [Decision costs](COSTS.md) distinguish mistaken decisions to retain from harmful changes, then omit one month or writing block at a time. |
| Can results transfer? | Both fields must meet the prespecified criteria. They share an index and writing histories. |

## How to inspect the study

Start with [sampling](SAMPLING.md), [exclusions](PRIOR.md) and the
[development criteria](../revision-transfer/ADMISSION.md). The
[earlier study](../revision-transfer/interruption.json) stopped at
a reservation. Every previously contacted work is excluded here. The
[new preflight](preflight.py) checks that response schemas can be saved
and read under the same file restrictions used during delivery. It
runs before the first reservation of each generation. An interrupted
delivery stops writing and leaves the later targets unscored.

The [method builder](prepare.py) reuses the frozen earlier code. It
verifies the full set of method fingerprints, applies the new category
names and exclusion count, and adds the preflight. It does not load
individual responses, papers or evaluation labels. The [example
record](simulation_followup.json) describes a synthetic test with one
deliberately invalid expression in each generation. Its counts cannot
measure improvement on real papers.

[Reproduce the checks](REPRODUCE.md) to compare two forecast
implementations on 600 invented targets and trace decisions through
all five generations without a model account.
