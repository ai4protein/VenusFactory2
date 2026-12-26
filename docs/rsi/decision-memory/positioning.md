# What would the experiment add?

The scientific question is whether a record of mistakes made by earlier decision rules helps a later rule judge its own replacement. Better literature retrieval alone would be compatible with a fixed admission rule. A lower cost of admission errors could also arise from declining almost every proposal. The two outcomes therefore need separate comparators.

## Closest work

| Question | Existing evidence | Comparison here |
|---|---|---|
| Can selection lag behind search? | [Zhang et al.](https://arxiv.org/abs/2612.12902) compare verifiers on saved candidates in interactive tasks and code. | Score every proposed change against its own parent on an external collection. Account separately for foregone gains and harmful adoptions. |
| Can a local replay test help decide which experience to store? | [Yin et al.](https://arxiv.org/abs/2611.10382) perturb memory in the context of a source decision. | Keep the underlying signals and vary which rule receives blame for a historical error. Check how frequently this actually changes the input. |
| Can a model judge its own progress? | [Guo et al.](https://arxiv.org/abs/2607.24300) compare agent-written checks with an external audit. | The model can change the admission function. It cannot replace the external measure of literature relevance. |
| Can evaluators evolve with the systems they judge? | [Iacob et al.](https://arxiv.org/abs/2606.26294) evolve evaluators and agents under changing objectives. | Test changes to a bounded decision function under an unchanged objective, including its response to past proposed rules. |
| How much of an effect belongs to the path that led to a state? | [Li et al.](https://arxiv.org/abs/2609.33524) compare full trajectories with conditional continuations in quantitative research. | Compare two independent requests at each recorded parent as well as full trajectories. Identical prompts give a direct check on output variation. |

These comparisons use the linked abstracts. They are a focused prior-art check. Neither joint evolution, replay, nor a gap between proposal quality and adoption establishes priority. A distinctive result would specify when assigning errors to their historical owners changes later decisions, how the effect transfers across unrelated assessments and the costs it avoids under realistic reading constraints.

## What the measures mean

A positive gain from a proposal that was declined estimates a missed opportunity at one step. Replacing every such decision would change later parents and prompts. Adding these gains does not predict a new trajectory. A second-stage veto, labeled `rollback` in the event records, leaves the incumbent in place. Restoring the reference is a separate option for the ranker. Neither measures withdrawal of a rule after a trial period.

The model works on aggregate evidence and proposes numerical parameters. The expert task asks which related papers appear early in a fixed pool. It does not test whether a researcher would find a decisive paper outside the pool, complete an investigation faster, or reach a different scientific conclusion. The [RELISH archive](sources.md) supplies independent annotations but does not supply prospective evidence of those benefits.

## Next decisive comparison

For each new parent and proposed rule, score the first decision, use a provisional rule on fresh literature cases, and then supply a new audit signal. Retain both versions. Score the final choice against keeping each version on a subsequent disjoint sample. Charge the provisional period as well as the final period. Include parents selected independently of the history treatment. Randomize the evidence available to the decision maker within matched parents and repeat identical requests to estimate model variability.

Measure the relative change in the rate of improvement against the same change under replay and state alone. Keep a comparator with a fixed decision function fitted on historical judgments. Count distinct external units and distinct decisions. If the rules usually recommend the same action, report that support limitation before comparing realized utility. A replication should address both the costs of making upgrade decisions and the eventual value of the retained search procedure.
