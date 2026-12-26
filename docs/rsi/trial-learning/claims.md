# Scope of the evidence for RQ3 and RQ4

This assessment concerns the [trial results](results.md) and the [existing manuscript claims inventory](../decision-memory/claims.md). The unit being changed is a numerical rule for trying and retaining another rule. The new evidence comes from offline decisions about recovering references from article titles. It does not measure a laboratory intervention, clinical benefit or the quality of a discovery.

## What would count as a contribution?

Iterative design from a history of previous agents appears in [Automated Design of Agentic Systems](https://arxiv.org/abs/2408.08435). [AFlow](https://arxiv.org/abs/2410.10762) searches over workflows using experience and execution feedback. The existence of a search loop or an archive alone therefore provides little basis for claiming novelty here. A more specific question is whether the system learns from mistakes about changing itself, and whether that information improves future decisions beyond a simple fitted gate.

The public [Nature editorial criteria](https://www.nature.com/nature/for-authors/editorial-criteria-and-processes) and [Science author information](https://spj.science.org/content/page/science-information-authors) emphasize scientific significance. The following assessment is our interpretation of the evidence. Neither journal specifies the experimental thresholds used in this project.

## RQ3

A trajectory of lower loss can reflect better ranking decisions, changes in the set of alternatives, or the ability to choose better updates. The common-bank comparison holds alternatives fixed across checkpoints within a path. The external queries use new documents. The new task still uses the same ranking families, a fixed depth and constructed pools. Reusing the same six trained paths on additional permutations cannot supply independent replication.

A retained numerical rule does not specify how later alternatives are generated. A subsequent experiment would need to inherit and reevaluate a search procedure using separate calibration and evaluation data. It should distinguish any advantage of first acquiring multiple options from subsequent changes to the direction of search.

## RQ4

Measure the gains forgone by declining a change, the harm paid during a trial, the cost of continuing a harmful change and the cost of withdrawing a beneficial change. The underlying measurements include the unchosen outcomes for both alternatives, which are available in an offline ranking comparison. A live decision maker might not observe them. Withholding a recorded cost from the model leaves the numerical fitting step intact. The intervention concerns the information supplied to a model in addition to that step.

A common starting rule, shared outcomes and repeated candidates allow many decisions to tie. A small loss or a high number of refusals alone gives no evidence of improvement. Compare the paired choices that differ and show how much loss they change.

## Submission assessment

An effect on the recovery of references unique to one sampled review would have a narrow interpretation even if all prescribed contrasts were positive. To support a broad claim about scientific reasoning, the finding would also need an independent task with a different source of judgments, such as blinded expert assessment of the relevance and fidelity of evidence selected for a research question. Inference on text retrieval should remain distinct from claims about protein engineering outcomes. Online production settings, other Scientist workflows and the Agent and Researcher modes were outside the intervention.
