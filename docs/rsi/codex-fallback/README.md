# Rollback decisions in bibliographic screening

We tested whether proposed rollback rules reduced Brier loss when predicting the
**Review** index label in Europe PMC. The primary cohort comprised 1,089 records
on protein stability. The target concerns indexing alone.

## Design

The [initial plan](plan.md) fixed the historical v5 controller. We ran four
generations for each of 192 seeds (48–239). Of 768 proposals, 547 left the
program unchanged and 146 failed the margin criterion. The remaining 75
proposals across 52 seeds define the paired sample. Each rule chose between
the same candidate and its incumbent parent. Later generations followed v5,
so the comparison estimates the immediate effect of one decision.

Two initial requests failed. The configured route returned HTTP 404 and the
free router exhausted its output budget. The first Codex rule matched v5 on
all 75 decisions. After observing this agreement and 36 negative source
audits, we added an [exploratory round](extension.md) before scoring the
same records. Both rounds used sealed decisions and predictions. Differences
in model choice and generation budgets preclude a provider ranking.

## Results

The second Codex rule reverted 15 proposals from 15 seeds. Positive gains
denote lower Brier loss relative to v5. Counts refer to individual rollbacks.

| Cohort | Records | Journals | Helpful | Harmful | Mean gain | 95% interval |
|---|---:|---:|---:|---:|---:|---:|
| Stability (primary) | 1,089 | 490 | 2 | 13 | −0.000181 | [−0.000546, 0.000128] |
| Dynamics | 231 | 132 | 4 | 11 | −0.000351 | [−0.000997, 0.000107] |
| Interactions | 2,402 | 824 | 1 | 14 | −0.000504 | [−0.001009, −0.000109] |
| Equal topic weights | 3,722 | — | 2 | 13 | −0.000345 | [−0.000694, −0.000081] |

The primary interval included zero. Across equally weighted topics, the rule
missed nine beneficial rollbacks. The exploratory free-router candidate
matched v5, which retained every provisional acceptance.

## Evidence and verification

- [All decisions](decisions.csv) include parent generation, rejection reasons
  and eight signals. Join to [paired events](all-events.csv) by `seed` and
  `generation`. Only rows with `passed=True` enter the comparison.
- Each topic column gives candidate minus parent Brier loss, averaged within
  journals and then equally across journals. Multiply this difference by
  the rule's rollback indicator minus the v5 indicator and average across all
  75 events to reproduce `vs_v5` in the [seven-rule comparison](comparison.json).
- The unadjusted percentile intervals use 4,000 paired draws of entire seed
  trajectories and journals, sharing journal multiplicities across topics.
  Recomputing intervals requires the journal-level inputs in the original
  archive, identified by [checksums and cohort queries](provenance.json).
- [Candidate proposals](candidates.json) retain the submitted expressions
  and anticipated failure modes. [Request records](tokens.csv) and
  [usage totals](usage.json) preserve missing usage and both failed requests.
  Seven requests reported 73,891 tokens in total. The eighth supplied no count.
