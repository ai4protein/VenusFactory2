# Does one observation change the next choice?

The [revision study](../adaptive-audit/ANALYSIS.md) tests whether later programs use delayed evidence more effectively. The [transfer study](../reference-linkage/ANALYSIS.md) reuses those programs on citation contexts. The [error tables](../adaptive-audit/ERROR_TRANSITIONS.md) measure how often a revised decision repairs an earlier error or creates a new one. Here we isolate a different question. **With the same previous choices and the same immediate evidence, does the most recent delayed observation change the next choice, and does the change help?**

This is a supplementary diagnostic. Work on it began during writing, after inspecting completion and usage counts, before accessing new program contents, evaluation decisions or held scores. It adds no primary comparison, threshold, model request or selection step. Its protocol and implementation precede the evaluation. Its choices must be committed before either evaluation panel is opened. The two tasks have the same writers.

## Histories and decisions

Include all 12 writing blocks and all three feedback histories. Use the first four delayed observations to evaluate choices at turns two through five. There is no choice after turn five. Keep the original denominator, including the turns on which no alternative is eligible. Report distinct earlier offers, true availability and the number of decisions, without treating alternatives, variants or reused histories as independent observations.

1. **Common history.** For every block, use the shared G1 controller to generate a five-turn history on the scheduled comparisons. Retain each question chosen by that controller, its immediate evidence, its action and the delayed observation. At each of the four later turns ask how the initial and G1 through G5 controllers would respond to this same prefix and the same current audit. Recompute memory from the prefix with the controller under assessment. No hypothetical action enters the next prefix. At G1, the action with complete information must equal the recorded one. Later scores need not equal the main comparison because the recorded history remains fixed.
2. **Succession.** On the actual path for each writing history, use the incumbent with authority at that turn. A newly installed program can act from the following turn. When a controller replaces its predecessor, apply its credit function to the recorded prefix, including prior decisions by other controllers. With complete information, both the memory and the action must equal the verified trace. A hypothetical change affects only the immediate choice. It never changes later authority, menus or audits in this calculation.

A missing or invalid draft consumes its original opportunity. Use the last valid draft for isolated comparisons. Keep a missing offer unavailable in succession. Use all six cyclic positions for the scheduled citation comparisons and one for each actual succession decision. Use the recorded order for the subject-heading study.

## Five views of one prefix

Keep the controller, agenda, selected audit, current features and previous decisions fixed. Observe the exact same number of questions in every view. For the most recent delayed observation, compare these versions of the memory update.

| View | Operation |
|---|---|
| full | Use the observed ranks for every past update. |
| tied | For this update give every available alternative the incumbent's observed reciprocal rank. Preserve the previous action, eligibility and pre-decision variables. The signed margins, signs and error flags become zero. |
| unflagged | Set only the explicit error indicator `e` to zero for both alternatives. Retain the measured margins and signs. This tests use of the flag as a feature. The other variables can encode the same information. |
| skip | Use the state just before the latest update. This also removes any decay or other response to that turn. |
| empty | Set both memory coordinates to zero. This removes all information carried by the state, not just the latest observation. |

The primary descriptive difference for this diagnostic is **full minus tied** in next-choice mean reciprocal rank. The other three differences distinguish the explicit flag, the entire update and the accumulated state. No classification of the previous decision is supplied to a new program. Integer arithmetic and ties retain the [original convention](../adaptive-audit/CONTROL.md).

## Error and benefit

Classify the previous decision twice, once from the delayed observation and once from held outcomes. A keep can miss a better offer, a better predecessor or both. An installation or restoration can score below retention. A change that matches or beats retention but loses to another alternative is a separate error. A tie for the highest score counts as best. Use the eight [original categories](../adaptive-audit/ERROR_TRANSITIONS.md). For the active paths also give the number of eligible changes of each type. A binary mismatch of the two error labels and disagreement over error type are different events.

For the next choice, record the action taken with and without the information, an indicator of a changed action, strict gains, strict losses, changed actions with equal value and the signed utility difference. Also report corrections from below best to best and newly introduced errors in the opposite direction. Separate the denominators. A different action can still have equal value. A correction cannot be attributed to a delayed error signal if the full and tied actions coincide. For a change from G1 to G5 use only the common histories and show both full and tied scores. The same absolute score can reflect different reliance on feedback.

## Weighting and scope

For each of the 147 subject-heading journals, evaluate a method on its twelve final questions. For each of the ten and eight citation support histories, evaluate the method on all twenty or sixteen reserved journals of its own topic and take the mean across journals. Each journal receives the same weight regardless of the number of questions. Classify citation errors by this topic mean, as for the [actual transfer decisions](../reference-linkage/EVALUATION.md). Within a task or topic give each writing block, history position, turn and support history equal weight. Keep the two citation topics separate and give them equal weight for a combined score. Report counts within each topic. Never pool the two retrieval tasks or treat topic scores as extra writers. Condition-specific rates with no applicable event are undefined. Do not compare unpaired conditional rates as estimates of a causal effect.

Report the signed differences by writer and by turn, including zeros. For each overall comparison, give the range of means after omitting one writer at a time. This is a sensitivity summary with no significance interpretation. Do not infer sustained improvement from the number of favorable cases. The diagnostic measures local effects of numerical inputs to fixed programs on observed histories. It cannot estimate what a new writer would have proposed, identify a causal effect of generation number, demonstrate that a particular biological claim is true or show that feedback would improve an entire project.
