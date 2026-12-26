# Adjacent improvements and removal of the reversal option

This additional sensitivity analysis was specified during the randomized calls and before external ranking. It follows a read-only check of the manuscript's decision criteria (Methods, main source line 152 and Supplementary Note S10, line 431). It takes no part in model selection. A favorable result cannot rescue a failed [primary test](../PROTOCOL.md) or [supervisor test](../supervision/PROTOCOL.md).

The earlier manuscript distinguishes five successive-policy contrasts from three comparisons of decision policies. For the present studies the first installed rule is G1. There are four subsequent opportunities for selection. The unchanged G1 learner is the reference on every generation of the new assessment. Its loss on the same documents cancels in a difference of advantages. G0 is an empty rule and is not a generated learner.

In each of the two corpora assess both the original decision role and the transfer to supervising updates. For each role use the following ten contrasts.

1. Four adjacent differences in aligned loss, earlier minus later, from G1 to G5, and G1 minus G5.
2. Four adjacent changes in the alignment advantage (all-shuffled loss minus aligned loss), later minus earlier, and G5 minus G1.

For each corpus at the supervisor level, add the G5 differences between each of three comparator losses and the realized aligned G5 loss. Use unconditional acceptance, the fixed gate and the same aligned decision with withdrawals disabled. In the third comparison all initial refusals remain refusals. A trial continues even when the learned supervisor would withdraw. Its excess regret is the negative of the continuation saving on withdrawn trials and zero otherwise. This is a paired intervention on the last decision given the same offered programs. No further proposal is generated.

## Resampling and interpretation

The two corpora contribute 46 contrasts in total. For each role and corpus separately use 24,000 paired crossed bootstrap draws with Python's standard pseudorandom generator initialized with integer 852013. On each draw sample 12 paths with replacement by consecutive calls to randrange(12), then as many columns as the original number by consecutive calls to randrange(n). A column contains a document group in the ranking study and a complete test triple in the supervisor study. Each selected combination of row and column contributes once per occurrence, preserving all offers, controls and generations. Keep the order of the recorded test columns. Repeated labels within a document and multiple offers within a path never form independent bootstrap units. These are marginal checks, conditional on the common development, assignment, fitting and adaptation histories. The publication bootstrap is pooled across the observed source mixture. The source omission analyses are separate.

Use two-sided Bonferroni limits at 1/1,840 and 1−1/1,840. Interpolate linearly at the zero-based index equal to the probability times 23,999. Retain the sign counts and SHA-256 of the ordered integer totals for every contrast. Positive values favor improvement. Require strictly positive lower limits and nonzero interval widths for every member of a contrast family. Report the three families separately. An inference about continued gains in learning from errors requires both five-contrast families, and the assessment of upgrade decisions additionally requires the three decision contrasts. The joint interpretation must hold in both corpora. With twelve paths the tails of resampled estimates should be interpreted cautiously, especially when many programs never change.

This is an analogy to the manuscript's questions. The outcome here is bibliographic regret in percentage points rather than Brier loss. The two original methods, the original 64 search seeds and their bootstrap draws have not been reanalyzed or replaced.
