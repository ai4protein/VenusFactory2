# Does later evidence help correct a review decision?

Exploratory, fixed-parent analysis under [PARTITION.md](PARTITION.md). This question is distinct from the primary writer comparison in [DESIGN.md](DESIGN.md). The primary reviewer has a fixed adoption criterion. Here a second reviewer learns whether to overrule that decision. The second reviewer has no effect on any writer, primary trial, model selection, or production policy. The numerical replay runs only after all primary decisions have been sealed and evaluated. The timestamp order below is simulated, with no prospective custody of the outcomes.

## Unit and chronology

Process each arm separately. Its three lineages form a simultaneous batch, all with the same approval and later evidence. A decision that rejected a distinct valid offer can instead adopt the entire offer. A decision that revised or reverted the rule can instead retain its immediate parent. A return may be challenged even if a new submission failed or was ignored. Such a challenge never installs that submission. Exclude unchanged rejected submissions and missing deliveries from corrections and enumerate them separately. A syntactically distinct rule can still make identical choices. Use the same calibration procedure as in the main experiment. Each alternative is scored with its own rebuilt history.

| Decision | Approval evidence | Later evidence for scoring that decision |
|---|---:|---:|
| G1 | 2015 | 2016 |
| G2 | 2017 | 2022 |
| G3 | 2023 | 2024 |

The first two follow-up batches also train the next generation of primary writers, so writer generations are dependent. Their releases are later than the approval under examination. At each decision compare only rules already present at that decision. All predictions for a batch are fixed before its follow-up outcomes enter the secondary reviewer's history. Each arm has at most nine eligible decisions in only three distinct time blocks. Never treat writers or individual papers as independent review batches.

## Update rule

The approved rule is the reference. Let m be the alternative's calibrated mean two-window Brier gain minus the reference gain on the current approval block. Estimate fragility f by removing one observed coauthor component from the current scoring journals at a time and repeating approval. The calibration journals and earlier approvals remain intact. Count the fraction of omissions changing the installed program. This is a predictor, not an additional sample. Later observe d, the paired advantage of the alternative on the separate follow-up block.

On completed batches fit d-m = b[decision] + beta*f by least squares with a unit squared penalty on each coefficient including the three decision offsets. Weight a row by the reciprocal of the number of eligible decisions in its batch. Empty batches contribute nothing. Predict m + b[decision] + beta*f. Overrule only for a strictly positive prediction. Compare keeping the primary decision, using m alone, learning only decision offsets, and cyclically moving f one place left among past rows of the same decision type in batch and writer order. The last control retains each (m,d) pair and uses the true f for prediction. Empty history gives the margin rule. Refit from scratch before each batch without tuning.

Report paired realized gain against the primary choice, number of helpful and harmful overrides, ties, missed improvements, and potential corrections by decision type. Also compare the rules fitted on one and two past batches at the identical G3 decisions. Ties are neutral, including when programs differ in syntax but not in behavior. When rotating f does not affect any choice, the data cannot establish useful sensitivity to stability. Report all three arms. No claim of sustained learning or statistical significance from these three waves, even if later scores are better. A new policy that changes the parent sent to the writer would require a separate closed-loop evaluation.
