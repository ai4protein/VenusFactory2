# Does withdrawal target harmful changes?

This [post hoc analysis](results.md) compares a learned decision with alternative actions on the same bibliographic comparisons. It keeps failed and repeated proposals. No new model is sampled and no service setting changes. The implementation is [withdrawal_value.py](../../../scripts/evidence_lab/withdrawal_value.py).

## Design

Use the six histories from the [generator study](../generator-inheritance/README.md) and the 78 proposals of the [first trial](../trial-learning/README.md). Apply the [indexing protocol](../index-transfer/PROTOCOL.md) to both review years and both definitions of subject overlap. Each citation sample supplies 44 pairs and one unused final group. The two indexing definitions share the same 51 pairs. Comparisons with earlier citation results must account for the change in calibration. In particular the original 2024 analysis used 1,620 direct comparisons and all 78 test suppliers in one direction. Here each calibration type has 1,404 decisions. Fitting uses one document group and one half of the suppliers for substitution decisions. Evaluation uses the other group and the complementary half. Exchange the groups and suppliers independently and average all four directions. The two document groups are disjoint within a pair. Supplier identities are disjoint within a split, although rules can coincide.

Cross the gate learned on direct ranking decisions or on substitution decisions with each of the two rules for continuation. Only the first gate decides eligibility. The review uses the selected carry and cutoffs without reapplying its own original gate. In the stored keys, the first letter identifies the gate and the second identifies the review. The letter d denotes ranking and m denotes substitution. Positive benefits favor the second element of each ordered pair in the code. The original comparator in this analysis is mm.

## What can the decision use?

The original two-period loss is

    [max(y, 0) − b y + max(z, 0) − c z] / 200.

Signals x, y and z are gains in basis points on three separate sets. A trial begins when x exceeds its gate. The indicator b records that trial. Continuation c requires a trial and a favorable review using x and y. The trial cost is incurred even if the rule subsequently withdraws the upgrade. At a fixed gate the entire difference between two review rules is due to their different continuation actions multiplied by z. Contributions are averaged over all offers, including refusals.

For each chain, checkpoint, group direction and supplier split, stratify trials by the exact value of x. If w of n trials in one stratum were withdrawn, uniform allocation of w withdrawals has an expected cost relative to continuing of

    (w / n) sum(z in the stratum) / (200 N).

Here N counts all offers in this direction. Sum these terms without intermediate rounding. Matching conditions on the final withdrawal count in the test set. It estimates an allocation effect at the observed rate. It cannot be run prospectively. The same three gains appear in several orders. Exchanging the positions of y and z within a triple can itself induce dependence.

## Learning from missed gains

Fit three alternatives on the calibration group's substitution decisions. Only records passing the same initial gate participate. For each prior withdrawal the observed value relative to continuation is −z. A positive sum enables the original withdrawal rule in the other group. Otherwise continue all trials. This procedure learns whether to permit withdrawal for a fixed review rule.

The other two procedures learn a new cutoff on x or on x + y. Sort the distinct values of the chosen signal. The cumulative sum of −z with multiplicities gives the training benefit of withdrawing at or below each successive value. Retain the earliest maximum with positive value. Continue all trials if no cutoff improves on continuation. Missing training opportunities lead to the same fallback. The search can choose cutoffs that were absent from the generator proposals. Test outcomes never enter fitting. Both threshold procedures see the same cases and search one dimension. They can have different numbers of distinct cutoffs. Their comparison cannot isolate the causal contribution of y or establish equal computational cost.

## Inference and reuse

At each endpoint use the original [marginal variance calculation](../../../scripts/evidence_lab/score_trial_learning.py) over six chains and the group pairs. Report eight two-sided comparisons at G5 using the Bonferroni critical t value 4.525716 with five degrees of freedom. The terms named topic in the output refer to pairs. The count named fits counts weighted applications including cached rules. These are repeated observations from the same six paths and offer bank. The intervals omit uncertainty from the choice of this bank and analysis. Do not pool the panels. The next independent test should separate the initial gate, the opportunity to withdraw and the allocation of withdrawals, with held-out relevance judgments and a single locked direction per trial.

## Reproduction

Run from the repository root with Python 3.12. All numerical inputs are versioned. The first command checks the recorded source digests, rebuilds the four panels, checks both indexing definitions against the archived cells and compares the result with the stored [outcomes](results.json). The second checks the policy changes on small enumerable cases.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.withdrawal_value
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p "test_withdrawal_value.py"
```

See the [verification and exclusion record](validation.md) for independent checks.
