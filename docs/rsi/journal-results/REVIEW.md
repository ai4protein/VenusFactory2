# What the evaluation establishes

## Feedback and revision

The three stages of feedback have different interpretations. During **writing**, a model can use a history of decisions and consequences to revise its memory and approval rules. During **adaptation**, the resulting program updates its memory from new examples. During **succession**, the incumbent chooses whether a new program will control subsequent decisions. The experiment measures all three on the same set of publications.

An improvement over the starting program can arise from a better initial preference, greater use of feedback or a change in the program exercising control. The most direct measure of a change in learning is the change from G1 to G4 in the benefit of adaptation, together with the corresponding differences across writing histories. Neither the within-history change nor its comparison with the alternative writing conditions met the directional criteria. A claim that the system learned to improve its own learning would go beyond these observations.

The largest measured gains arose early. The three final drafts had similar mean reciprocal rank after adaptation. Recurring journal identities and fixed adaptation examples could allow a common preference for a few retrieval methods to transfer across histories. A simple selector using method means was competitive, and in the recorded comparison its point estimate exceeded that of the adapted G4 draft. The data cannot identify which internal reasoning led to the writers' choices.

## Approval and restoration

The approval test on common choices isolates the decision rule. The active sequence lets earlier decisions change the legal set and the rule governing the next decision. The two tests therefore answer different questions. Comparing alternative actions after an observed history estimates local consequences, while following a full comparison path estimates the cumulative performance of a fixed intervention on the submitted drafts. A different history during writing could also have changed which drafts were offered.

The G3 action counts provide evidence about the limited discrimination of the current audit question. A single anchor often assigns the same value to all legal actions, and sometimes separates them in an order that differs from the held questions. The [analysis with earlier anchors](RESOLUTION.md) reduced ties at an additional cost. Its local advantage over the observed choices changed sign by G4. A future evaluation could allocate a common number of observations across questions, freeze the allocation rule before revealing outcomes, and measure both the immediate error and the consequences for later control.

The invalid G4 drafts are informative. In the matched condition, 464 of 1,856 journal and writer combinations at G4 lacked an eligible offer. Comparing raw counts of wrong installations across generations would confound available opportunities with decision quality. The [decision table](gate_account.csv) includes assigned slots, legal opportunities, failed submissions and ties. Inference uses the original assignments.

## Limits of inference

- **Sampling.** All 256 journals had appeared in an earlier roster. Removing earlier articles, duplicate identities and observed author signatures leaves possible dependence through journals, authors with different signatures, indexing conventions and model training. The [subsets](subsets.csv) describe sensitivity to earlier roles and calendar separation.
- **Replication.** The 928 terminal queries recur across policies. The 1,856 journal and writer combinations are crossed observations. Treating every menu or every decision as independent would overstate precision. Only eight writer blocks inform between-writer uncertainty.
- **Budget.** Each writing arm received 32 opportunities. The same time and response limits allowed different realized token use. The [metering record](../journal-generalization/ORIGIN.md) identifies the requested model and effort. It does not independently identify the serving model, guarantee equal computation, or establish a monetary cost.
- **Endpoints.** Matching an indexed heading to its recorded title tests linkage. Other titles may also be relevant. Neither experimental validity nor the quality of biological hypotheses was scored. The results concern the bounded language, the recorded histories and the historical articles.
- **Scope.** The [first cohort](../journal-generalization/ORIGIN.md) supplied completed submissions for a distinct evaluation. Its original late outcomes remain withheld. Combining this analysis with earlier studies would require a new plan accounting for shared software, sources and choices made after earlier results.

The most defensible conclusion is that adaptation helped retrieval in this setting, with little evidence that successive revisions increased its benefit. The evidence does not warrant promoting a new production policy.
