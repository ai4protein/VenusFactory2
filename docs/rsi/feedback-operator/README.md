# Learning when to revise a literature ranking decision

The [primary experiment](PROTOCOL.md) tests how much a rule gains from matching prior outcomes with their contexts during **adaptation**. The [randomized companion](forks/PROTOCOL.md) changes the same kind of information at **proposal generation**. The two comparisons share the same unseen publication groups. Only the first follows descendants. Both are also assessed on [a second document set](replication/PROTOCOL.md) containing distinct papers cited with evidence codes.

- [Results and limits](results.md) and [complete primary comparisons](tables.md)
- [Randomized proposals](forks/tables.md), [transfer to new publications](replication/tables.md) and [individual upgrade decisions](gate-results.md)
- [Publication and ranker definitions](INVENTORY.md), [sensitivity analyses](SENSITIVITY.md) and [randomized history construction](forks/DESIGN.md)
- [Transfer to upgrade decisions](supervision/PROTOCOL.md) and [paired comparisons](supervision/tables.md)
- [Adjacent gains and removing withdrawal](durability/PROTOCOL.md) and [crossed resampling results](durability/tables.md)
- [Which decisions changed](supervision/activation.md) (exploratory analysis after scoring)
- [Independent review](REVIEW.md) and [validation scope](validation.md)

## Offline replay

Use a checkout that preserves LF line endings, or the offline archive. At the repository root run these commands with Python 3.12 or 3.14. They do not launch a model, install dependencies or require network access.

```sh
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_feedback_operator
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_operator_forks
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_operator_biblio
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_operator_supervision
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_operator_durability
python -E -B -S -X utf8 docs/rsi/feedback-operator/tables.py
python -E -B -S -X utf8 docs/rsi/feedback-operator/forks/tables.py
python -E -B -S -X utf8 docs/rsi/feedback-operator/replication/tables.py
python -E -B -S -X utf8 docs/rsi/feedback-operator/gate.py
python -E -B -S -X utf8 docs/rsi/feedback-operator/supervision/tables.py
python -E -B -S -X utf8 docs/rsi/feedback-operator/durability/tables.py
python -E -B -S -X utf8 docs/rsi/feedback-operator/supervision/activation.py
```

The first command reconstructs the schedules and prompts from the prior citation panels. It checks the receipt for each call, replays the selection decisions, refits the programs on the designated external adaptation data, and computes losses and uncertainty from publication-group credits in [panel.json](panel.json). The second command checks the randomized allocation, rebuilds the prompts, validates the responses and recomputes losses, uncertainty and the swap tests. The third command repeats both evaluations on distinct publications. The next two verify individual upgrade decisions and the paired bootstrap. The remaining commands generate six planned reports and one exploratory diagnostic. Replay checks archived file digests and numerical equality. A digest does not attest to the actual remote model, the time of first exposure or an independent preregistration.

## What to inspect

| Record | Contents |
| --- | --- |
| [slots](slots.json), [calls](calls), [decisions](decisions.json), [lock](locked.json) | Five generations of raw prompts, responses, transport notices, usage fields, retained parameters and alternatives |
| [development](development.json) | Independent checks of the development batches and a chronology of later opportunities after terminal disagreements |
| [inventory](inventory.json), [methods](methods.json), [freeze](frozen.json) | Source counts before external ranking, identifiers of code and inputs, frozen decision records |
| [panel](panel.json), [source check](source_check.json) | Ranked credit counts in the 16 methods' fixed order, and a second implementation of source scoring |
| [losses](losses.json), [components](components.json) | Loss per period in percentage points by method, path, generation and group, and action contributions pooled over paths |
| [summary](summary.json), [evaluation](evaluation.json) | Test split, complete path and group estimates, diagnostics, alternative permutations and file digests |
| Randomized [plan](forks/plan.json), [calls](forks/calls), [proposals](forks/proposals.json), [lock](forks/locked.json) | Common parents, randomized wave order, hashes of all prompts, delivery, usage and returned rules |
| Randomized [methods](forks/methods.json), [freeze](forks/frozen.json), [losses](forks/losses.json), [summary](forks/summary.json), [evaluation](forks/evaluation.json) | Per-packet group loss totals in raw units, the conversion to percentage points by division by 16,000, decision contributions and comparisons |

## Source validation

Reconstructing titles and rechecking all exclusions is a separate operation. The archived group credits suffice for the comparisons above. Source verification requires the exact local metadata snapshots and historical inventories used for title matching, including the original pages. Use Python 3.14 with Unicode 16.0, the directories specified in [the inventory](INVENTORY.md) and their recorded layouts. The argument is the parent directory of the caches.

```sh
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_feedback_operator --verify-source ..
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_operator_biblio --verify-source ..
```

For the second assessment the same parent directory also holds `go-bibliography-validation` and `go-titles-validation`. The public [label audit](replication/labels/README.md) and [title audit](replication/titles/PROTOCOL.md) specify their provenance. The two `public_manifest.json` inventories give the original relative paths for the flattened copies. Restoring those paths does not restore the private data.

The [acquisition protocol](acquisition/PROTOCOL.md) and [request ledger](acquisition/requests.jsonl) describe the bibliographic queries. The [source summary](acquisition/summary.json) contains overlap and coverage counts. No paper text or supervision labels were included in the model prompts. This release omits the title snapshots, individual exclusion lists and external archives. A new retrieval from a live database may differ even for the same identifiers.

## Execution sequence

These records document the study run. They are **not** instructions to rerun paid or metered calls. Default evaluation commands only replay. Collection is confined to the local experimental runner, requests an ephemeral session without shell or multi-agent tools, and cannot install a production policy.

1. The primary collector records hashes and slots before the first request. Each path moves to the next generation only after evaluating the previous one. Each slot has a single exclusive reservation. An ambiguous pending record stops replay.
2. After the fifth generation, the companion runner reconstructs the parent rules, draws an allocation seed and records all prompt digests before starting the randomized waves. Each slot belongs to one arm. Failed deliveries leave the parent in the analysis.
3. The primary evaluator seals the unscored inventory and verifies the complete development ledger. The companion evaluator seals its analysis and subsequently freezes all randomized replies. The transfer evaluator seals the second inventory and binds it to the same replies before opening either assessment. The supervisor and adjacent-gain studies bind their methods to the complete sequence of preceding records before scoring.
4. The source scorer and a second implementation check the external credits. The primary and randomized evaluators use identical splits for prior estimation, adaptation and testing. Every proposed rule is a short integer specification checked by a [bounded parser](../../../src/agent/scientist/evidence_lab/feedback_operator.py). No model-generated code runs.
