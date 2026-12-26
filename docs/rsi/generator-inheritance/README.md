# Learning to retain a search procedure

This follow-up asks whether decisions improve when historical costs are assigned to the rule in use at the time. Scientist can inherit a generator that defines five alternatives and chooses among them with prior data. The generator can be rejected, withdrawn or admitted. A later round can recalibrate an inherited generator without spending another proposal on it.

Read the [protocol](PROTOCOL.md), [transfer results](results.md), [scope of inference](claims.md) and [validation record](validation.md). The [preceding study](../trial-learning/README.md) retained individual rules and provides a separate proposal bank.

## Reproduction from numerical tables

Use the repository root and Python 3.12 or a later compatible version. This command uses no third-party packages, model requests, network access or production services.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.replay_inheritance --workers 3
```

The following commands can be run separately.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.run_inheritance
python -E -X utf8 -B -S -m scripts.evidence_lab.check_inheritance_ledger
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_inheritance
python -E -X utf8 -B -S -m scripts.evidence_lab.check_inheritance_transfer
```

The [frozen input record](analysis.json) includes digests of the protocol, historical sources, source filters, eligibility counts, generator and scoring implementation. The [dispatch record](dispatch.json) defines the exact randomization salts through the generating code, the ordered groups, request profile and slots. [Calls](calls) and [decisions](decisions.json) document the temporal sequence, failures and usage. [locked.json](locked.json) binds every response and dispatch input. [evaluation.json](evaluation.json) covers the response seal, the preceding substitution bank, [numerical inputs](panel.json) and [outputs](results.json). Text digests use LF line endings. Local timestamps and digests are evidence of internal consistency, without independent registration or provider attestations.

## What scoring requires

For each retained generator, select a rule using one calibration group and evaluate the result on the paired group. Reverse the direction, then average. In `results.json`, the four `tables` entries contain chain and arm keys, each with six arrays in G0 to G5 order. Within an array, position j corresponds to groups 2j+1 and 2j+2, with j starting at zero. Primary, direct and unadapted are losses. Adaptation equals seed loss minus calibrated loss. Values are in percentage points. The empirical learner starts anew on the calibration group, including at G0.

## Reconstructing numerical inputs

Follow the [previous source description](../trial-learning/sources.md) and the earlier study's [cache requirements](../trial-learning/README.md). The sibling folder `../replication-validation` holds the new two search pages, cohort selection and 600 bibliographies. It must be separate from `../trial-validation`. No article titles or citation links are distributed. With both original snapshots in place, run

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.check_replication_source ../replication-validation
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_inheritance --verify-source ../replication-validation
```

The original metadata were obtained with `python -B -S -m scripts.evidence_lab.fetch_replication_titles --fetch ../replication-validation`. A new acquisition can return a different snapshot. Confirm the recorded hashes before using the results. The 2024 search and every 2025 search hit and bibliography are checked for overlapping records and normalized titles. Same-topic articles and contributions by the same researchers may still occur in both years.
