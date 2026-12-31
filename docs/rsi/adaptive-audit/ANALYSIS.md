# Prospective analysis of repeated revision and self-review

## Questions and estimands

Can a literature agent learn to make better use of its own past errors across revisions (RQ3)? Can the incumbent decide when to transfer control to a new rule or restore a predecessor (RQ4)? The [writing intervention](WRITERS.md), [sampling priorities](CAPACITY.md), [question generation](QUESTIONS.md) and [decision procedure](CONTROL.md) precede any estimate. Use every assignment and every generation. Do not substitute a high-scoring revision, exclude a block with invalid proposals or extend a sequence after inspecting outcomes.

The unit of transfer is a journal component. The endpoint is the mean reciprocal rank of the recorded title over the 12 final questions of that journal. Each journal receives equal weight. Repeated uses of those questions are paired measurements. There are 12 crossed writer blocks. A writer block is a replicate of a specified drafting procedure, not an independent human scientist or a distinct independently identified model.

Write D for the submitted draft, N for the active program after each decision of succession, and C for the value of a single draft controlling the five standardized comparisons, averaged across those comparisons. D and N at G0 both use the initial ranker. C at G0 replays all five decisions using the initial rule. The common comparisons hold the available methods constant across drafts and permit the final draft to judge subsequent changes. Actual succession has no sixth offer.

Let L equal C with correctly assigned delayed observations minus C with both memories forced to zero. Both receive the same immediate information. Delayed observations are still charged in the zero-memory arm. A change in L measures whether later drafts derive more value from these observations. A positive L alone does not show improvement in this ability. Jointly inspect the change in C and the matched versus rotated and withheld writing contrasts. This guards against attributing a declining memory-free score to effective learning.

A first-question control takes the lowest eligible position in a pre-shuffled order. A fixed-question control uses G0's probe score regardless of the active controller. A shifted-memory control uses the next journal's delayed observation without changing the immediate question. Recompute the entire sequence under each intervention. The no-return control disables restoration at the choice step while leaving predecessor information visible. The frozen control uses G0's decision, acquisition and update functions with the same submitted ranking offers. The always-accept control takes any eligible offer. The prior and audit controls choose the largest fitting mean or immediate value, with the ordinary tie order. Controllers with overridden gates still spend both observations.

## One family of 34 comparisons

The [executable contrast list](policy_contrasts.py) fixes signs and denominators. Positive contrasts favor the stated hypothesis. All unqualified quantities refer to the matched writing history, the ordinary control and G5. One minimum of 0.005 is applied separately to each of three specified point estimates. It is an effect-size criterion, not a lower confidence bound on the effect.

| Family | Count | Comparisons |
|---|---:|---|
| Learning | 12 | Changes in C and L from G1 to G5 (both require 0.005), final L, final C versus shifted delayed feedback, changes in C and L relative to each alternative writing history, and all four successive changes in L after G1 |
| Authority | 12 | Final N versus G0 (requires 0.005), always accept, prior, audit, frozen controller, no return, shifted memory, empty memory and the two alternative writing histories. Also final C versus prior and audit |
| Acquisition | 5 | Reduction from first-question audits in the fraction of standardized decisions where every audited value is equal, and the effects on C and N versus first and fixed question selection |
| Retrieval | 5 | N versus each of wide BM25, character Dice, IDF cosine, stem Dice and ridge. The initial blend is included under authority |

Within a writer block the first draft is shared. Compute the four comparisons of changes against other writing histories as differences of differences, including both G1 values. For these paired histories the G1 difference must be exactly zero. Retain all 34 scheduled comparisons even when a difference is identically zero. The count or direction of positive results cannot create a new primary endpoint. An audit that breaks a tie without improving held utility is evidence of discrimination alone.

## Uncertainty

Compute one paired score for each writer by journal cell for each contrast. Use integer sums with a common denominator of five times twelve times 27,720. Express the flat-question proportion on this scale as well. Generate 50,000 draws using independent NumPy PCG64 streams with seeds 307294 for writer indices and 307295 for journal indices. Draw with replacement, preserving each original sample size. Use the same draws for every history, policy, generation and contrast. Retain separate writer-only, journal-only and crossed distributions. Cross the sampled writer indices with all sampled journal indices for the joint distribution.

For each distribution use the sorted draws at zero-based indices 1,250 and 48,749 for the individual 95% interval. For a directional test require that the draw at index 73, the lower tail index at 0.05 divided by 34, exceed zero in each of the three distributions. Also require positive means after omitting each single writer block and each single journal. This procedure applies a Bonferroni threshold to the percentile approximation. It cannot guarantee exact finite-sample coverage. Resampling is conditional on the realized training journals, assignments, order of proposals, service behavior and cyclic pairing. In particular the paired journal contrasts retain their assigned neighbor's delayed observation under resampling. They do not regenerate a rotated population.

Require every learning comparison for evidence of sustained improvement in using delayed observations. Require every authority comparison for a consistent benefit of autonomous change management. Assess the acquisition mechanism and competitiveness of deployed ranking under their respective full families. A positive summary across all groups requires all four. An exploratory allocation or incomplete verification prevents confirmatory interpretation regardless of the flags. These criteria concern numerical bibliographic linkage within this experiment. They do not establish unrestricted recursive improvement, improvement on laboratory tasks or publication readiness.

## Failure analysis and reporting

Report all G0–G5 trajectories under each writing condition and the direct deployed and isolated-controller differences. Distinguish invalid offers, equivalent submissions and unavailable predecessors. Record the numbers of eligible installations and restorations, decisions taken and choices below the best legal alternative. At each step separate missed improvements while keeping from harmful installations and harmful restorations, each measured against keeping. Count missed optimal actions separately when a change helps but another action would have helped more.

For G2 to G3 report gains, losses and exact ties separately for the submitted draft, standardized controller and active ranker. Decompose active changes by action type and count ties in the immediate evidence, disagreement with terminal preferences, and cases with no value difference among legal actions. Report these as paired descriptive results even when no aggregate decline is present. Separate location of the failure from a causal explanation. Summaries for journals outside earlier allocations, strict within-journal year boundaries and their intersection are descriptive only.

Preserve all request and failure receipts, total and subset token counters, evidence on actual client identity, and the direct costs only when reported. Verify the realized score tables and contrast definitions independently. No result is eligible for interpretation until complete decisions have been reproduced from the available observations without terminal access, and until the held features and outcomes have been authenticated.
