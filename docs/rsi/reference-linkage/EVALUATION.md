# Evaluation and public tables

The [prospective analysis](ANALYSIS.md) defines all estimands. This document specifies file formats and the sequence of verification. No score is used to decide which journal or which method to include.

## Timing

The [controller replay](POLICY.md) must finish first. Create `evaluation.lock` with `evaluate.py --plan POLICY_SHA256` and commit it alongside the verified decisions. This step checks all the ledger commitments without reading any evaluation data. Then generate evaluation questions with `project_panels.py --make endpoint PROJECTION_SHA256 VERIFIED_SHA256`, repeat with `--verify`, and commit the verified numerical questions and receipt.

Score with `evaluate.py --score EVALUATION_SHA256`. Rebuild in a separate process with `evaluate.py --verify EVALUATION_SHA256`. The second invocation also recounts every journal comparison using [the scalar alternative](../adaptive-audit/independent_score.py). The released files permit offline verification. No endpoint opens during a decision replay. Both invocations of the scoring program check ranks against pairwise comparisons. An independent total for each review uses the reciprocal of the observed rank.

## Interpretation

Each of 12 blocks has three writing conditions. Within an arm, a revision undergoes five immediate choices with one distinct subsequent observation per choice. An actual choice either leaves the incumbent in place, installs the current offer or returns authority to a predecessor. Its alternatives are scored over the whole set of reserved journals in that topic. All within-journal contexts receive equal weight. Each journal receives equal weight even if it offers fewer contexts. Ex post comparisons identify opportunities. Their outcomes never enter the decision trace.

There are 18 support histories, with 10 paired to 20 journals and 8 paired to 16 journals. The design yields 12 × 3 × 5 × 18 = 3,240 actual decisions and 12 × 3 × 5 × (10 × 20 + 8 × 16) = 59,040 comparisons of those decisions with individual journals. Neither count is the number of independent writers. A tied optimum can coexist with a harmful decision if two other options tied for best. Choosing a suboptimal change and doing worse than keeping are distinct events.

## Tables

- `controller.csv` gives one row per actual choice. The 14 fields after the offer status reproduce the controller trace. Option and question positions start at zero. Unavailable alternatives have method index −1 and an empty score. Rank zero means absent. The final six score and diagnostic fields plus the denominator give the three utilities, change versus keep, regret versus the best available action, number of maximizers and the utility denominator. A valid offer can be absent from the menu when it equals the incumbent, recorded as unchanged. A failed offer records a missing draft.
- `errors.csv` gives counts by topic, writer block, feedback, generation and unit of analysis. A decision row uses the mean over journals, a journal row grades the same action separately on each journal. Divide summed losses, harms and gains by the stated utility denominator for totals. Divide again by the intended count for means. Other counts are unscaled.
- `by_position.csv` records exact numerators at every offset for each method, controller, memory and acquisition comparison. The two flat columns describe the fraction of audit opportunities whose observed ranks tied across the available options. Offset zero has the original method order. Draft and succession measurements repeat identically across offsets.
- `steps.csv` gives all G0 to G5 values and consecutive differences for submitted drafts, common-choice judgment, delayed learning benefit and succession. Fractions are exact. The first row in a trajectory has no preceding step. The pooled block gives equal weight to each topic.
- `paired.json` stores the 34 signed observations by writer, history and journal, in the stated integer units. `estimates.json` gives pooled and per-topic values, minimum pooled estimates after omitting one unit at a time, bootstrap intervals, one-sided bounds and every directional decision. Rational pairs contain numerator then denominator. The three values of each interval use indices 73, 1,250 and 48,749 and the shared integer denominator in the file.
- `sensitivity.csv` documents the [additional author comparison](OVERLAP.md). A change of sign includes a transition to or from zero.

All tables, including subsequently unhelpful revisions, are bound by `transfer.lock`. These are citation matching experiments. They do not grade biological correctness, clinical evidence or laboratory performance.
