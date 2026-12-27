# What would show that the ability to revise a decision has improved?

This is a design rationale written before the census result. It fixes the distinctions a later experiment must address. It does not register a model run, set a detectable effect or provide empirical evidence.

## The quantity at issue

The [earlier ranking experiment](../feedback-operator/results.md) found an advantage of correctly linked outcomes largely present in the first generation. In the [subsequent study](../venue-editor/README.md), an editor's proposals improved in some comparisons while its decisions about upgrades remained uncertain. A better installed procedure can be inherited intact. It need never have learned to revise an unfamiliar rule.

Keep a decision rule and the procedure that revises it separate. A decision rule observes A to admit or reject a trial, then observes B only after admission to withdraw or keep it. A revision procedure receives a common starting rule and a short batch of completed decisions on **other** journals, including counterfactual outcomes for the rejected changes. It returns a decision rule. It cannot see the outcomes of its next decisions. The three realized two-period returns are 0, B/2 and (B+C)/2, where B and C are period means. Regret is the largest of those three returns less the realized return. A wrong terminal sign is reported separately since even a beneficial final period might not justify the trial.

For every frozen revision procedure, reset the decision rule to the same reference. Supply one batch of fresh feedback. Evaluate the resulting rule on different proposals and journals. Define the gain as reference regret minus revised regret. Use the same reference, feedback and scoring cases at every generation and in every condition. The comparison on submitted procedures prevents later selection alone from improving the measured ability. Repeat it on installed procedures and record all adoption decisions and their descendants. Neither analysis can substitute for the other.

## Three controls for the same submitted procedure

1. Give it correctly linked records and measure gain U.
2. Permute terminal outcomes within preassigned comparable strata. Keep the joint terminal pair intact, hold early observations and marginal outcomes fixed, then recompute all error and loss fields. Average gain over preassigned permutations to obtain P. This intervention targets the additional value of linking C, conditional on the retained information in A and B. The permutation can break dependencies, so sensitivity alone cannot establish usefulness.
3. Withhold the entire update batch and measure gain Z. A constant well-chosen replacement may score highly without using any records. Missing data must be represented explicitly. Zero gain is an observed value.

Let D = U − P. A procedure with a larger D may simply have become more vulnerable to incorrect feedback. Require gains in U and U − Z as well. Report terminal losses both removed and introduced by each change. Require the aggregate two-period benefit even when one kind of error declines. Include predeclared fixed and fitted decision baselines, matched for feedback, as controls for a generic statistical learning effect.

## What descendants inherit

Use a common stream of external proposals, grouped by proposing lineage, and external feedback unrelated to any arm's choices. No offer can be selected on its score. Every arm sees the same number of opportunities and the same numerical evidence except for its assigned intervention. An aligned arm inherits the procedure it actually retained. A restart arm receives the same external case history at each round but starts from the original procedure. The restart input must exclude earlier generated rules, their decisions and prose that could reconstruct the supposedly removed inheritance. Inherited rules may change the internal decisions in the aligned arm. This comparison estimates the total effect of access to that state, conditional on the shared external evidence.

Include a continuing lineage with reassigned consequences during generation, distinct from the within-procedure permutation at evaluation. Independently redraw from exactly the aligned prompt without selection. Report every response, failure, deadline, requested configuration and known token count. A redraw is a diagnostic for sampling variability. A duplicate at one generation is not a replication of the whole trajectory. Retain failures by carrying forward the prespecified parent and recording zero new submission benefit for the failed slot. Report validity and conditional estimates as secondary analyses.

The main late contrast is

    [D(aligned, G5) − D(aligned, G3)] − [D(restart, G5) − D(restart, G3)].

Report this contrast alongside its G3 versus G1 counterpart and the same comparisons for U and U − Z. An early positive contrast and a late null cannot establish sustained growth. A relative difference caused only by deterioration in the restart arm cannot do so either. Require improvement in the aligned arm itself, consistent independent redraws, and evidence that changes to prior procedures propagated to subsequent submissions. To attribute an effect to historical alignment, require an advantage over the continuing mismatched-history arm. To claim monotonic growth, examine all adjacent increments. Acceleration would require a separate test of differences between rates.

## Replication and limits

Separate development, fresh update feedback and final scoring by both proposal lineage and publication. Balance publication period before learning so that later generations do not systematically receive a different era. Use disjoint assessment panels. Carry pairing through path, journal group and proposal lineage, predefine a practically useful benefit and assess attainable simultaneous precision before any outcomes are read. Require positive simultaneous lower bounds on the relevant claim in both panels. Report leave-one-cluster influence and all null and adverse results. Repeated ballots on the same journals do not increase the count of independent journal groups.

At most a successful reset test would demonstrate improved one-step adaptation on bibliographic decisions in this population. Separate evidence is required for propagation, changing the revision procedure itself, benefits on other sources, or scientific discovery. The present sampling work cannot supply any of these conclusions.
