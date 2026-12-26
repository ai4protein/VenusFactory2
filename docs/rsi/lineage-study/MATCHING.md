# Does a later supervisor identify which trials to withdraw?

This secondary analysis addresses one mechanism on the two held-out [lineage assessments](PROTOCOL.md). It was specified after scheduling began and the primary methods were fixed, before scoring the new panels. It uses no new responses. It neither changes the 84 primary comparisons nor provides an alternative success criterion for that experiment.

## Motivation

In the [earlier indexing study](../review-inheritance/results.md) fewer withdrawals explained most of the saving from G1 to G5 under fixed admissions. In a [different setting](../passage-transfer/results.md) more useful withdrawals coexisted with worse performance because the number of trials increased. A reduction in regret need not imply improved selection. We ask whether the latest continuation rule targets negative terminal outcomes more effectively when controlling for the number of withdrawals. The comparison conditions on the recorded offers and uses full feedback.

## Matched withdrawals

Use only the original order and the same nonoverlapping sets of six as in the main supervision analysis. Every judge sees the same 176 other-path offers within a path and set, including ties and failed offers. Fix admission for all judges at a strictly positive mean gain in A. Use each judging rule's original continuation test on A and B, ignoring its admission threshold. Unconditional continuation of those trials is the reference. The only gain from a withdrawal is the avoided C loss. Trial costs have already been paid and remain in the full study.

Match within judge path, set of six, donor condition and initial gain band. The low band runs from zero (excluded) to 10/36 percentage points (included), the credit from one additional top-ten hit over 36 pools. The high band includes larger initial gains. Thus the boundary in the two-group sum is 800,000 integer units. Neither trial outcomes in B nor terminal outcomes in C define these strata. Multiple donor paths and generations may contribute to one stratum.

Let z be the mean percentage point gain during C from retaining the offered program relative to its actual parent. Let I equal one on withdrawal and zero otherwise. Let q be the fraction withdrawn in the stratum. For each judge and each path by set cell define three terms, summing over admitted trials only.

- Actual saving per period is −sum(I z)/(2 × 176).
- Expected saving from uniformly reassigning the same number of withdrawals within each stratum is −sum(q z)/(2 × 176).
- The difference is the selection term S = sum((q − I) z)/(2 × 176).

In cells with no trials all three quantities are zero. Keep the common denominator of 176 to avoid upweighting cells with few admissions. A singleton or an all-withdrawn or never-withdrawn stratum cannot distinguish targeting from frequency. Preserve all such strata. Conditioning on the observed frequency uses information from the entire stratum and is an attribution device. No online strategy has access to the reassigned decisions.

Evaluate adaptive G1 to G5, blind G5, mixed G5 and the original fixed supervisor. For the full-bank diagnostic report all three terms, the number of trials and withdrawals, their terminal signs and informative strata. For each stratum with n admitted trials and k withdrawals, the best possible saving at the same frequency withdraws the k offers with smallest z. The worst uses the k largest. Report these hindsight bounds as limits on attainable selection, without fitting a rule or using them to make decisions.

## Comparisons and uncertainty

Compare S at adaptive G5 to S at G1, blind G5, mixed G5 and the fixed rule, and to zero. The initial checkpoint is shared across conditions. Differences with blind and mixed therefore also compare changes since G1. Apply the five comparisons in both years. For each year use 24,000 paired crossed bootstrap draws from Python Random(852014), resampling 12 judging paths then the full count of six-group sets independently with replacement. Compute linear percentile limits at 1/400 and 399/400 for a separate two-sided family of ten. Conditions within each draw use exactly the same cells. Retain the donor banks, strata, withdrawal rates and the two-group order in each cell. Give the same weight to each path and set. Reconstruct each attribution from integers, using rational arithmetic for conditional expected savings before conversion to percentage points.

Require meaningful opportunities before interpreting selection. For each contrast require at least eight judging paths and four sets with at least one stratum in which the centered decisions differ across judges and there is at least one positive and one negative z. The zero comparator has a centered decision vector of zero. The primary margin concerns whole-policy credit. We make no claim of equivalence or practically negligible effects from overlapping or narrow intervals on this component.

Support improved targeting only if all five lower limits are strictly positive with nonzero interval width and all five opportunity checks pass in each year. Otherwise show which specific comparisons, directions and coverage requirements failed. Treat a direction as unresolved when support is absent. Even a positive result would concern only withdrawal decisions under an imposed trial rule. It would not establish better admissions, improved full trajectories or broad scientific competence.
