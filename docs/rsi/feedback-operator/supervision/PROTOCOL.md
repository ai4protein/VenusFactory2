# Transfer of a learned rule to decisions about the learner itself

This is a secondary test motivated by a limitation identified in internal review. The [five-generation experiment](../PROTOCOL.md) changes how a ranker is assessed. Its outer rule for adopting an improved learner stays fixed. Here each retained learner is used as a supervisor to judge actual proposed replacements for the first learner in its own lineage. This extension was designed after the development results were known, while [sibling proposals](../forks/PROTOCOL.md) were being collected, before ranking either external corpus. It cannot change the main decisions or demonstrate how the original histories would have evolved under a different supervisor.

## Challenges

Every proposal and parent is fitted separately on the same external adaptation examples as in the two other studies. The stored group costs of the parent and of each proposed program supply the observations. They are actual simulated bibliographic losses. The supervisor does not see proposal text, its treatment, the program specification, later outcomes or document identifiers. Each missing proposal receives its parent's scores.

Within each corpus use the existing test-column order. For each treatment in each packet set h to the signed average saving against the parent on the first 20 groups, in basis points rounded once to the nearest integer with ties to even. Divide the sum of the 20 raw cost differences by 3,200 before rounding. This history is available for every alternative, including the prior baseline.

The next 30 groups form ten consecutive triples. Use only packets 1 through 24 to supply the history for fitting the supervisor. For each packet in ascending order use the paired, mixed and pooled offers in that order, and for each offer traverse the ten triples in order. This yields 720 training examples, two packets per parent. Each example contains h and the three signed savings x, y and z on successive groups. Divide each raw group difference by 160 to obtain the gain in basis points without rounding. Distinct offers with identical predictions remain in the denominator.

Starting at group 51, take consecutive non-overlapping triples. Discard only the final incomplete triple. For each path p use packets 24+p, 36+p and 48+p. At each checkpoint G0 through G5 evaluate all nine treatment-specific offers from those packets on every triple. Neither a test packet nor a test triple contributes to the 720 calibration examples. The fixed h estimate does include earlier observations of each test offer. Each program makes decisions about alternatives to its own G1 parent. The challenge is identical for all generations. This is a paired comparison of supervisors at fixed opportunities.

## Timing and loss

The initial decision sees h and x. The review additionally observes y. A rejected offer earns 0, an offer rolled back earns y and a retained offer earns y+z. The realizable hindsight regret per period in percentage points is

$$
[\max(0,y,y+z)-b y-c z]/200
$$

where b indicates a trial and c indicates continuation. The supervisor is fitted using the same [branch-specific rewards](../PROTOCOL.md), cell definitions and backoff rules as the ranker experiment. It can change only one original branch per offer. We fit on correctly paired consequences, all outcomes shuffled within their original action, and shuffling each of the three actions separately. Reassignment uses the same path-specific ordering as in the primary analysis. Freezing decision code before external scoring enforces the information restriction in offline replay. This is not a live system deployment.

Use five further reference policies. The original rule grants a trial if x is positive and retains it if x+y is positive. The empirical sign rule fits on the sign of h with minimum support 20. A past-performance baseline tests x+20h and, conditional on a trial, x+y+20h against zero. Also include always rejecting and always retaining. All see the same offers. No supervisor receives a new model call. An error in terminal direction is a refusal or withdrawal with z positive, or continuation with z negative. Also count opportunities with positive realizable regret for each action. These events need not coincide.

## Criteria

For each of the two corpora, report the following thirteen paired savings in percentage points. Compare the aligned G5 rule with aligned G1 and G3, the five reference policies, the fully shuffled rule and the three single-action shuffles. Then compare the advantage of alignment at G5 with that advantage at G1 and G3. Positive values favor the later aligned rule. Average equally within path over its nine sibling offers, then across paths and disjoint document triples. Combine the two marginal standard errors in quadrature and use four standard errors on either side of each estimate. This is conservative for 13 comparisons under a t distribution with 11 degrees of freedom. Intervals remain approximate and conditional on the fitted learners, historical estimates and common calibration sample. Report path and triple deletion ranges.

Require at least 50 test triples and at least 20 distinct triples per sign of the benefit from changing each initial action. Require at least 48 delivered offers in each of the randomized arms across all 60 packets. Require lower bounds above 0.01 percentage points for the eight comparisons with the two earlier generations, the five references and the fully shuffled control. Require positive lower bounds for the five remaining contrasts. Require no increase in aligned mean regret and no decrease in the benefit from alignment between successive generations from G1. Both corpora must pass to support sustained transfer to upgrade decisions. Analyze both even if the first fails.

A separate model is not trained on each triple. The same proposals and fitted policies recur across articles and generations. The two corpora share offers, paths and scoring code with the primary study. This secondary comparison does not independently replicate the primary experiment. It tests whether a decision rule can transfer one level up, conditional on the existing proposal bank. Whether changing the original supervisor would improve future descendants requires a separate intervention.
