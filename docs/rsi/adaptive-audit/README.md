# Can a literature agent learn from its own revision errors?

A model revises a small program for retrieving a title from indexed subject headings. The program ranks candidates, chooses a question to check, decides whether to accept a proposed change, keep the incumbent or restore its predecessor, and assigns credit to past decisions. It also chooses which examples to show the next writer. An installed program can govern the next decision. The experiment asks whether the ability to use feedback improves as this sequence unfolds.

The [earlier study](../journal-results/README.md) found that most improvement in retrieval occurred at the first revision. In the third revision, the draft and the program in control moved in opposite directions, with both intervals spanning zero. All alternatives had equal audit scores for 1,384 of 1,856 decisions. Of these, 401 fell short of the best available score on held questions. Among the remaining 472 decisions, 156 did so. This motivates a prospective comparison of how to select useful evidence. Those frequencies do not show that ties cause decision errors.

## What changes and what stays fixed

| Question | Intervention | Comparison |
|---|---|---|
| Do later programs use previous mistakes more effectively? | Replay the same five common decisions with the draft at each revision | Compare the benefit of delayed evidence at G1 and G5 and at all intervening steps. Check the overall quality of those decisions at the same time |
| Does feedback specific to the agent's own decisions matter? | Share G1 within each writer block. Then provide a matched report, reassign the outcome within a teaching wave or withhold the report | Give each of the three histories four further opportunities. Keep failed and invalid proposals in the assigned slots |
| Can a program govern its own replacement? | Let the active program choose whether to install an offer or restore its predecessor | Follow the full history under each rule, including never restoring, accepting every eligible offer and keeping the initial controller |
| Does selecting the audit question matter? | Compare learned selection, initial selection and the first remaining question in a shuffled list | Spend one immediate and one delayed observation at each step. Evaluate both ties and the quality of the final choices |
| Can the deployed ranker compete with simpler methods? | Apply the final active program to untouched questions | Compare with BM25, character Dice, IDF cosine, stem Dice and fitted ridge ranking |

The [decision specification](CONTROL.md) gives the inputs and arithmetic. The [offline program language](../../../src/agent/scientist/evidence_lab/audit_policy.py) restricts revisions to six bounded polynomial functions. It does not alter service routes, model weights or production policies. The [analysis](ANALYSIS.md) fixes 34 comparisons, their signs and the conditions for each claim.

## Evidence sequence

1. **Article selection.** See the [pilot](PILOT.md), [sampling frame](SAMPLE.md), [historical exclusions](ELIGIBILITY.md), [capacity rule](CAPACITY.md) and [assignment](ALLOCATION.md). The first frame did not supply enough journals. The [expansion](EXPANSION.md) and [transport interruption](INTERRUPTION.md) retain the first assessment and all failed requests.
2. **Question construction.** [Twelve candidates](QUESTIONS.md) come from the same journal. The query identifies its own article through archived subject descriptors. The ordering and numerical matrices are committed before releasing teaching questions. The outcome is the mean reciprocal rank of the recorded title on twelve terminal questions per evaluation journal.
3. **Revision.** The [writing schedule](WRITERS.md) reserves 156 opportunities across 12 blocks, with at most three simultaneous submissions. [Receipt accounting](DELIVERY.md) records invocation and failure states separately from valid programs. The opportunity limits are equal. Actual token use can differ.
4. **Decisions.** [Primary replay](REPLAY.md) and [component exchanges](MECHANISMS.md) determine commitments before the evaluation panel is opened. [Decision limits](SUPPORT_LIMITS.md) identify differences that cannot be established from the recorded actions even under favorable outcomes.
5. **Error analysis.** [Paired decisions](ERROR_TRANSITIONS.md) separate corrected errors from newly introduced ones. We also compare each delayed error flag with the corresponding choice on held questions and report [uncertainty for successive changes](STEP_CHANGES.md).
6. **Assessment.** Public inputs permit verification of the recorded revisions and the exact decisions, comparison tables and resampling. Reconstructing the original file projections and inspecting complete client receipts require the separate source environment. A commit sequence establishes the order of the recorded files. It cannot certify external custody of the held data.

## Reproduction

Use a clean environment with Python 3.14.3, NumPy 2.5.5 and LF line endings. Run the study's unit tests from this directory with `python -B -W error -m unittest discover`. The [integration exercise](INTEGRATION.md) supplies artificial data, numerical expected outputs and separate instructions for verification from only the shareable inputs. It needs no service account. A unit test of the interrupted transfer uses a size-only stand-in for the external heading hierarchy. The real collection check requires the complete hierarchy and verifies its digest.

For a completed study use the SHA-256 digests of the release's `mechanisms.lock`, `limits.lock`, `effects.lock` and `corrections.lock`. Use the corresponding shell variables below. These commands make no model requests.

```sh
python -B verify_release.py --study "$MECHANISMS"
python -B decision_limits.py --verify "$LIMITS"
python -B check_limits.py --verify "$LIMITS" "$EFFECTS"
python -B corrections.py --check "$CORRECTIONS"
python -B step_intervals.py --check "$EFFECTS"
python -B table_review.py --study "$EFFECTS" "$MECHANISMS" "$CORRECTIONS"
```

The last command uses [only exported tables](table_review.py) and the Python standard library. It compares writer summaries against integer scores for each journal, adds up decision counts by the generation of the controller and reconciles the paired transitions with differences in score. Its 54 rows cover three writing histories, three feedback conditions and six revision pairs. The two error rates have different denominators. A missing denominator gives `null`. This accounting check does not repeat the resampling or evaluate the programs.

A record of title linkage is evidence about information retrieval. It measures neither the validity of the indexed studies nor success in a biological experiment.

Courtesy of the U.S. National Library of Medicine. The [annual records](https://pubmed.ncbi.nlm.nih.gov/download/) can differ from current records. No endorsement is implied. See the [terms of use](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html).
