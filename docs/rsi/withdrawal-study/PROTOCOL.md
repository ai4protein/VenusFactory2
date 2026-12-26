# Does withdrawing a provisional upgrade improve literature decisions?

## Question and scope

Evaluate the frozen Scientist decision rules from the [memory study](../decision-memory/PROTOCOL.md) on a third source of literature judgments. A first screen can reject a candidate rule or put it into temporary use. A second screen can keep it or reinstate the previous rule. The first period of use carries a cost even if the change is ultimately withdrawn.

This is an offline simulation of decisions under a new cost model. In training, the second screen preceded any change. No production policy changes here. No new model calls or feedback from this collection enter the learned rules. This is a transfer test of decision rules on common replacement cases. It does not estimate the quality of new model proposals in this collection.

Freeze the design, source identifiers, scripts, development histories and numerical inventory before scoring the new topics. The judgments are public. File access for eligibility uses identifiers and metadata. The local freeze is distinct from independent prospective registration. Preserve every eligible topic regardless of the direction or absence of gains.

## Assignment

Use the [OHSU TREC Genomics 2005](https://dmice.ohsu.edu/trec-gen/2005data.html) complete ad hoc judgments, topics 110 through 139. Topic 135 has no entries. Restrict the claim to literature selection in these topics, which extend beyond protein-specific questions. Apply the [exclusions and order](sources.md) across the entire retained corpus. Within each topic use nine disjoint pools with at least 20 documents each. The top ten positions in each pool carry equal weight. The primary rating gives half credit to a possible match. Use definite matches alone in a sensitivity analysis.

The first three pools form one period, the next three a second and the last three a third. Within each period evaluate the 15 common rankings against the historical reference. Use the frozen ranking weights, reciprocal-rank formula, top-ten score and admission rules. For each of the [18 historical changes](../decision-memory/challenge.md), compute the decrease in mean regret from replacing the parent rule with the proposed rule. Average over all six role assignments within that period and all 15 comparisons. Round the difference once in basis points, ties to even. Preserve repeated proposals. The three periods use distinct documents.

## Decisions and costs

Use all six orderings of periods A, B and C within the same topic. Let x, y and z denote the measured improvements from replacing the parent with the challenger in those periods. Each tested decision rule evaluates the same changes. The costs of a temporary change apply to the outer decision alone.

1. With x available, use the challenger in B if x exceeds the initial threshold. Record this indicator as b. Otherwise retain the parent throughout.
2. Score the active rule on B. Also measure the other rule on the same judgments to produce y. If b is one, apply the tested rule's weighted cutoff to x and y. Continue the challenger only if it passes. Let c indicate use of the challenger in C.
3. Only then use z to evaluate the C decision. Both versions have the same evaluation budget in every branch. The second period contributes no signal before the first decision.

The primary outcome is the mean of two opportunity losses, expressed in percentage points.

\[
L = \{\max(y,0) - by + \max(z,0) - cz\}/200 .
\]

Lower loss is better. Across all opportunities, including initial rejections, the reduction in loss from allowing withdrawal at the same initial threshold is \((c-b)z/200\). A positive value means that withdrawal avoided more harm than the benefit it forfeited. For comparison, report loss on C alone, constant retention of the parent, constant replacement and the original average rule. Tabulate missed gains after rejection, harm during provisional use, gains lost to withdrawal and harm from continuation separately. Counts are repeated evaluations.

## Inference

Average the 18 slots and six period assignments within each topic. Give equal weight to topics and to the six frozen paths. Report the record, replay, permuted, state and empirical arms at every checkpoint from G0 to G5. The four paired contrasts on graded credit are as follows.

* For each of replay and state, calculate control loss at G5 minus record loss at G5.
* Let acceleration be twice G3 loss minus G1 loss minus G5 loss. For each of replay and state, subtract its acceleration from that of record.

Use the square root of the sum of the sample variances of chain and topic means divided by their respective counts. Report approximate simultaneous 95% intervals using a two-sided t critical value with five degrees of freedom and Bonferroni correction over four contrasts. Also report the range after removing one chain or one topic. Topic count, shared assessment conditions, reuse of the training corpus and the small number of chains limit interpretation. The orderings, slots and pools do not increase the sample size for inference.

Require at least 20 topics overall and at least ten each with a positive and a negative change. An advantage requires both G5 lower bounds above zero. Relative acceleration additionally requires both acceleration lower bounds above zero, positive acceleration in record and a decrease in its loss at every step from G1. Report net value of withdrawal separately. Treat all strict-credit results, removal of duplicate changes, deletion of one proposal and constant controls as sensitivity analyses. A favorable result alone cannot establish prospective gains, adaptation to trial costs or sustained improvement on new trajectories.
