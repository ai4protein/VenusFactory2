# Independent evidence requirement

This planning specification was added after seeing the first developmental panel and before the common diagnostic. It does not convert an exploratory trajectory into a confirmatory result. It specifies no access to a later cohort. [The development protocol](DEVELOPMENT.md) governs the original five panels.

## Frozen contrasts

Use the submitted checkpoints as the primary estimand, retaining every delivery failure through the fixed fallback. The installed checkpoints and complete deliveries are separate sensitivity analyses. The unit throughout is the additional hits per 100 scheduled reading slots. The first half of a panel is common history. The second half is the scoring window. Use identical question blocks and calculations across checkpoints.

| Quantity | Definition |
|---|---|
| Update benefit U | Apply one learned update to the same count-only start with a fixed history. Subtract the unchanged ranking's hit rate, without gating either ranking. |
| Calibration benefit C | Hold each offer and history fixed. Subtract payoff under the submitted prior from payoff under the same rule fitted to the common first half. |
| Absolute benefit A | Subtract the payoff of using the frozen reference throughout from payoff under the fitted review. |
| Default advantage D | Subtract payoff under the default rule fitted to the very same history from payoff under the submitted fitted rule. |

Use the common offer mixture from DEVELOPMENT.md for C, A and D. All review payoffs charge the neutral preliminary block. Keep the single frozen initial offer separate. There are two adjacent changes between G1, G3 and G5. For each U, C and A and each interval take the linked change and its difference from each of three information controls. Add the four final linked benefits U, C, A and D. This gives 28 directional contrasts. A negative result on any one precludes a claim that all criteria were met. Checking A separately prevents a newly weakened prior from creating apparent progress by enlarging C alone. Never select checkpoints after seeing results.

The proposed future target is the equal-weight average across both later calendar years, conditional on the fixed background graph and programs. Give both yearly estimates. A reversal in either year limits the interpretation. Separate confirmatory claims for each year would require a new family of 56. A study of out-of-sample program generation would additionally require independently repeated six-line experiments. The ring of reassigned reports, common controls, and cross-evaluation of proposals make the existing lines dependent. The upper decisions supply a separate question about adoption and rollback. A single diagnostic path cannot answer it.

## Precision planning

Maintain the planning alternative of two extra hits per hundred against zero for each required contrast, family error 0.05 and joint power 0.90. Following the [two-sided simultaneous intervals](../review-decisions/PRECISION.md), with m contrasts and known normal standard errors, a conservative sufficient planning screen is

    SE <= 2 / (Phi_inverse(1 - 0.05/(2m)) + Phi_inverse(1 - 0.10/m)).

This uses the union bound on type I errors and on missed detections. It neither assumes independence across contrasts nor guarantees validity with estimated errors and sparse clustered data. The screen is sufficient under its assumptions and cannot prove impossibility. Quantify Monte Carlo uncertainty and simulate the complete paired analysis before seeking confirmation.

Even the design effect cannot be measured reliably from one short writing sequence or a handful of episodes. The uncertainty analysis must vary entire writing runs if claiming generalization over writers, retain whole journal clusters across the paired comparisons, preserve the dependence of the two halves through fitting, and account for shared referenced items. Include a comparison conditional on the observed graph and independent writing runs as separate targets. A design based on nominal article count, individually resampled slots, duplicated checkpoints or repeated seeds is insufficient. A zero empirical standard deviation caused by identical behavior is evidence of no observed contrast, not unlimited precision. No new outcome is authorized by a successful implementation check or a favorable development point estimate.
