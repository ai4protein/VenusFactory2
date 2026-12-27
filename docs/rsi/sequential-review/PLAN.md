# Sequential review of a proposed change

This is a retrospective software and mechanism check. Its inputs are the known nine paths from [the five-round study](../learner-revision/OPERATOR_RESULTS.md). All observations have been used. We have examined the published results and one example pair of scores while preparing the importer. The earlier study neither used this controller nor allocated these rounds to this question. There is no new request, independent evaluation or change to the deployed service.

## Timing and costs

Use the eight paired development groups for each offer from [the recorded log](../learner-revision/operator.json), SHA-256 `2df154e12bd035bfcf34bd2e696059778e357dd5d72c966f67848ca71a65050d`. Each difference equals the submitted method's recorded utility minus that of its original parent. Take the mean of groups 1 and 2 as a, 3 and 4 as b, 5 and 6 as c and 7 and 8 as d. In this diagnostic a alone precedes the decision to try, a and b precede installation, and a, b and c precede retention or restoration. Only d is the follow-up. The original procedure waited for both a and b before the initial decision. Preserve the original study and its results. Do not compare scores from two different calendars. The historical proposals and their parents stay fixed throughout. A counterfactual retention never rewrites a later submission.

All four measurements use the same unit. Calibrate and vote after rounding each difference to millionths of a Brier basis point, with ties to even. Reconcile with exact rational arithmetic before rounding. For each scheduled delivery the four possible cumulative payoffs are 0, b, b+c or b+c+d. Divide by three to report gain per period. Include the zero payoff of an invalid or duplicate delivery and never use either to update a cutoff. Report the first generation once per writing sequence when counting physical requests. Its reuse on the other two branches only enters branch-specific summaries. Report G2 to G5 separately. The unit of reporting is a scheduled delivery, including a failed attempt.

## What the learner can change

The default evidence scores at entry, installation and retention are a, a+b and a+b+c. Advance only if the score exceeds the corresponding integer cutoff, initially zero. For the recent-evidence control use a, b and c. Freeze votes through follow-up. The new offline [module](../../../src/agent/scientist/evidence_lab/sequential_review.py) can learn three cutoffs separately for each program. It accepts bounded integer weights for all available evidence, an initial integer cutoff and an independent nonnegative movement penalty at each stage.

Recalibrate from the declared prior on the available completed records of that path. Fit the retention cutoff first. Its response is d. Fit the installation cutoff using c plus d if the fitted downstream vote retains. Fit the entry cutoff using b plus the fitted downstream return if installation would proceed. Include shadow observations from all offers, since both methods were scored on every group. For threshold t and prior t0 maximize

    sum(abs(weights)) * sum(response for score > t) - penalty * abs(t - t0).

Use unit penalty at all stages. Include the prior and both sides of each observed score. Break ties by smaller movement, then smaller cutoff. These three fits need not improve their joint payoff even on their own history. Revert to the prior unless the joint empirical payoff exceeds the prior on exactly the same completed cases. This screen gives no guarantee against deterioration from the last fitted checkpoint or on a new sample. The explicit freeze operation preserves the current fitted rule. New observations during the pause can be used on resumption. Selecting a fixed prior instead discards calibration for subsequent votes but keeps the history for auditing.

## Credit and controls

Hindsight values for continuing at the three stages are

    V3 = d
    V2 = c + max(0, V3)
    V1 = b + max(0, V2).

Charge a reached refusal max(0,V) and a reached advance max(0,-V). Their sum equals the best of the four cumulative payoffs less the realized one. Record missed and harmful trials, missed and harmful installations, erroneous and missed restorations separately. Report all votes, including shadow votes, but do not charge downstream decisions after a stop.

For each score family compare a fixed rule, full chronological learning, the unguarded fit, refitting with prior follow-ups rotated one row to the left within the completed prefix, and freezing immediately after G1. Rotation leaves a singleton unchanged. Count changes of final disposition as well as the numerical benefit relative to the matching fixed policy. Compare with blanket refusal and blanket retention. Keep every contrast regardless of direction. Any apparent improvement could reflect correlated history, the chosen initial rule or the restricted pool of previously generated candidates. Deciding whether the ability to improve itself has increased requires fresh offers, matched histories and independent journals.
