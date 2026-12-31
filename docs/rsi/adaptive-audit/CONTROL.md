# Decision rule, repeated audit and restoration

## Scientific question

In the earlier [journal study](../journal-results/README.md), 401 of 557 decisions below the best available alternative at the third revision had the same visible gain for every option. This motivates testing how an agent spends a scarce observation. It supplies no estimate for this new population.

We separate three changes. A revision can improve title ranking, change which question is inspected, or change how the controller learns from past mistakes. A better ranker can raise deployed performance even if the approval rule deteriorates. We therefore measure the same draft both as a submitted retrieval program and as a judge of a prespecified sequence of proposals. We also measure the consequences of giving an accepted draft control over the next revision.

## Program language

A [program](../../../src/agent/scientist/evidence_lab/audit_policy.py) has six functions, each a sum of up to 16 distinct constant, linear or quadratic terms. Write a term as an integer coefficient from −999 through 999 followed by at most two one-letter factors. For example, `35b 10g -3bg` means 35 times b plus 10 times g minus three times their product. A lone 0 means an identically zero function. Ranking must use a variable in every term. Sorting factors and terms gives the canonical representation. Repeated factors within one term give a square. Repeated monomials are disallowed. Integer arithmetic determines scores and ties.

- **rank** scores a title. Letters a through l follow the 12 columns of the [question specification](QUESTIONS.md) in order. Inputs are integer millionths. Divide a complete sum by the common squared scale only conceptually. Larger scores rank first, with ties broken by candidate position after independent shuffling.
- **probe** scores available audit questions before any answer is seen. Query ties use the lowest remaining randomized position.
- **install** and **restore** score changing from the incumbent to the offer or to its immediate predecessor. Keep scores zero. Equal maxima favor keep, then install, then restore.
- **update** converts an earlier comparison and its delayed consequence into one state per alternative type. Divide the sum by 100, clip to the unit interval with signs retained and round to thousandths.
- **select** orders teaching examples for the next writer by the current draft's own criterion. It receives terminal evidence on teaching journals after their decisions. It cannot see evaluation outcomes.

All inputs after ranking are bounded by ±1, expressed in thousandths. Signed rounding goes to the nearest thousandth with halfway cases away from zero. Reciprocal ranks for positions 1 through 12 are exact multiples of 1/27,720 before conversion. The [starting program](../../../src/agent/scientist/evidence_lab/audit_policy.py) uses a weighted mixture of BM25, cosine, character, stem and residual scores. It favors questions with disagreement at the top of the rankings. It updates memory with 60% of its prior value and 40% of delayed gain.

## Information before the decision

Consider a pair of strict rankings K and D of the same 12 candidates. Let a and b be their respective winners. For an offer, t marks different winners. The cross-rank measure x equals one minus the mean of the reciprocal ranks of b in K and a in D. The measure h is the fraction of K's top three missing from D's top three, and d is the sum of absolute rank differences divided by 72. The corresponding restoration variables are u, v, w and z. Missing alternatives contribute zero. The indicators i and r mark availability of the offer and predecessor, and c marks agreement of the two alternatives' winners when both exist.

For each legal change, the rule receives the same four disagreement quantities t, x, h and d for that change on the chosen question. The additional variables have the following meanings.

| Input | Definition |
|---|---|
| g, s, b | Audited reciprocal rank gain over keep, its sign and keep's audited reciprocal rank |
| f, p | Ten times the difference between prior mean scores, clipped to ±1, and the sign of that difference |
| q | Fraction of remaining candidate questions, including the selected question, with different winners for this pair |
| r, c | Restoration indicator and presence of the competing change |
| o, k | Competing change's g and f, or zero when absent |
| m, n | Memory for this type of change and memory for the other type |
| a | Turn number divided by five |

A prior is the mean reciprocal rank of the scoring function over all twelve final-panel questions per fitting journal, rounded to thousandths. No teacher or evaluation response enters a prior. The [rank implementation](rank_data.py) also fits a ridge comparator. For each fitting query, center each similarity and the indicator of the recorded title over the 12 options. Minimize summed squared error plus 0.1 times the number of queries times the squared coefficient norm. Solve the 12 linear equations with rational arithmetic and scale coefficients to a maximum absolute value of 900 before rounding to the nearest integer, ties to even.

## After a decision

Observation of a separate delayed question at turn t exposes the reciprocal ranks of the available alternatives for that question. Write y for a change's gain over keep and l for its sign. The indicator w marks the change actually made. For a change not taken, j is its gain over the action taken. For an enacted change, j equals y. Set e to +1 for an unchosen change that outperforms the selected action, −1 for a chosen change that loses to keeping, and zero otherwise. Missing a superior option and enacting a harmful one may occur together. A better option can still be worse than keeping if another action was chosen. The outcome analysis distinguishes these cases.

Before the next turn the controlling rule reprocesses the earlier records in order, starting both states at zero. For each record update the two available alternative types simultaneously, using the same previous state. Carry a missing type's state unchanged. Thus a new controller can assign different credit to errors in the same history. Earlier actions and observations remain fixed. Removing delayed memory sets both states to zero before every decision. Reassigning delayed observations replaces each journal's delayed question by the corresponding question of the next journal in the assigned order, wrapping at the end. Evaluate the current alternatives on that question. The number of answers is unchanged.

## Two decision settings

**Common choices.** For each journal, permute a blend, wide BM25, character four-gram Dice, IDF cosine, stem Dice and the fitted ridge score by the digest of `fixed-choice-v1`, phase, within-phase index and method number. Index the permutation from zero. At turn t in 1 through 5, the prescheduled incumbent is position t−1, the offer t and the predecessor t−2 when available. The methods in the next scheduled comparison are independent of the action taken. A single draft governs all five decisions. This tests its approval function even for the last draft. Past audits and their consequences persist across turns within the journal.

**Succession.** Start with G0. An accepted offer becomes the active ranker and controls the next decision. An installation pushes one version. A restoration removes the most recent installation and restores both ranking and control. Keep leaves this stack unchanged. An invalid offer or a canonical copy of the active program cannot be installed. Restoration can still occur. A failed writing attempt consumes its slot. When assessing a draft in isolation, carry forward the last valid draft. Analyze the original assignments throughout.

Every setting starts a fresh journal history. At each turn the controller sees the available rank orders, selects one previously unused audit question, observes the ranks there, decides, and receives one separate delayed observation. An ablation can discard an observation without reallocating it. All terminal titles and queries are distinct from the audit and delayed panels. See the [scalar replay](reference_walk.py) and [known-answer tests](test_reference_walk.py).
