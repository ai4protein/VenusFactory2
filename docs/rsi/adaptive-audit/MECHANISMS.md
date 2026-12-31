# How a change in scientific search alters a decision

## Scope of the diagnostic analysis

Three circumstances can give the same difference in the mean reciprocal rank of a retrieved title. A revision may change which piece of evidence the agent buys, change how the agent acts given that evidence, or change how the agent interprets a previous error. We will separate these effects using the same ordered sequence of comparisons for each journal. The [primary analysis](ANALYSIS.md) has 34 comparisons. This diagnostic analysis adds no tests or decision criteria. It follows development on artificial records and precedes the writing intervention and examination of real held scores.

The estimand is conditional on the realized proposals, fitting sample and journal panels. A numerical replay can identify the consequence of replacing a rule on these records. It cannot establish what another writer would have proposed under a different curriculum. No additional writer, observation or variant enters the primary comparison.

## Does a more discriminating question improve the choice?

For a given journal, revision and writer, let S denote the submitted policy for choosing a question and F the first remaining position in a shuffled list. Let D denote the draft's decision mechanism and I the action with the highest immediate reciprocal rank. The latter keeps on an exact tie involving keep and otherwise prefers installation to restoration. Write V(q, a) for the recorded terminal utility of the action chosen with question rule q and decision rule a. Each value uses the [same legal alternatives](CONTROL.md) and the same 12 terminal questions.

Report all four values. V(S,D), V(F,D) and V(S,I) are already present in the recorded comparisons. V(F,I) follows by using the immediate rank and the specified tie order on the first-question trace. With scheduled alternatives, the immediate-choice rule cannot change the next menu or the order of F. Check that the corresponding operation on S reproduces every recorded immediate-choice action and that S observes the same questions under D and I. The difference V(S,D) − V(F,D) measures the value of question selection under the proposed decision mechanism. Subtract V(S,I) − V(F,I) to quantify how this difference depends on the decision mechanism.

Separate the comparisons by whether all available actions have the same immediate value under F and under S. Report all four strata, including empty strata. Count changes in action, terminal improvements, exact ties and deteriorations. Sum positive and negative score differences within each stratum. Standardize each sum by the number of decisions across all four strata to recover the net change. These strata depend on the question choices. Differences between strata describe where gains occur.

## Which revised component accounts for a change?

For each adjacent pair from G0 to G5, form eight combinations of the previous and revised versions of three functions.

| Component | What is exchanged |
|---|---|
| Question selection | The score assigned to each as yet unobserved question |
| Decision | Both scores for installation and restoration, including the use of memory |
| Credit assignment | The update that converts earlier choices and delayed comparisons into memory |

Apply each combination as a controller over the same five scheduled comparisons. Restart the history for each combination and each journal. Recompute question selection, earlier actions and memory throughout. Do not feed a hybrid rule the history of an unchanged controller. An unsuccessful writing attempt carries forward the previous valid version. The ranking function is held fixed by the scheduled choices. Selection of teaching examples has already occurred and cannot affect this replay.

For each journal and writer let U(B) denote mean terminal utility over the five comparisons when the set B of components uses the revised version. For a component i, calculate its marginal contribution U(B ∪ {i}) − U(B) when it is introduced in each of the six possible component orders. Take the mean over these orders. Equivalently, the coefficients for a given subset of size zero, one and two are 1/3, 1/6 and 1/3. This is the Shapley decomposition of the observed change in controller performance. The three contributions must sum to U(all) − U(empty) exactly in integer arithmetic before reporting decimals. A component with identical implementations at the two revisions must contribute zero in every cell.

Retain all three writing conditions, all five transitions and all twelve blocks. Report the fraction of positive, zero and negative contributions, the gross gains and losses, and the net contribution of each component. Record the number of blocks in which that component actually changed. Confirm that both extreme combinations recover the existing decision records. Recalculate the decomposition by explicit orders and subset weights separately. Do not use these hybrid comparisons to select a new controller.

## Timing in actual succession

A change in control and a change in retrieval performance need not occur on the same turn. At G3, for example, the incumbent chooses whether to install the third submission. Its ranking may change retrieval immediately. Its decision rule can govern a subsequent succession decision only after installation. Distinguish the generation of the deciding controller from the generation of the offer. For each turn tabulate the incumbent's generation, available options, installations, restorations, retentions, missed improvements, harmful changes, and gains and losses relative to retaining that incumbent. Check these counts against [the recorded choices](REPLAY.md) and the existing opportunity totals. Keep the behavior of a draft tested as a controller on scheduled choices separate from its authority in succession.

The same terminal observations grade many policies. Counts of choices and replays do not increase the number of independent journals or writing blocks. Any explanation for a particular third-generation decline must first establish that the decline occurred in the corresponding trajectory.
