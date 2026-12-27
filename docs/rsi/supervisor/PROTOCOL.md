# Can an adaptive supervisor improve decisions on the same offered upgrades?

## Boundary and timing

This is an exploratory replay on previously inspected [development trajectories](../action-credit/README.md). The proposals, historical failures, fixed decisions, generation scores, selected individual offers and the scarcity of withdrawals were known when writing this plan. We specify the following calculations before computing adaptive supervisor returns. No new model, literature collection or assessment sample enters the comparison. The earlier results and decisions are immutable. This study cannot authorize a policy change.

Take all four paths in each of inherit, sham and restart, retaining all five generations and all failed assignments. Exclude the separate G5 redraws from supervision. Compare supervisors on exactly the same offered and incumbent pairs. Do not feed changed choices into an imagined descendant. A common G1 delivery counts once in the physical inventory. Report the three conditions separately. The shared first deliveries and common periods across paths preclude treating path counts as independent trials.

## Order of evidence

Within a condition all four paths share a supervisor. For an available offer let x,y,b,c denote the four exact recorded differences in Brier basis points. The decision to enter uses only x,y and the frozen state from earlier generations. Record the continuation prediction once b becomes available, including a forced prediction for a rejected offer. Seal every decision in the generation before revealing c. Refusal R earns 0, withdrawal W earns b/2 and acceptance A earns (b+c)/2. Use exact rational arithmetic. Missing proposals earn zero, preserve the incumbent, receive no decision or hindsight label, and never enter feedback.

The historical fixed rule enters if x+y > 0 and then keeps if x+y+b > 0. Report the following three updates separately and in the order listed.

1. **Joint update.** For entry, group cases by the sign indicator e = 1[x+y > 0]. Each completed case contributes (b + k c)/2 to its group, where k is its forced continuation prediction sealed at the time of decision, even after a refusal. For continuation, group by (e, 1[b > 0]) and use c as the outcome. Within each nonempty group compute one mean per generation. Give each previous generation equal weight regardless of how many paths delivered. Missing groups supply no value. Never relabel an older trial using a later predictor.
2. **Entry only.** Freeze continuation at the fixed decision and update entry from the resulting forced trial values.
3. **Continuation only.** Freeze entry at the fixed decision and update continuation from c.

At decision time add the sum of available entry group means to (x+y)/2 and divide by one plus the number of such means. Enter on a strictly positive result. For continuation use the sum of matching continuation group means and (x+y+b)/3 in the same calculation. Keep on a strictly positive result. Each stage thus starts with the fixed decision in the absence of evidence. A failure never supplies a zero observation.

## Controls and estimands

Include the fixed supervisor and three constant actions. In a separate joint run rotate c forward in increasing path order within the same condition, generation and entry stratum among delivered offers. Use the next path's c for learning only. Report the number of actual changes. Score all regimes on the original c. For an additional joint control learn from the immediately preceding generation alone, retaining its originally sealed forced decisions. This control can still inherit information via those decisions.

Report by condition, supervisor and generation all actions, forced continuation decisions, received and used feedback, returns and regret. The primary descriptive contrast is the difference in mean realized return between joint and fixed across G2–G5, counting each of the 16 scheduled positions equally. Compare with the rotated and other controls on the same scale. Report G3−G1 and G5−G3 changes in joint minus fixed, all four path contributions and the number of changed decisions. Report the best constant in hindsight separately. Do not pool the three conditions or interpret variation as a sampling distribution.

Define regret against the best of 0, b/2 and (b+c)/2. For rejection, assign max(0,b,b+c)/2 to missed entry. For an admitted trial, assign max(0,−b−max(0,c))/2 to harmful entry. For a withdrawal assign max(0,c)/2 to premature withdrawal and for retention max(0,−c)/2 to harmful continuation. Sum and check these costs against regret. Also report which missed trials would have paid given the policy's own contemporaneous continuation decision. No earlier terminal-sign label is replaced.

A favorable replay would show feasibility of using observed past costs at the outer decision. It would not establish that the generator evolved, that a new lineage would fare better, or that the chosen shrinkage model was invented autonomously. Confirmatory evaluation requires disjoint offer histories, genuinely unseen groups, a separate information analysis and new end-to-end assignments.
