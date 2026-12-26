# Scientist decisions with delayed feedback

This experiment evaluates whether past mistakes help a search agent decide which proposals to retain. The application concerns indexing metadata for protein-related articles. No protein measurements, sequences, experimental procedures or patient records are used.

Start with the [results](results.md), [analysis plan](PROTOCOL.md) and [validation record](validation.md). The previous [uncertainty rule](../feedback-study/results.md) remains a separate study.

## What learns

The [decision rule](../../../src/agent/scientist/evidence_lab/credit.py) has six adjustable coefficients. The gate and audit each have a shared coefficient and two coefficients for whether the candidate selects the same partition as its parent. Both begin with zero adjustment. A candidate has to pass the gate before provisional admission. Failure on the audit restores the saved parent. Acceptance carries the entire new search specification into the next round, including its proposed threshold for future decisions.

For each proposal the evaluator keeps both alternatives for later comparison, even if it initially rejected one. It refits both on the same years preceding the feedback cohort. A false rejection raises the gate score for future proposals. A false rollback raises the audit score. A false acceptance reduces both scores. Uncertain, small effects receive less weight, and ties contribute no adjustment. Each adjustment is bounded to the interval from −0.35 to 0.35. The model cannot lower the standard for admitting its own proposal. An update changes the decision function, leaving model weights and application source unchanged.

The comparison with a frozen rule preserves the model's access to its own earlier trial evidence in both arms. Each learning trajectory shares feedback across four metadata tasks in its own draw. Other draws and the frozen controls cannot contribute to that state. The independent tasks are evaluated after all model calls have been sealed. Evaluating one proposal under several rule versions does not increase the number of independent proposals.

## Private notebook

The existing [desktop setup](../evidence-lab/README.md) supports this rule in new private notebooks. Install the same revision on both sides when using the [SSH bridge](../evidence-lab/bridge.md). Set the following environment variable **before starting the local application**.

```powershell
$env:VENUS_EVIDENCE_GOVERNOR = "learning-v1"
```

Choose a new notebook, run Agent, advance Scientist through its rounds, then ask Researcher to assemble the report. The earlier action and its follow-up are shown separately. Set the variable to `original` or remove it to restore the default for new notebooks. Existing lineages retain their own rule. This setting cannot enable a desktop model in the public service.

The notebook has three rounds and fixed historical examples. A 2019 gate and 2020 audit yield a 2021 follow-up. The second gate also uses 2021, so the follow-up must wait for the third gate in 2023. The final 2025 labels never update that notebook. The separate four-generation study uses twelve disjoint decision years. Neither protocol writes a learned policy to the deployed service.

## Offline verification

Use Python 3.12 or later at the repository root. The following commands use the standard library and the archived receipts. They neither invoke a model nor overwrite results.

```sh
python -B -S -m scripts.evidence_lab.decisions
python -B -S -m scripts.evidence_lab.decisions --transfer
python -B -S -m scripts.evidence_lab.score_decisions
python -B -S -m scripts.evidence_lab.check_decisions
python -B -S -m scripts.evidence_lab.check_transfer
python -B -S -m scripts.evidence_lab.decision_omissions
```

A new collection requires a fresh private directory with compatible metadata, a study plan and signed-in desktop access. The explicit `--collect` switch spends quota. A completed slot is reused. An interrupted reservation blocks further dispatch of that slot because a charge may already have occurred. Never use the original directory for a new study.

## Evidence map

| Files | Interpretation |
|---|---|
| [Primary records](records.csv), [sampling](provenance.json), [new records](transfer/records.csv), [new sampling](transfer/provenance.json) | Article identifiers, derived title features, journal groups, retrieval-time labels, queries, dates, exclusion counts and source digests |
| [Main schedule](dispatch.json), [main lock](locked.json), [main calls](calls/), [test schedule](transfer/dispatch.json), [test lock](transfer/locked.json), [test calls](transfer/calls/) | Assigned calls, program and input hashes, model prompts, replies and usage receipts |
| [Decisions](decisions.csv), [states](states.json) | One row per real development call. Each shared first call records the learning state after the batch. The frozen arm always uses zeros. State index 0 precedes all feedback |
| [Paths](paths.csv), [live contrasts](contrasts.csv) | Scores against the founder on 2025 articles, G0–G4. A positive difference favours learning. The proposal comparison uses each arm's own parent |
| [Decision errors](errors.csv) | Live errors by generation and arm. Each arm includes its shared G1. The reduction column compares each decision with a frozen rule applied to that same candidate and parent |
| [Independent decisions](transfer/decisions.csv), [independent contrasts](transfer/contrasts.csv) | Three learner states applied to each of twelve proposals at five checkpoints. Draw indexes the probe emphasis. Learner indexes the trajectory that supplied the coefficients |
| [Omission analysis](omissions.csv) | Exploratory replay excluding one type of error from the increments. All prior actions, parents, feedback and denominators stay fixed. A positive reduction favours including that signal |
| [Usage](usage.csv), [accounting](accounting.json) | One row per request including failures. G1 is charged once. Empty provider identifiers and prices are unknown |

The omission analysis was devised after seeing interim error counts and before unlocking final outcomes. It diagnoses the effect of individual increments on recorded choices. It cannot reproduce the proposals that a different decision history might have generated.

## Separate two-way challenge

The initial independent comparison had no beneficial proposals. A [supplementary protocol](challenge/PROTOCOL.md) therefore uses new queries, records and calls. It compares each fixed pair in both directions. The [new sample](challenge/records.csv), [provenance](challenge/provenance.json), [call records](challenge/calls/), [lock](challenge/locked.json), [decision table](challenge/decisions.csv), [results](challenge/contrasts.csv) and [additional usage](challenge/usage.csv) are separate. The primary accounting file covers the original 96 requests. The supplementary ledger adds 12.

```sh
python -B -S -m scripts.evidence_lab.challenge
python -B -S -m scripts.evidence_lab.check_challenge
```
