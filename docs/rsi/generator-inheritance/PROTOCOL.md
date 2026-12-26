# Does assigning errors to the rule that acted improve inherited search?

This follow-up asks whether a generator can be improved, retained and reapplied to a new comparison. The preceding [trial](../trial-learning/PROTOCOL.md) retained a particular decision rule but proposed its search direction afresh at each round. Its cost table described the round-start rule even when a different rule had been used. Here a proposed program specifies how to turn earlier errors into a future rule. Its retention depends on its observed value on new development cases. These are offline decisions about bibliographic rankings. There is no interaction with production ranking or model weights.

## Population

Use 2024 open-access protein reviews from Europe PMC. Replace 2025 by 2024 in the previous query. Before selecting 600 records by SHA-256 order of `vf-replication-seed|PMID`, exclude the historical identifiers and every MED identifier and normalized title in the 2025 search and all 600 original bibliographies. Use the same exclusions for the candidate set, including cross-year aliases. Follow the [original grouping and scoring procedure](../trial-learning/sources.md) with these added exclusions. Keep the metadata inventory closed to outcome evaluation until model calls are sealed. This sample is earlier in time and uses the same index as the previous study. It tests transfer across disjoint sets of known documents. It does not represent a later prospective deployment. Citations measure a particular relation between documents. They do not give independent relevance judgments.

## Design principles

* Use fresh local requests for all new proposals. Keep unsuccessful calls and account for missing usage. Provide the same time, reading and candidate budgets for all model arms. No ranking or title from the new cohort enters a model prompt.
* Test each retained generator with a common parent, a shared calibration budget, the same list of independent upgrade opportunities and disjoint test observations. Score starting, proposed and selected versions separately. Preserve zero changes and failed requests. The principal comparisons concern the retained system, including unsuccessful attempts.
* Distinguish errors assigned to the rule that acted during the trial and after its continuation from errors recomputed under the rule at the start of the round. Include a condition without explicit cost feedback. Compare with an empirical optimizer that uses real historical signals without any model calls.
* Report changes in both loss and ability to reduce future loss. Improving a rule, learning when to change it and learning how to generate better rules are different claims.

## Historical rounds

Use the two historical score files, sources, filtering, reference, 15 alternatives, six paths, 15 blocks and development ranking credit in the [two-period trial](../trial-learning/PROTOCOL.md). Use the new permutation salt `inherit-{source}-{c}` in the family ordering, retaining 165 BioASQ and 45 RELISH triples per path. Paths reuse the historical family population. This is a new partition and run of the learning process. No development record comes from either review cohort.

A generator is a seed with a gate, carry percentage and nine cutoffs, a nonzero eleven-component search direction and a history window of one to four completed rounds. As in the preceding study, evaluate additive steps 0, −1, +1, −2 and +2 with component clipping. Minimize mean two-period loss on the most recent available rounds up to the requested window, choosing the first minimum. Repeated candidates consume a slot. Without any previous data use the seed. G0 uses the original gate of zero, 50 percent carry and zero cutoffs, without fitting.

For every round, refit the inherited generator to completed history. The resulting rule is the incumbent for that round and can differ from the preceding final rule. A new model proposal supplies a competing generator, which is also fitted only to prior rounds. Use three fresh blocks A, B and C of 1,260 historical ranking decisions each. The incumbent judges a proposed replacement using the same gate and audit as in the preceding trial. Signals x, y and z are reductions in two-period ranking loss in the three blocks, rounded once to integer basis points with ties to even. The incumbent uses x to decide whether to try the proposal in B and x and y to decide whether to continue in C. It cannot see z before continuing. If continued, inherit the new generator. Otherwise retain its predecessor. A failed call leaves the inherited generator intact. All failures remain part of the evaluation. The recorded historical after-rule is the one used in C.

Each loss in percentage points is

\[
L = [\max(0,y)-by+\max(0,z)-cz]/200,
\]

where b and c indicate use of the proposed version in B and C. A trial can be withdrawn after its first cost. The rule for continuing is b=1 and a carry-weighted average of x and y strictly above the cutoff for their sign combination. The gate for a trial is x strictly above its threshold.

## Conditions and budgets

* **Active** assigns direct costs to the rules applied in A, B and C. It uses the incumbent in A, the proposed rule in B if tried and the proposed rule in C only if continued.
* **Frozen** recomputes direct costs under the round-start incumbent for all three blocks. Both conditions include the counts, signals and five costs in each sign cell. Both give the actual prior substitution decisions, outcomes and proposals. Only direct cost assignment differs by design.
* **State** sees the recalibrated rule and its generating program, without a separate error record. All three conditions have the same numerical optimizer with true past observations. Feedback supplied to the model is additional information.
* **Empirical** uses the previous exact gate optimizer with a choice between two terminal rules on completed history. During development it faces the same admission mechanism, retaining a concrete rule between rounds. In transfer it is fitted from scratch on the full common calibration group. Its calibrated performance is constant over generations. **Zero** is G0 without adaptation.

Use the local Codex CLI requesting gpt-6.3-astra with ultra reasoning, no shell or subagents. One shared initial call per chain, then three conditions with order rotated by chain and generation. Six chains and five updates give 78 physical calls and 90 linked model decisions. No retries or replacement of a missing response. A failed round with no valid generator stops the run. Retain failed, oversized and invalid responses and unknown token counts. One opportunity per slot, 360 seconds, 8,000 response characters and up to five nominations per search. Recalibration also uses at most five choices per retained generator. Zero and absence of a generator are single fixed rules. Numerical computation, elapsed time and tokens are measured separately. This budget matches model opportunities and ranking depth across model arms. It does not equalize actual tokens. Do not compare the empirical learner on token efficiency.

## External recalibration and transfer

Use neighboring pairs of six-review groups in the predetermined order and drop at most one final unpaired group. Require at least 30 pairs. Evaluate both directions A to B and B to A, averaging directions within the pair before inference. For one direction use every direct decision from the calibration group as a single new training block. These 1,620 opportunities comprise six review queries, three periods, six permutations and 15 challengers. Apply each retained generator to the same fresh block irrespective of its historical window. Test its selected rule only on the other group. This design tests the seed and direction on common data. Different historical window lengths have no direct effect at recalibration. No new model proposal can use the test observations.

Record four quantities at G0 to G5.

1. Primary loss for deciding whether to change a rule. Use all 78 physical offers in the previous development study for every judge, including failures represented as no change, rejections, withdrawals and repeats. The proposal bank is separate from this run. It still comes from the same model family and historical data. Use the three period loss reductions and six permutations of the [preceding protocol](../trial-learning/PROTOCOL.md).
2. Direct loss of the recalibrated rule on ranking comparisons. This measures the generator's output after common calibration.
3. Adaptation gain, defined as direct loss of the generator's seed on those same test cases minus direct loss after common calibration. For empirical and missing generators use G0 as the seed. A poor seed could increase this gain. Require simultaneous improvement in calibrated performance.
4. Direct loss of the historical after-rule with no external recalibration. This checks transfer of a specific decision rule.

## Criteria

Use 12 paired contrasts. Orient every contrast in favor of active feedback. Report G5 primary and direct loss reductions against frozen, state, empirical and zero (eight contrasts), direct reduction from G1 to G5 in active (one), and the G1 to G5 change in adaptation gain both in active alone and relative to frozen and state (three). Use approximate t intervals with five degrees of freedom and two-sided Bonferroni correction at familywise 0.05. Add the sample variance of the six chain means divided by six to the sample variance of pair means divided by the number of pairs. Include single-chain and single-pair deletion ranges. Report the difference between late and early improvement using G1, G3 and G5. The only units of inference are learning paths and pairs of review groups. A shared historical corpus, common proposal bank and possible similarity between topics limit inference.

Claim added value for assigning costs to the acting rule on an endpoint only when both adjusted lower limits versus frozen and state exceed zero on that endpoint. To support an increasing ability to search, require all three positive adjusted adaptation lower limits, positive adjusted direct improvements over G1 and all four G5 comparators, and lower mean direct loss at every step after G1. Require superiority to all four G5 primary comparators for a claim about decisions to replace rules. Retain ties and direction reversals. An isolated gain, aggregate across heterogeneous endpoints or favorable sensitivity result cannot replace these criteria. Independent replication on a different source and a useful scientific outcome would still be necessary for a broad claim.
