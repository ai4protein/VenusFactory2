# Learning from decisions about protein literature

How much does a correspondence between an earlier proposal and its outcome matter? This experiment compares correctly linked outcomes with a deliberate mismatch, access to the current rule alone and an empirical learner. The agent changes the rules governing later upgrades. The same incumbent also judges its replacement.

[Findings](results.md) · [Frozen protocol](PROTOCOL.md) · [Cohort](sources.md) · [Candidate overlap](overlap.md) · [Verification](verification.md)

## What was learned

The [offline Scientist module](../../../src/agent/scientist/evidence_lab/feedback_attribution.py) proposes a first-stage veto, a weight on two trials and nine thresholds conditional on agreement and direction. It can preserve the incumbent, discard a proposal immediately, or reverse it after a second check. Every ranking is evaluated in the background even if its first check fails. The tests measure decisions at equal assessment cost. An early rejection does not save any reading time here.

The same early families are partitioned in six ways. Each path sees two new blocks per generation. The feedback condition replays the **current rule** on all preceding blocks before each request. The error costs it presents may therefore differ from those incurred by the rule acting at the time. The [response records](calls/) give the exact numeric input and the proposed parameters, hypothesis, rationale and falsifier. The study tests whether the policy can improve under this feedback. It does not update the weights of a language model.

## Offline reconstruction

Use the repository root, Python 3.12 or newer, and the commands below. They need only the standard library and make no model calls.

```sh
python -B -S -m scripts.evidence_lab.run_attribution
python -B -S -m scripts.evidence_lab.check_attribution
python -B -S -m scripts.evidence_lab.attribute_upgrades
python -B -S -m scripts.evidence_lab.stress_attribution
```

The first command [replays](../../../scripts/evidence_lab/run_attribution.py) the prompts and state transitions and verifies the primary score. The second uses a [separate implementation](../../../scripts/evidence_lab/check_attribution.py) to reconstruct the design, calls, histories, usage and estimates. The [third](../../../scripts/evidence_lab/attribute_upgrades.py) values the proposed rules on the later panel. The [last](../../../scripts/evidence_lab/stress_attribution.py) checks the shuffled signal, exact reference recovery without rounding and transfer after removing overlapping articles.

For the full study series, including the [prior screening experiments](../screening-study/README.md), run the following command.

```sh
python -B -S -m scripts.evidence_lab.replay_screening --workers 3
```

### Raw source checks

Save the [three pinned source files](sources.md) outside the repository, here under `../screening-validation/elicit`. Neither source code nor a model is downloaded during replay. These additional commands require the source files.

```sh
python -B -S -m scripts.evidence_lab.attribution_corpus --open ../screening-validation/elicit
python -B -S -m scripts.evidence_lab.check_attribution_corpus ../screening-validation/elicit
python -B -S -m scripts.evidence_lab.attribution_overlap --build ../screening-validation/elicit
```

To plot the verified estimates with Matplotlib, use `python -B -m scripts.evidence_lab.plot_attribution ../screening-figures`.

## Evidence index

| Record | Contents |
|---|---|
| [Cohort](cohort.json) | Nine counts per question, family assignments, eligibility and overlap |
| [Dispatch](dispatch.json) | Code digests, fixed comparison directions, partitions and scheduled slots |
| [Lock](locked.json) | Digests of the dispatch file and the 60 individual attempts |
| [Decisions](decisions.json) | Rule state, gate and audit values, decisions and usage by physical request |
| [Primary results](results.json) | All generations, three kinds of error, fixed references, contrasts and uncertainty |
| [Upgrade outcomes](upgrades.json) | Which proposals would have helped, which were retained and which were missed |
| [Filtered cohort](purged.json) | Same later questions, original reference denominators, reduced candidate pools |
| [Sensitivity](sensitivity.json) | Secondary estimates on filtered candidates, control diagnostics and usage totals |

The generation switches in the acquisition driver are for provenance. The collection mode can spend desktop quota on an empty experiment. Published records are sealed against accidental reuse. No optimization result is applied to the production service.
