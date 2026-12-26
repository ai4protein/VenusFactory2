# Scientist feedback and rollback

This directory contains a four-generation experiment on publication metadata. Start with the [diagnosis of the previous G3 decline](diagnosis.md), [analysis plan](PROTOCOL.md) and [new results](results.md). These are retrospective catalog tasks concerning protein-related publications. No sequence, structure, experimental intervention or clinical outcome was predicted.

## Decisions in the private notebook

The original three-generation notebook remains available. Its production settings do not change. In a private instance with desktop evidence enabled, start the server with `VENUS_EVIDENCE_GOVERNOR=adaptive-v1` to apply adaptive decisions to **new** notebook lineages. For example, in PowerShell, run the following command.

```powershell
$env:PYTHONPATH = "$PWD/src"
$env:WEBUI_V2_MODE = "local"
$env:VENUS_EVIDENCE_GOVERNOR = "adaptive-v1"
python -B -m agent.scientist.evidence_lab review_indexing --out ./private-adaptive
```

This example spends desktop inference quota. Follow the [private notebook](../evidence-lab/README.md) and [SSH instructions](../evidence-lab/bridge.md) for a workstation connected to Linux. Install the same revision at both ends. Old lineages preserve the original rule, including when opened after the environment setting changes. To revert the default for new work, remove the setting or set it to `original`. No public user can select a private model through this control.

Each proposal changes a bounded search procedure. The model can propose a new acceptance threshold for subsequent rounds. The evaluator enforces the current standard independently of the proposed value. It estimates how often positive gate effects disappeared on later articles. Each positive gate contributes one observation, with one initial success and one failure. The update does not use the candidate's own audit. The resulting risk determines the minimum gain in units of the paired standard error. The [implementation](../../../src/agent/scientist/evidence_lab/feedback.py) and [private notebook adapter](../../../src/agent/scientist/evidence_lab/adaptive.py) share the risk estimate and decision boundaries.

- **Reject** keeps the current procedure if the initial gain is absent or too uncertain.
- **Roll back** restores the exact parent after a provisional change if the following year loses the gain, if one journal can account for the gain or if the gain fails the audit margin.
- **Accept** passes the updated search procedure and its threshold to the next round.

Rollback here means restoring a private provisional procedure before the next round. A later observation of deterioration in an already completed lineage does not rewrite it. The **Review decision offline** button evaluates one original step against its historical parent without a model call, quota charge or new deployment. Changing the second decision in a replay cannot tell us which third proposal the model would then have generated. The browser labels historical and retrospective actions separately.

## Replay without a provider

Use Python 3.12 or later from the repository root. No model account or third-party Python packages are required by these commands.

```sh
python -B -m scripts.evidence_lab.run_feedback
python -B -m scripts.evidence_lab.analyze_feedback
python -B -m scripts.evidence_lab.independent_feedback
python -B -m scripts.evidence_lab.decision_sensitivity
```

The first command checks the assigned requests, reconstructs all decisions and verifies the frozen receipt hashes. The second verifies the result tables. The third uses independent code with rational arithmetic to audit seven metrics per proposal and the decision labels. The fourth checks two exploratory analyses specified after the initial decisions were observed. It holds the estimated nonreplication probability at its initial value on the recorded proposals, and separately compares proposals among pairs with two valid responses. Neither analysis replays the decisions of an alternative agent after a different update.

The following read-only commands verify the original G3 analysis, the new proposal decomposition, the [exploratory follow-up](original/PROTOCOL.md) and the second sample of articles. Run from the repository root.

```sh
python -B -m scripts.evidence_lab.decompose_g3
python -B -m scripts.evidence_lab.proposal_shift
python -B -m scripts.evidence_lab.followup
python -B -m scripts.evidence_lab.independent_feedback --original
```

The [original rule](original/) was evaluated on a separate set of 28 calls after completion of the first 56. Its [usage](original/usage.csv), [decisions](original/decisions.csv), [trajectory contrasts](original/contrasts.csv) and [reserve sample](reserve/provenance.json) have separate records. Compare the [adaptive paths](reserve/adaptive_contrasts.csv) and [original paths](reserve/original_contrasts.csv) on the same 300 additional articles. The [earlier study](../evidence-lab/study.md) remains separate.

## Evidence map

| File | Contents |
|---|---|
| [records.csv](records.csv), [provenance.json](provenance.json) | Frozen article features, catalog flags, source queries, prior-corpus identities and hashes |
| [Initial eligibility](collection-coverage-initial.json), [alternate phrases](collection-coverage-alternatives.json) | Eligibility after removing older samples. Other coverage files and the aborted collection document exclusions and network failures |
| [dispatch.json](dispatch.json), [locked.json](locked.json), [calls](calls/) | Model profile, planned slots, source hashes, original requests, structured model text, counters, transport information and final receipt hashes |
| [usage.csv](usage.csv), [accounting.json](accounting.json) | Per-request usage and aggregate subtotals. G1 requests are shared and billed only once |
| [decisions.csv](decisions.csv) | One row per actual proposal with both checks, margins, action, reason, next-year effect, 2025 effect and active gain |
| [paths.csv](paths.csv), [contrasts.csv](contrasts.csv) | One row per arm and checkpoint, plus paired differences for the combined sample, endpoints and model draws |
| [actions.csv](actions.csv), [action contrasts](action_contrasts.csv) | Conditional decision counts, beneficial and harmful alternatives, avoidable loss and comparisons with fixed choices |
| [Static probability](static_comparison.csv), [decision reasons](reasons.csv), [valid pairs](valid_pairs.csv) | Exploratory diagnostics of the governor and proposal process |
| [Validation](validation.md) | Software checks, failures, evidence boundaries and reproducibility |

## Running a separate experiment

Use a new private directory containing a compatible `records.csv`, `provenance.json` and `PROTOCOL.md`. The default replay commands do not spend quota. Explicit collection uses the signed-in desktop runtime. With the same model profile and schedule, a fresh run reserves 56 requests. Running on the same articles is a repeat and cannot count as fresh validation.

```sh
python -B -m scripts.evidence_lab.run_feedback --directory /path/to/private-study --collect --workers 2
python -B -m scripts.evidence_lab.analyze_feedback --directory /path/to/private-study --write
python -B -m scripts.evidence_lab.independent_feedback --directory /path/to/private-study
```

Keep the working directory private. The collection command will reuse completed slots and refuse to resubmit an interrupted reservation with a pending file. Review such cases before attempting recovery because usage may already have been incurred. A failed or repeated proposal consumes its slot. There is no retry with a different model. The chronological analysis scores the common final year after all paths have been locked. No claim of a provider-signed timestamp or prospective registration is made.
