# Can journals contribute unequal numbers of decisions?

This is a post hoc design analysis of the [screening inventory](../README.md).
The size distribution, the equal-quota results and a preliminary calculation
for varying quotas are known. In particular, 123 journal groups can supply
890 disjoint episodes in chronological order. A cap of 12 per journal
permits 500 episodes. In the one-net-win example its probability of at
least eight wins is about 80%. These observations motivated the analysis.
Do not use any article judgments or select a cap on the basis of outcomes.

Keep the article costs, stages and two terminal reads per procedure.
Each journal retains equal weight in the target mean, even when its
number of episodes differs. Recompute the capacities using anonymous
year counts and cross-check their survival curve against the existing
equal-quota enumeration. Count journals with at least one complete
episode. Describe concentration, episode totals and the effect of
giving equal weight to episodes instead of journals.

## Assumptions to vary

1. For caps from 1 through 50, let a journal with K episodes gain one
   net hit with probability K/50, otherwise tie. Journals are independent.
   Calculate the exact probability of eight or more positive journals.
   Repeat with independent episodes each gaining one hit with probability
   1/50, otherwise tying. Explain the null needed to interpret the result.
2. Consider tests controlling size 1/80 for the null of zero *mean*
   improvement with no sign symmetry. Bound their power against independent
   journals each with expected gain 1/50 if the null class permits rare
   journals losing one hit on every episode. Also check losses of two.
   Compute necessary journal counts for power 4/5. Report how dependence
   within journals and feasibility of the adverse cases affect interpretation.
3. Give testing the advantage of independent episodes. Assign losses
   of one hit probabilities 0, 1, 5, 10, 20 or 50 per thousand and gains
   of one hit 20 per thousand more, otherwise ties. Use all 890 episodes.
   For each set of active positions allow an optimal symmetric two-sided
   conditional test of size 1/80 under independent fair signs. Include
   randomized boundary decisions. Explain the class of tests covered.
   Check small cases by enumeration and the fair-sign null by direct
   calculation. Report numerical probabilities for every scenario.

All distributions are hypothetical. Do not estimate loss rates, assume
independent journals are established by metadata, treat the sign null
as a mean null or use this exercise to release the reserved outcomes.
