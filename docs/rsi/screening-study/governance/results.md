# Testing a rule on its own proposed replacement

## Finding

The initial rule required both checks to show a gain. The six initial proposals lowered the first threshold to its minimum of −10,000 basis points. The next 36 kept it there. In both external samples this eliminated rejection at the first check. The remaining audit could still reverse a change. The change did little to reduce average losses in 2017 and was associated with larger losses in 2018. We found no sustained improvement.

[Protocol](PROTOCOL.md) · [Decision paths](decisions.json) · [Transfer results](results.json) · [External sources](../external/sources.md) · [Threshold analysis](threshold.json)

## What was tested

The original [screening study](../results.md) carried proposed admission rules forward, even after rejecting the corresponding ranking. Here the incumbent decided whether to accept its own replacement. For each round, the two inputs were reductions in regret on two separate blocks of development families. Each rule judged the same 45 ranking changes. The training examples came from the original development sample. The blocks were disjoint within this follow-up. No SYNERGY+ test family supplied feedback.

We compared six paired chains. The first proposal in each chain preceded exposure to any history. Subsequent proposals saw either previous error costs and decisions or only the current rule. Direct adoption takes the latest proposal on the recorded history path regardless of its admission decision. It estimates a single alternative action, conditional on the earlier decisions.

The [two external cohorts](../external/cohorts.json) use published rankings, with the direction of the change fixed in the [external protocol](../external/PROTOCOL.md). They contain 15 eligible topics in 15 families for 2017 and 21 topics in 18 families for 2018. The years share two families. The original rankings and their published aggregate performance were already available. We compare years separately. We have no basis to claim they are independent replications.

## Results

Mean regret is the loss in recall relative to choosing the better of the two rankings for a third family, in percentage points. Lower values are better. Every ordered triple of distinct families contributes equally. Repeated decisions over the same families do not increase the number of independent observations.

| Year and strategy | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| 2017, history | 6.875 | 6.909 | 6.858 | 6.869 | 6.855 |
| 2017, current rule only | 6.875 | 6.909 | 6.909 | 6.879 | 6.875 |
| 2017, direct adoption | 6.875 | 6.909 | 6.835 | 6.873 | 6.849 |
| 2018, history | 1.111 | 1.468 | 1.924 | 1.951 | 1.924 |
| 2018, current rule only | 1.111 | 1.468 | 1.468 | 1.480 | 1.480 |
| 2018, direct adoption | 1.111 | 1.468 | 1.934 | 1.941 | 2.073 |

The fixed rule averaging both gains scored 6.864 and 1.486 in the two years. Unconditional retention scored 6.663 and 1.111. Unconditional replacement scored 5.729 and 3.311. The first study's G4 rules, before introducing self-assessment, scored 6.873 and 1.222 on the same [directed comparisons](../external/directed.json). The follow-up changed the decision architecture and proposal context together, so this last comparison cannot isolate a single cause.

| G4 regret reduction with history, pp | 2017 | 2018 |
|---|---:|---:|
| Against initial | +0.020 [−7.801, 7.840] | −0.813 [−2.842, 1.215] |
| Against current rule only | +0.019 [−0.425, 0.463] | −0.444 [−2.531, 1.642] |
| Against direct adoption | −0.006 [−0.130, 0.118] | +0.148 [−0.743, 1.039] |

Brackets give approximate simultaneous intervals for the six contrasts. Positive values favour the history arm. In 2018, removing any single family still left the history arm worse than G0 by 0.446 to 0.917 points and worse than the current-rule control by 0.195 to 0.803 points. The large intervals preclude a population-level claim of harm. The apparent acceleration in 2018 (+0.813 points) arises because the two early rounds lost performance and the late pair had zero net gain. The trajectory does not show sustained improvement.

## Which changes mattered?

The 42 calls yielded 18 distinct parameter sets. Before receiving any error history, all six chains proposed the same first rule. It set the first threshold to −10,000 basis points, the audit threshold to zero, equal weights on the two gains and a disagreement penalty of 10%. The six G4 history paths ended with five distinct rules. The rule could still reject a loss of 100 percentage points, but no observed first-stage loss reached that threshold. Across the 48 linked development decisions, 28 changes were accepted, 20 reversed and none rejected at the first check. A common first proposal contributes once to each of its two paths.

In 2017 the change in ranking helped six families, hurt six and tied on three. In 2018 it helped one, hurt six and tied on eleven. The original rule required positive evidence from two distinct families. It could never accept a change with only one improving family. In 2018 the history arm at G4 accepted 8,288 of 29,376 ordered evaluations across six paths. The loss from false acceptance alone was 1.038 points. Missed improvements after reversal accounted for another 0.886.

A [post hoc replay](../../../../scripts/evidence_lab/screen_threshold.py) changed one threshold at a time and held the recorded paths fixed.

| Threshold intervention in replay | 2017 regret | 2018 regret |
|---|---:|---:|
| Initial rule | 6.875 | 1.111 |
| Initial rule with only the first threshold lowered | 6.739 | 1.306 |
| G4 history rule with its first threshold restored to zero | 6.873 | 1.295 |
| G4 history rule as recorded | 6.855 | 1.924 |

Restoring the first threshold reduced 2018 regret by 0.629 points but increased 2017 regret by 0.018 points. Changing the threshold alone in the original rule had a different effect. The audit weights, threshold and response to disagreement therefore matter jointly. This retrospective calculation provides no independent validation of a repaired rule.

## Limits

Only two directed ranking changes were evaluated externally. The policy sees recall gains rather than article text. The external comparisons assess whether a decision rule transfers between screening tasks. They do not test biological hypotheses or the quality of a newly generated protein model. The 2018 result suggests checking how often a proposed rule removes an entire decision option and how common favourable changes are in a new task population. Neither check has yet been validated as an effective safeguard.
