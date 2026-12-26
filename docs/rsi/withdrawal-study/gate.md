# Can historical mistakes identify when to decline a trial?

We observed the original development decisions while the continuation requests were still in progress. All six record paths retained the initial trial threshold and the equal weighting of x and y. This motivated a supplementary analysis before scoring the two external collections. The four primary withdrawal contrasts remain unchanged.

## Identification

The original objective depends only on the final choice. Consider a rule with initial threshold zero. Construct a second rule by setting the initial threshold to −10,001 and the six cutoffs for nonpositive x to 10,000. Leave the other parameters unchanged. For every possible signed input between −10,000 and 10,000, both rules make exactly the same final choice. When x is nonpositive, one declines immediately while the other waits for y and reverses. No z can distinguish their original losses. The trial objective distinguishes these actions whenever the provisional gain is nonzero.

## Historical calibration

Use each record path on its own. Preserve the proposed and executed policy and its original history. At each checkpoint G1 through G5, fit a separate initial threshold to that path's observed development checks for rule replacements through the checkpoint. Include accepted and declined proposals. Keep a missing observation in the ledger and omit it from fitting. A rule has access to its completed round, including delayed outcomes, before facing the external cases. This is an additional numerical fit with retrospective access to the current round. It is a diagnostic of available information, not an equal-budget model arm or a counterfactual training path.

Fix the checkpoint's weighting and second-stage thresholds. Minimize the two-period opportunity loss over the initial threshold. All distinct choices on this history are represented by the smallest allowed value and the distinct observed x values. In a tie select the smallest threshold, which permits the most trials. G0 has no training examples and retains the initial threshold.

## Transfer

For every topic, path and generation, replay the same rule comparisons under three initial thresholds. Use the recorded threshold, zero, and the value learned from that path. Keep all other parameters fixed. Report both-period loss, terminal loss, frequency of trials, trial harms avoided, missed gains and lost gains from withdrawal. Measure net benefit against the original and zero thresholds separately. Give deletion ranges for individual topics and paths at G5. A change in loss cannot establish improved generation of proposals or a causal effect of training the original model with trial costs.

[Implementation](../../../scripts/evidence_lab/withdrawal_gate.py) · [Results](gate.json)
