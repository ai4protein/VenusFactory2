# Readiness for a broad scientific claim

## Assessment after the first screening experiment

The evidence supports a study of the limits of self-evaluation. It does not support a claim of sustained recursive improvement or a general advance in protein engineering. The distinguishing observation is a discrepancy between retrospective judgments of an update and the same update's measured value on a different sample. Five third-round decisions that appeared to prevent a loss on the feedback sample instead excluded better rankings on held-out families. On the next round, retaining the incumbent was again preferable on average. The direction of this discrepancy matters when judging seemingly successful safeguards.

| Proposed claim | Evidence | Defensible interpretation |
|---|---|---|
| Past results change the agent's behaviour | The paired arms take different actions after sharing G1 | A behavioural response to available information is observable. It may include differences in subsequent proposals. |
| Feedback improves the final ranking | G4 recall was 70.13% with history and 70.15% with history masked | No demonstrated advantage over access to the current state alone |
| Decisions improve across generations | The lowest mean regret in the history arm occurred at G1 on the common comparisons | No sustained trajectory |
| Conventional approaches cannot recover the same evidence | A simple positive centroid reached 73.82% and iterative ASReview components reached 71.84% | Both point estimates exceeded the G4 history result. Uncertainty remains substantial. |
| More feedback families resolve the problem | In [subset replays](sensitivity.md), the tie rate fell from 20.88% to 6.34%. Same-sign decisions rose from 48.83% to 59.67% and opposite signs from 30.29% to 33.99% | The number and relevance of tasks should be studied separately. |
| Better screening would establish better protein models | The screening labels measure the original review's inclusion decisions | No inference about protein-level outcomes |

## Priorities for a stronger test

1. **Independently held outcomes.** Separate whoever develops the method from whoever constructs the final benchmark and adjudicates eligibility. Register the primary outcome, the family key, the analysis code and a meaningful improvement before unlocking outcomes. Preserve the number of skipped and ineligible topics.
2. **Mechanism.** Fix the proposals across the arms and compare otherwise identical updates with true feedback, a state-only history and an uninformative history with matched formatting. Apply the new rule to subsequent tasks. A change in language or a different threshold is insufficient evidence of improved decisions.
3. **Replication.** Vary development partitions and independently draw screening seeds. Analyse variability across review families and model paths separately. Quantify how often the result changes sign when a family or a whole data source is removed. Additional permutations of existing labels do not increase the number of independent reviews.
4. **Practical effect.** Measure work needed to reach an agreed recall target, the number of missed inclusions and the cost of obtaining feedback. Evaluate a real reviewer's time and error rates in an independently supervised prospective comparison before claiming practical savings. A seed chosen from known inclusions is a favourable starting condition.
5. **Scope of the manuscript.** Keep the retrospective protein results separate from the evidence-screening and metadata studies. Existing reuse results address transfer between tasks. No additional claim about protein performance follows from a policy that ranks publications. The [manuscript evidence map](claims_audit.md) gives locations and denominators.

The editorial standard for a broad claim includes scientific importance across disciplines. See [Nature's editorial criteria](https://www.nature.com/nature/for-authors/editorial-criteria-and-processes). The tests above are our research design priorities. They are not journal-imposed numerical thresholds.
