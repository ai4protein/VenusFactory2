# Does historical error attribution affect the next proposed learner?

This experiment changes the evidence available **when a learner is proposed**. It complements the [adaptation experiment](../PROTOCOL.md), which changes the consequences assigned to examples when fitting a learner that has already been proposed. The two comparisons address different stages of the process.

## Matched historical packages

The [prompt constructor](../../../../scripts/evidence_lab/operator_packages.py) takes the ordered historical adaptation examples, the development blocks and twelve retained first-generation parents. It has no input for external scores. The neutral parent remains eligible after a failed first delivery. Each parent is fitted once on the same 5,760 adaptation examples. These examples come from 40 historical groups distinct from the groups used to describe errors.

Use the 15 blocks of development path 1 in their original order. Each contains four groups from each of 2022, 2023, 2024 and 2025, in that year order. Within each block take the first group from each year together, then the second group from each year, and so on. This produces 60 disjoint packages of four groups each. A package contains 576 paired ranking decisions. All 240 development groups appear once. For package number $i$ starting at one, use parent $1+((i-1)\bmod 12)$. Each parent appears in five packages. All three requests in one package use exactly the same fitted parent and cases.

## Consequences of changing the parent

First classify each case under the original ranking rule. A refusal occurs when $x\leq 0$. A trial is continued when $x>0$ and $x+y>0$, and withdrawn otherwise after a trial. For the three original actions, the benefits of switching are

| Original action | Alternative | Benefit in basis points |
| --- | --- | --- |
| Refusal | Try, then apply the original continuation rule | $y+z\,\mathbf{1}(x+y>0)$ |
| Continuation | Withdraw | $-z$ |
| Withdrawal | Continue | $z$ |

Each case belongs to one stratum defined by its original action and whether the fitted parent changed that action. When the parent already switched, negate the benefit to measure the value of undoing that switch. A positive number therefore describes a parent error that could have been corrected by the specified alternative. A negative number describes the cost of moving away from the parent. A zero remains in the denominator. This comparison does not assume that the better action was knowable before the outcome.

## Constructing feature bins

Number cases within a package from zero in year, query, consecutive pool triple and ranker-pair order. For each nonempty stratum of size $N$, report the total count, counts of positive and negative consequences, sum of positive benefits and absolute sum of negative benefits. Let $m=\lfloor N/5\rfloor$. If $m<4$, use the totals alone. Otherwise, construct five bins of $m$ cases each.

1. Order cases by ascending SHA-256 digest of the ASCII string `vf-operator-fork-rows-v1|i|branch|switched|index`. The branch is `reject`, `accept` or `rollback`, the switch flag is 0 or 1, and the index is the original case number within the package. Keep the first $5m$ cases. Remainders still contribute to the stratum totals.
2. Stably sort these cases by $h$, then $x$, then $y$ where visible. Refusal features never use $y$. The previous hash order breaks ties. Split the ordered cases into five consecutive bins.
3. Describe each bin by the minimum and maximum $h$, the lower median $x$ and the lower median $y$ if available. For refusals the last field is null. The outcome bundle contains the positive and negative counts and the two unsigned sums. Ties can be recovered from the bin size and the two counts.

This allocation uses no consequence values. The prompt omits individual cases, raw score vectors and previous proposal transcripts that could expose the original assignments.

## Three matched requests

| Condition | Relationship between features and outcomes |
| --- | --- |
| Paired | Attach each outcome bundle to its own bin. |
| Mixed | Leave the feature rows fixed. Within the stratum, sort the five source bin indices by ascending SHA-256 digest of `vf-operator-fork-labels-v1|i|branch|switched|bin` encoded in ASCII, using zero-based bin indices. Assign the five whole bundles in that order to the original rows. |
| Pooled | Leave outcomes null on the feature rows. Supply the same five bundles separately in ascending numeric lexicographic order, retaining duplicates. Their position carries no bin label. |

All conditions retain the same parent, instructions, cases, feature summaries, stratum totals and multiset of consequence bundles. The mixed assignment can leave individual bins unchanged or exchange identical bundles. No assignment is redrawn on the basis of its consequences. Small strata are identical across conditions. An empty or weak contrast remains part of the assigned comparison.

The prompt text contains no condition name, package identifier, path identifier, generation number or external result. Unassigned values are necessarily visible in the pooled format. Paired and mixed prompts have the same character count. Actual token usage and the cost of the pooled representation must be measured separately.

## Interpretation

The design calls for 180 isolated requests, one per package and condition. Request scheduling is separate from the deterministic construction of evidence. Only the proposed learner may change. Hold the adaptation and assessment procedures fixed across the three proposals. Score every delivered proposal before promotion screening. Preserve failed deliveries and use the corresponding parent as the fallback. No response from one condition enters another request or becomes a parent for a subsequent package.

A favorable paired-versus-mixed difference measures the value of correct correspondence relative to reassigned evidence. A favorable paired-versus-pooled difference also supports a benefit over the same information without explicit assignments. Comparing delivered survivors alone would conflate proposal quality with the selection process. A difference that arises only after screening cannot establish better generation.

The historical package is the matched unit. The five packages sharing each parent can have related effects, and all proposals face the same external document groups. The 576 decisions within a package and the three responses are not independent replications. Inference should retain package pairing and account for shared parents and evaluation groups. This single-step design cannot establish that learning accelerates across generations.
