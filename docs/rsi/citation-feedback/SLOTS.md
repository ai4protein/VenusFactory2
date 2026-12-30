# Source data for the audit plot

[return_slots.json](return_slots.json) contains every predecessor decision
in the native stacks of [the old experiment](../reviewer-upgrades/README.md).
Run `python -B -E -S return_slots.py --check` to reconstruct it after the
[two checks](REUSE.md). These are anonymous coordinates in the public release.

* `period`, `journal_index` and `block` are zero-based. The journal key is
  the pair of period and journal index. Offers are numbered 1 through 4.
  The first offer cannot restore a predecessor. `arm` identifies which
  feedback reached the writer. `age` counts offers since installation.
* `comparison` is shared by identical ordered pairs of reviewer programs
  at the same journal and in the same arm. Gate expressions can differ.
* `reused_audit` is incumbent minus predecessor loss summed across four
  audit folds. `terminal` is the corresponding held-out difference. Divide
  by the common `denominator` for the unscaled Brier score difference.
  Positive values favour the predecessor. These columns are neither gate
  predictions nor independent observations.
* `gate_restore` is the gate score in millionths relative to keeping.
  `gate_challenger` is the offer score in millionths for an eligible
  offer and zero when unavailable, matching the allocator. These columns
  are not in Brier units.
* `tie_first` denotes a return tied with keeping for the highest gate
  score. `unique_best` denotes strictly lowest terminal loss for the
  predecessor among legal actions at that decision. Counterfactual
  prices hold the observed state fixed.

There are 1,940 rows in three arms. The 576 matched opportunities
comprise 220 ordered comparisons within journal, with 103 different
pairs of exact loss differences. A scatter plot can combine identical
coordinates and encode their frequency by area. Influence analyses
must omit a whole journal, including every writer and offer for that
journal, and recompute the denominator on the retained opportunities.
The range of these estimates is a sensitivity analysis. It is not a
confidence interval.
