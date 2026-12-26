# Scientist decision memory

Can a policy improve its next decision by remembering which earlier rule made a mistake? Across five rounds, Scientist proposes changes to a literature ranking and to the rule that judges future changes. Two sources of external judgments separate the quality of the retained ranking from the costs of deciding when to switch.

[Main findings](results.md) · [Independent withdrawal study](../withdrawal-study/results.md) · [Reproduction and checks](validation.md) · [Prior work](positioning.md) · [Implications for the paper](claims.md)

## Offline reproduction

From this revision of the repository or the extracted review archive, use Python 3.12 and the standard library. The verifier reads stored responses. No model, credentials, network, browser, installed package or deployment is required.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.replay_memory --workers 3
```

The checks cover the two dispatch schedules, prompt reconstruction, validation and parsing of returned programs, all decisions and checkpoints, repeated use of the shared first proposals, numerical scoring, identical-parent comparisons and two-period loss. The [verifier](../../../scripts/evidence_lab/replay_memory.py) checks file identity before and after replay. Run single checks by replacing `replay_memory --workers 3` with a module below.

| Purpose | Module | Inputs and output |
|---|---|---|
| Development and expert transfer | `evaluate_memory` | [Protocol](PROTOCOL.md), [numeric training](development.json), [external rankings](transfer.json), [decisions](decisions.json), [results](results.json) |
| Independent reconstruction of the main study | `check_memory` | [Dispatch](dispatch.json), [receipts](calls/), [seal](locked.json) and numerical tables |
| Two new requests from each recorded parent | `memory_forks`, `check_memory_forks` | [Plan](forks.md), [receipts](forks/calls/), [one-step transitions](forks/decisions.json), [estimates](forks/results.json) |
| Admission of historical rule proposals | `memory_challenge` | [Design](challenge.md), [18 historical slots](../attribution-study/decisions.json), [scores](challenge.json) |
| Exposure, error types and opportunity losses | `memory_diagnostics` | [Components](diagnostics.json) |
| Restricted family of sign-based rules | `memory_capacity` | [Interpretation](capacity.md), [diagnostics](capacity.json) |
| Loss during and after a trial | `withdrawal`, `check_withdrawal` | [Independent topics](../withdrawal-study/PROTOCOL.md), [aggregate inputs](../withdrawal-study/panel.json), [scores](../withdrawal-study/results.json) |
| Historical threshold calibration | `withdrawal_gate` | [Secondary design](../withdrawal-study/gate.md), [fit and transfer](../withdrawal-study/gate.json) |

To reproduce the review figures with Matplotlib installed, run the following in a separate output folder.

```sh
python -B -m scripts.evidence_lab.plot_memory ../memory-figures
```

## Source-level checks

The preceding replay starts from published numerical inputs. Source reconstruction additionally requires locally cached metadata and the prior article inventories. The [historical source](../attribution-study/sources.md), [eligibility rules](exclusions.md), [RELISH data](sources.md) and [TREC data](../withdrawal-study/sources.md) describe them. Keep third-party text, local caches and individual TREC judgments out of version control. Historical inputs include 673 BioASQ questions, all used only for development here. Regenerate on a separate checkout with access to the original archives. For the path layout used during collection, run the following from the research repository.

```sh
python -B -S -m scripts.evidence_lab.relish_exclusions ../memory-validation --rebuild ..
python -B -S -m scripts.evidence_lab.check_memory_source ../screening-validation/elicit ../memory-validation
python -B -S -m scripts.evidence_lab.run_withdrawal ../memory-validation/trec05 .. --write
python -B -S -m scripts.evidence_lab.check_withdrawal --raw ../memory-validation/trec05/numeric.json
```

When the TREC numerical rank file is absent, `--write` creates the local file and checks the published table against the reconstruction. It never overwrites different results. Bibliographic metadata may have changed since acquisition. A changed digest requires investigation.

## Provenance

The primary protocol, data flow, proposal language, controls and endpoint code were frozen in [1ed33e2](https://github.com/ai4protein/VenusFactory2/commit/1ed33e2a0e81d78e4fa9d09f09062dad784d2dc4). The [matched continuation plan](https://github.com/ai4protein/VenusFactory2/commit/3be7bf4d5132a93fd0694cd7d1e06132b7653981) followed during development. The [trial and withdrawal design](https://github.com/ai4protein/VenusFactory2/commit/ec7bf115356f678411ca83a6d624f36aa3d9ab2e) and [secondary threshold fit](https://github.com/ai4protein/VenusFactory2/commit/873243ef3d71d3d592ee07f4800ade6b7659a001) preceded computation of the new external outcomes. The threshold fit was motivated by an observed lack of early rejections. No external preregistration or independent timestamp service was used.

Each attempt has a separate receipt. The experiment requested `gpt-6.3-astra` with `ultra` reasoning effort through local Codex. The CLI reported usage. A request setting is evidence of the requested model, not attestation of the served weights. The analysis is confined to the offline Scientist research package. It changes no production provider, access policy or default admission decision.
