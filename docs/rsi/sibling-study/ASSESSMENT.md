# Transfer calculation

The [collection plan](PROTOCOL.md) and its [source lock](plan.json) precede all calls. This second lock fixes evaluation code and the historical assessment file hashes during the first part of collection, before the final proposals or any new transfer scores exist. At preparation of this note, the aggregate delivery and token counts of the first wave were known. The plans are local records, without independent registration.

Only after [collection is sealed](sealed.json) and replayable may the assessment runner compare the new judgments on the four old panels. The article-level materials have been studied before. Earlier work has already reported results on the original G5 offers in both years. The new comparisons here concern the new decision rules. The independent assessment code takes the same numerical inputs as the primary implementation. It does not independently reconstruct article-level relevance.

## Interpretation of the starting rule

In the inner ranking comparisons the historical mean covers 40 groups. The pooled comparator gives each of the two new observations the same weight as one of those groups. In the outer decision about rule replacement, the historical signal comes from the first two packets. Reusing a weight of 20 on this mean would give these two packets substantial weight. The outer decision always uses the current rule's coefficients. The pooled initial rule is a fallback in the event of missing delivery at G1.

A rule can change its trial threshold in response to early dispersion. The fifth trial variable is half the absolute difference of the two observations on A. The scale is the same as their mean. When reversing the candidate and incumbent, a zero continuation score remains a tie. The absence of double acceptance follows algebraically from the representation.

## Statistical details

Each stored cell is a signed sum for one path and one six-group packet containing 48 offers. The integer unit of percentage-point credit is 360,000 on the two citation panels and 200,000 on the two category panels. The common contrast denominator equals eight times that unit times 48. Single-orientation return differences use twice the sum of raw gains over the four scored groups. The two-orientation contrast adds the two sums once each. The unscaled packet tables store raw sums over the four scored groups. Repeated slots and failed proposals stay in those denominators. Zero-gain comparisons count as terminal ties within each action. The incoming G5 bank has seven missing slots, which have zero signals and hence are refused by these rules.

The local effect is the mean true minus local submitted return at the same generation. The growth comparison subtracts the G2 local effect from G5. Missing new submissions inherit their own parent. The exposure criterion requires a different retained parent on the true and sham trajectories, distinct subsequent requests and different valid child programs. G5 exposure to the direct manipulation counts differences in the actual prompt, not differences in hidden reassignment indices.

For a refusal, the alternative enters the trial and uses the current rule's continuation score. The saving is zero minus the return of that alternative. For admitted offers the absolute saving from withdrawal is the sum of negative terminal gains on withdrawn trials. If d trials are withdrawn from n admissions in a path and packet, the uniform reference expects a saving of minus d/n times the sum of terminal gains over those n trials, or zero if n is zero. Differences are averaged over all positions. The signal definitions and interventions are distinct.

The [resampler](../../../scripts/evidence_lab/sibling_bootstrap.py) uses SHAKE256 with separate panel and axis identifiers to obtain independent, uniform draws by rejection sampling. All ten contrasts within a panel share the same 24,000 draws. The adjusted lower and upper endpoints are linear quantiles at 1/1,600 and 1,599/1,600. The standard error is the sample standard deviation over the bootstrap means. The small number of packets on the year panels and the few draws in each tail limit precision. Interpret any positive comparisons conditionally on the sampled programs, tasks, and fixed context.

[Reproduction](README.md)
