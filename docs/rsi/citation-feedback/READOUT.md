# Recording the choices

[The readout](readout.py) has no writer call. It rechecks the numerical
writer histories, protocol digests and delivery accounting before opening
[the observations](ALLOCATION.md). Only adaptation journals supply four
panels. A target contributes a three-panel object. Passing a fourth panel
for a target to the [decision object](decisions.py) raises an error.

## Files

The common file records journal order, the ten selectors and the root
checkpoints. Each block and writing arm has one file with four subsequent
checkpoints, the active and control paths, prediction tests, crossover
and feedback omissions. A string of 24 digits lists the choices for
one target journal in triple order. The digits 0, 1 and 2 stand for
keep, install and restore. A choice must be legal for that trial.

* Adapted, cold and rotated refer to the same program with aligned
  adaptation, no adaptation or rotated outcomes in adaptation. Reused,
  recent and other only replace the A2 panel for the method decision.
  Novel uses held method triples and reverse uses the secondary outcome.
  Recompute adaptation under the reverse outcome. All approval and
  succession paths use the original A2-based choices. Stale approval
  changes only the audit for a common approval test.
* A path has one row per journal with successive tuples of incumbent,
  predecessor, action, resulting version and scores. Scores are in
  millionths with null for an ineligible alternative. A failed or
  repeated offer has no scores. In the suppression path score both
  alternatives under the incumbent rule but ignore any restoration
  score before choosing. No-return, in contrast, uses the fixed
  audit-gain rule for installation. Recompute each path's actual stack.
* Each valid offer has three reset predictions on the same inputs,
  using the previous draft's value for the named component and keeping
  the other expressions in the proposal. The two G3 crossover records
  use updates from G2 with choice from G3 and then updates from G3
  with choice from G2. The approval component is irrelevant to direct
  decisions. A failed submission keeps its previous direct draft.
* For each method action type at G4 skip the completed decisions of
  that type with regret at least 5,000 millionths, measured at the
  precision used for adaptation. Score the whole batch before any
  omission. Learn from retained decisions, or leave the state unchanged
  if none remain. In the count-matched control omit a prefix of the
  hash order in the same batch without consulting outcomes. The key
  contains only batch, journal and slot. Preserve both sets of omitted
  indices and their actual action histories. All opportunities are
  offered in both replays.

## Separation check

Freeze the public action files and their digests first. Run every
prediction again after removing all four remaining feature matrices
per test journal. Require byte-identical actions, including the records
above. This checks the late features independently of the fact that the
terminal answers are unavailable to either calculation. Only after
committing the predictions and this comparison may the evaluation
process open the remaining answers and check the disclosures against
the original article commitments.
