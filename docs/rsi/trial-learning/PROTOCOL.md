# Can historical errors improve the decision to try a new rule?

## Question

At the end of each round, Scientist can replace its own admission rule. The previous [development study](../decision-memory/validation.md) found no instances of early rejection. Its loss priced only the terminal choice. Here an initial refusal and a later withdrawal have different consequences. Trying a worse rule incurs a loss before the agent can withdraw it. Declining a better rule can forfeit gains in both periods.

The unit of learning is a rule for bibliographic comparisons. The model proposes a generator of such rules. The same rule evaluates changes to a paper ranking and proposed replacements of the rule itself. No policy operates on live users. A trial is an offline decision scored with disjoint observations. We assess adaptation of this bounded search procedure. Model weights and execution code are frozen.

## Historical development

Reuse the BioASQ and RELISH numeric tables from the [previous study](../decision-memory/README.md). Both are development sources here. Keep the historical reference of word coverage and the other 15 fixed rankers. Keep the 60 BioASQ families used to choose the reference out of training.

For each of six paths order the remaining 510 BioASQ and 151 RELISH families separately by SHA-256 of `vf-memory|staged-{source}-{chain}|{family}`, with sources `historical` and `expert`. Take 165 and 45 consecutive triples respectively, assigning each source's triples cyclically to 15 blocks. Each block contains 11 BioASQ and three RELISH triples. Compare the 15 alternatives to the reference in all six permutations of each triple. This gives 1,260 repeated decisions per block. Top-ten recovery uses unique references for BioASQ and half credit for partial relevance on RELISH. The two types of historical credit correspond to different retrieval tasks.

Each round uses three new blocks. The active rule judges whether to replace itself. For each block the signal is its mean two-period loss minus the proposed rule's loss on the same ranking comparisons, rounded once to integer basis points, ties to even. Block A informs provisional use in B. The audit after B informs continued use in C. The retained rule begins the next round. Both versions are evaluated on all three blocks even after rejection, so the counterfactual on the same fixed comparisons is available after the round. The other version does not influence the active decision during a period.

## Decision and search

For a proposed change with signals x, y and z in signed basis points, use it in B if x exceeds the gate. Denote this choice by b. After observing y, continue in C only if b is one and the weighted mean of x and y exceeds the cutoff for their sign combination. Denote this choice by c. The contribution of x to this mean is the carry percentage. The nine cells have signs --, -0, -+, 0-, 00, 0+, +-, +0 and ++. The terminal observation z cannot affect either choice.

The primary loss, in percentage points, is

\[
L = [\max(0,y)-by+\max(0,z)-cz]/200 .
\]

All learning arms start at G0 with gate zero, carry 50 and zero cutoffs. Each request returns a generator with an integer seed rule, an eleven-component direction and a window of one to four prior rounds. Generate five candidates by adding multiples 0, −1, +1, −2 and +2 of the direction to the seed. Clip thresholds to [−10,001, 10,000] and carry to [0, 100]. Repeated candidates consume a slot. Select the first minimum of mean loss on all historical ranking blocks in the requested window. Without prior observations use the seed. The model controls which directions and time windows it proposes. This numerical search is common to all three model arms and always uses true prior outcomes. A rejected generator still counts and can enter the error record. Only an admitted rule changes future admission decisions.

## Information and budgets

* **Record** supplies costs assigned to the rule that made each decision, grouped by sign, and the proposed generators, selected steps and outcomes of previous substitutions. Costs distinguish missed B gains, missed C gains after rejection, provisional harms, harmful continuations and foregone C gains after withdrawal.
* **Shuffled** rotates paired B and C signals relative to A across challengers in each orientation. It separately rotates paired B and C signals across valid substitution events. A single earlier event is unchanged. The shift is a nonzero SHA-256-derived offset when two or more cases exist. Recompute actions and costs under the historical incumbents. The pairing of B and C is preserved. All actual training decisions and numerical search still use real signals.
* **State** receives the incumbent and no explicit history. Both the incumbent and the common numerical optimizer carry information from prior observations. This comparison concerns the additional model-visible error record.
* **Empirical** uses no model. Fit the initial gate by exact minimization of historical two-period loss under two terminal rules, the equal-weight mean and a sign table that favors continuation when historical mean z is positive. Tied or unseen cells of the latter use the mean rule. The resulting proposal faces the same admission process. It can search more thresholds than the model.
* **Zero** always uses G0. **Keep** always retains the parent. **Trial all** uses the challenger in both periods. All see the same external cases and reading depth. They are fixed references.

Use five rounds with one shared first request per chain. Rotate subsequent arm order by round and chain. This gives 78 physical attempts, 90 linked model decisions and 30 empirical decisions. Use the local Codex CLI requesting gpt-6.3-astra at ultra effort, shell and multi-agent tools disabled, one attempt per slot, 360 seconds and at most 8,000 response characters. Charge a failed response and keep its parent. Stop on an entirely failed round. No replacing failed calls or restarting ambiguous reservations. Token totals are measured rather than matched. Equal model budgets mean equal request opportunities, five candidate slots per valid request, equal development cases and ten reading positions. The window size changes calibration workload.

## External evaluation

Use the bibliographies of 2025 open-access reviews in Europe PMC with protein or proteins in the title. Freeze the query, 600 selected reviews, publication exclusion procedure, inventory and scoring rules before scoring the external set. Inspect metadata coverage and availability only. The [source description](sources.md) covers exclusions, normalized titles and assignment. Do not score until all development receipts are sealed. This is a local commitment using published records. It is neither an independent prospective registration nor a new expert annotation exercise.

Each disjoint group contains six reviews with at least 30 retained references each. Assign the combined set of references to nine pools by identifier hash. With each review title as the query, the top-ten score is the fraction of retrieved articles that appeared in its own reference list. Other documents have zero citation credit. This says nothing about their scientific relevance. Review authors are not necessarily independent, topic similarity may remain, and the passages that motivated citations are unknown.

For **direct decisions**, three adjacent pools form each of three periods. Within each period use all six orders of its three pools and all 15 ranking alternatives. Compute two-period loss for each rule on each comparison. For **decisions about replacing a rule**, build the evaluation bank for each chain from the other five chains' complete 65 physical requests, one shared G1 and 12 later proposals per chain. Include rejected and withdrawn proposals, repeated changes, and failed requests as no change. Each entry supplies the parent and the single selected proposal before admission. This bank is identical for all methods and checkpoints within the evaluated chain. The alternatives are generated on development data. They are not selected for performance on the external set.

Within each period average the 90 direct losses under each of the two rules. Round the difference between their mean losses to integer basis points once. Use all six permutations of these three period gains to judge that proposed rule change. Evaluate G0 through G5 without updating from the new judgments. For both endpoints average within each review, then across the six reviews in a group. Interpret the external test as transfer to new citations and a common set of cross-path changes. These changes come from the same generator population, so this test does not establish transfer to a different model family.

## Primary comparisons and decision criteria

Require at least 30 eligible groups. For each held-out path require at least ten groups with a helpful substitution and ten with a harmful substitution. Retain groups with zero gains. Report the number of initially rejected, provisionally used, withdrawn and continued cases, their opportunity costs, and the mean benefit of permitting withdrawal relative to continuing every provisional trial, (c−b)z/200.

Use eight paired effects, in percentage points. Positive signs favor record.

1. G5 reduction in rule substitution loss relative to shuffled, state, empirical and zero, four contrasts.
2. G5 reduction in rule substitution loss relative to the shared G1.
3. Difference in acceleration relative to state and to shuffled. For each arm subtract early gain from late gain, giving twice G3 loss minus G1 and G5 losses.
4. G5 reduction in direct ranking decision loss relative to zero.

Use approximate simultaneous 95% intervals with the sum of sample variances of chain and group means divided by their respective counts. Use t with five degrees of freedom and Bonferroni adjustment across eight contrasts. Report deletion ranges for a single path or group. Shared developmental history and overlapping proposal banks limit generalization. The repeated readings, permutations, reviewed documents and comparisons are not independent replicates.

Require positive adjusted lower limits against state and shuffled to support added value of explicit paired feedback. For sustained improvement also require superiority to G1, empirical and zero, lower mean loss at each step after G1 and independent replication. To support increasing ability to improve, additionally require positive own acceleration and both relative acceleration lower limits above zero. Report direct gains separately and require a positive direct lower bound for an improvement in ranking decisions. No isolated endpoint overrides these criteria. This study measures literature decisions and cannot establish experimental or clinical benefit.
