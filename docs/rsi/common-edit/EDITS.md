# Two new edits under a common information budget

## Retrieval objective

Take the [paired sample](ELIGIBILITY.md) as assigned. Each article supplies 80 positions selected without reference to publication keywords, title overlap, or performance. For fitting, both teaching waves and the first assessment a marked position is a word repeated in at least one publisher-supplied keyword. In the second assessment the reference is the article title. Use the same reference type on both articles of an assessment pair. Publisher keywords on the title panel never enter an outcome. No title score or title summary may reach a writer.

Use the first occurrence of each NFKC case-folded form and the [12 numerical features](../curation-adaptation/STUDY.md). Split abstract text into words in XML paragraph order. Omit structural headings and any abstract paragraph explicitly reserved for keywords. Apply the same word boundaries and case folding to the reference fields. A hit requires equality of the complete form. Exclude the function words listed below from the reference set before matching. Keep all positions in the abstract, including function words. Keep every paper, including a target with no recorded hit.

```text
a about above across after again against all also am among an and any are as at be because been before being below between both but by can could did do does doing down during each either for from further had has have having he her here hers herself him himself his how i if in into is it its itself may me might more most my no nor not of off on once one only or other our out over own same she should so some such than that the their them then there these they this those through to too under until up us was we were what when where whether which while who whom why will with within without would you your
```

A short list contains 16 positions from the second article. Its precision is the fraction of those positions that are marked. Two positions are selected from each block of eight in the first article. The immediate and delayed blocks, tie conventions, mutable rule fields, stacks and credit observations follow the [decision specification](../curation-adaptation/DECISIONS.md). All fit statistics refer only to the 30 articles in the 15 fitting pairs. The target is a property of published descriptions. Technical relevance, the correctness of protein annotations and experimental utility do not follow from this metric.

## Initial state and common comparisons

Use the [initial program](../../../src/agent/scientist/evidence_lab/audit_policy.py) throughout as the common starting code and reviewer. Five ranking alternatives give the editor a historical record to learn from. Their review and example selection functions equal the initial functions. The first two rank on within-abstract recurrence alone (`1i`) or length with earlier positions preferred (`2a -1l`). The third uses both types of evidence (`3i 1a -1l`). The final two are compact representations of the linear and quadratic ridge fits to the 30 articles. Omit their intercepts, retain at most 16 terms with the largest absolute fitted coefficients and round after scaling the largest absolute coefficient to 999. Break ties by feature order, with main effects first and products ordered by the indices of their two factors. Use nearest rounding with ties to even. Discard rounded zeros. A fit yielding no terms fails the feasibility check. Keep the exact two fitted rankers as controls. No rule can access a word identity.

Vary the order of the five historical offers by writing block. Use the first twelve distinct permutations in digest order with seed `common-edit-2026-a` and domain `proposal_order`. Show all five on the initial teaching wave. Use all five in the controlled review test for every editor. The order and observations for one writer block are common to every starting condition. The starting code is unchanged. Strong supervised rankers are required comparators because the common initial program was written for a different retrieval task.

## Which historical decisions reach the editor?

Read all twelve writing blocks of the earlier [authoring series](../curation-adaptation/writers.lock) by their original numbers. Take only the selector polynomial from each specified revision. No earlier prediction or assessment result enters an edit. Carry an unavailable selector from the most recent valid submission, falling back to the initial selector. Each writer block has these nine conditions.

| Name | First selector |
| --- | --- |
| initial | Original program before the earlier writing study |
| shared | Shared G1 |
| paired2, paired3, paired4, paired5 | Matched histories at G2 through G5 |
| displaced5, withheld5 | Corresponding controls at G5 |
| regret | Fixed largest missed gain or realized loss |

On each wave the first article produces five factual ranking decisions. Construct the history under the current reviewer held in charge. At round one this is the initial program. At round two the current reviewer is the new first edit when valid, otherwise the initial program. In the second wave only, replace offer two with the first edit. When computing feedback, a missing edit leaves that offer absent. Apply the same 24 fresh article pairs to every arm in the corresponding wave. The second article supplies retrospective teaching outcomes. No current choice can use that article.

Form one example for each legal alternative to keeping. Its inputs to the selector are the [credit features](../curation-adaptation/FEEDBACK.md) of the actual reviewer. Grade the example on the second article of its teaching pair. For the regret comparator give a chosen alternative the positive part of the hits lost relative to keeping. Give an unchosen alternative the positive part of its advantage over the chosen action. Take higher scores first, then earlier teaching pair, earlier turn and installation before return. A missed improvement is a decision to keep when a legal alternative is strictly better. A harmful installation or return scores strictly below keeping. Keep six distinct article pairs and at most one comparison per pair. Present these examples in pair order, hiding selector scores, original generation, arm and condition identity. Retain a numerical audit of which examples were chosen. At round one only the six examples may vary across the nine prompts for a given block. Under all conditions, including regret, use the first edit's own selector for round two if the edit is valid. If unavailable keep the assigned initial selector.

Each revision can change the ranker, the rules for accepting and withdrawing changes, memory credit, selection of examples and delegation of review. These programs may form new bounded arithmetic expressions. The second call also sees the first program and its own second-wave evidence. The experimental conditions compare the procedure that prepares the initial prompt. Revisions and subsequent evidence choices are consequences of that first difference.

## Capacity requirements before a writer is requested

1. Bound both supervised fits and reproduce all numerical training inputs. Require all five baseline offers to have distinct rank expressions and at least one differing short list for each pair of alternatives on the fitting articles.
2. On the first teaching wave under the initial reviewer, count each article pair at most once for each type of opportunity, across all twelve orders. Require at least six pairs across at least three journal groups for an offered installation better than keeping and separately for one worse than keeping. Apply the same minima to returns. Also require at least six pairs across three groups each with a missed improvement, a harmful installation and a harmful return. All comparisons here use the target of a teaching pair. No actual assessment label is available.
3. At the first call, each selector must supply six examples. Require at least two different examples in paired5 relative to shared in at least six of twelve blocks, of which at least three are among blocks 06–11. Require at least four blocks with at least two different examples for paired5 relative to each of displaced5, withheld5, initial and regret. Compare the numerical examples shown to the writer as multisets. A difference in sort order alone cannot qualify. All writing conditions and blocks remain in the analysis.
4. Record the two teaching waves and separate the first and second articles of the assessment pairs by role. No feedback from a second wave may enter a first prompt. No target outcome, article identifier or lexical identity may enter either prompt. Stop if a change to the assignment order or any evidence digest is detected.

These checks precede new edits. Failure stops this design. A complete trial would still require a separate inference plan, protocol for charging every call, independent replay of decisions, software inspection and held-out comparison. Repeated uses of a single menu and repeated scorings of a submitted program contribute no additional independent writers.
