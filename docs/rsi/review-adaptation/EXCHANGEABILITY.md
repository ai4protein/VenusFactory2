# When no prefix can help

Design note developed after the analysis plan, while replay was running and before examining its new scores. No change to the planned calculations or thresholds. This is a conditional argument about the assignment of literature, independent of the fitted method.

## Exchangeable next windows

Fix a fold, both text screeners, all calibration and historical data and the unordered set of 320 evaluation documents. Suppose the 320 documents are assigned uniformly to the positions of the two evaluation packets together. Decisions may depend on the revealed prefixes and earlier training, but must not inspect any future window or use keys correlated with the unseen allocation. Any tie-breaking randomness must also be independent of future assignments. Each directed pair of screeners has eight offers. At the three gates exactly four, two and one advance. The policy cannot alter future assignments.

For one directed pair let d(i) be the difference of the candidate's and incumbent's binary correctness indicators on document i. Write m for its average over the 320 documents. For gate j let R be the full set of still unobserved documents after the prefix windows, including future positions of offers that have already stopped. For the proof one may condition on the entire allocation of *all* elapsed windows, even if the method observed only some of those windows. Given that allocation, future positions are exchangeable. The expected sum in the next five positions of any chosen offer is five times the mean d on R. Consequently the conditional expectation across k advances is

    5 k sum_{i in R} d(i) / |R|.

Taking expectations gives 5 k m, just as for uniform admission. This argument applies anew at every gate, including when eligibility is inherited from earlier decisions. It never requires that repeated uses of a document for different classifier pairs be independent. A comparison with candidate and incumbent reversed has mean -m. All opposite directions have identical quotas. After summing over gates and directions, the expected gain relative to the incumbents is zero. Even without equal opposite quotas, a prefix-only policy and random admission have equal expected gain under the stated assumptions if the two policies use the same fixed quota per direction and gate.

Thus an observed advantage in a single shuffled layout can be real for that arrangement and still be uninformative about persistent improvement. Under exchangeability, prior errors may change the estimated mean among remaining documents but cannot distinguish the eligible offers at a gate or improve expected payoff over uniform selection at the same fixed quotas. The hindsight choice of the best offers can have a large advantage by using unavailable information.

## What the argument does and does not rule out

The actual hash sort is deterministic. The argument is about a hypothetical randomization of the **combined** evaluation set. It does not imply any observed fold must score zero. Conditioning separately on two different packet compositions can preserve predictable heterogeneity across packets. Ordering by key or disagreement also changes the assignment law. An agent that can inspect future topics, choose which documents arrive next or change the number of advances faces a different problem.

For a counterexample, consider one directed pair with differences of +1 correct classification per window of five documents for four of the eight offers in all four windows and the others -1 throughout. Every next window is identifiable from the first. Under the same quotas, ranking by the visible advantage earns seven more correct decisions in expectation than uniform selection. No history is needed. A positive score in a persistent environment still needs a test against a simple prefix rule.

The primary layout is therefore useful as a negative control for the mechanism under random assignment. The other two layouts stress the robustness of a comparison and are not independent evidence of persistent subpopulations. A future test of updating ability needs a reason for within-offer information to predict later gains, an external check of that link and a separate comparison against fixed policies that can exploit it. Selecting arrangements after observing the sign of the effect would not meet this requirement.
