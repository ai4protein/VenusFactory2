# The effect of a single observation on the next decision

The [analysis plan](PLAN.md) distinguishes a correction after feedback from a correction that depends on feedback. A decision can be right after an informative observation because the rule would have chosen the same alternative without it. We measure the change in that choice when only the latest evidence is made uninformative. The [original interventions](../adaptive-audit/WRITERS.md) determined which reports the writer received during revision. This comparison instead changes what an already written controller sees at evaluation.

## Reproduction

Use CPython 3.14.3, NumPy 2.5.5, LF line endings and the original repository layout. Run from this directory. Neither a model account nor an article index is needed. Set the OpenBLAS, MKL and OpenMP thread counts to one for the small matrices. The files remain numerical throughout.

For a complete release, use the SHA-256 values of `choices.lock` and `results.lock` from a trusted commit. In a fresh interpreter for each step run

```sh
python -B -W error prechoice.py --check "$CHOICES"
python -B -W error results.py --check "$RESULTS"
python -I -B -S -W error readback.py "$RESULTS"
```

1. [Prechoice](prechoice.py) reconstructs the reference histories from the immediate and delayed questions. Its [integer evaluator](direct_credit.py) reads polynomial strings independently of the controller's update and selection methods. Both coordinates of the resulting memories and all choices must match. This replay rejects access to evaluation inputs.
2. [Scoring](results.py) checks the decisions and the original evaluations before reconstructing all six tables. The full-information choices on the native path must recover every active score at G1 through G5. The common history must recover the original G1 judge. Other common-history scores assess a different question and have no such equality constraint.
3. The [independent table check](readback.py) uses only the Python standard library. It evaluates held ranks by counting options above the answer and earlier options tied with it. It reconstructs availability, error categories, changes of action, all summary counts, equal-weight estimates and the writer omission ranges. It does not repeat the acquisition or memory stages.

A digest binds files to a reference copy. It does not attest to who controlled the source records. The checks use separate computational implementations. Replication by another team remains an open question.

## Recorded observations

The subject-heading task contributes 147 histories per block. Citation contexts contribute ten and eight histories, with six cyclic positions for each common comparison. With four transitions and twelve blocks, these give 12,240 scheduled prefixes in the shared comparison. Applying six drafts under three writing conditions gives 220,320 evaluations of those prefixes. Actual succession contributes 23,760 next decisions across conditions, counted once even where six menu positions are available. Each of the resulting 244,080 rows contains five choices with their two memory coordinates. No row implies an additional model request or independent writer.

`decisions_00.json` through `decisions_11.json` give the field order and index labels. All indices start at zero except the turn, which runs from two through five. Draft −1 indicates actual succession. A method index of −1 denotes an unavailable choice. The recorded actions, in order, are keep, install and restore. A missing delayed rank is zero. Scheduled alternatives index the six fixed methods in the original order. The actual alternatives index program versions. Each alternative receives a retrieval score on the same held questions.

| File | Unit and content |
|---|---|
| overall.csv | Counts per panel, history, draft and intervention. Distinct previous offers count different eligible programs, or different fixed rankers in scheduled comparisons |
| by_writer.csv | The same signed totals separately for each of the twelve blocks |
| by_turn.csv | The same signed totals at each of the four affected choices |
| previous_errors.csv | All 64 paired error categories on the preceding decision. Rows include the consequences for the next choice |
| actions.csv | Nine possible changes from the comparison action to the full-information action |
| means.csv | Exact fractions for each panel and the equally weighted citation mean. Includes leave-one-writer ranges and paired G1 differences on the shared histories |

Divide either score sum by `n × unit` for mean reciprocal rank. Subtract loss units from gain units and use the same denominator for the signed effect. A correction rate divides `corrected` by `n − best_alternative`. A new-error rate divides `introduced` by `best_alternative`. Leave zero denominators undefined. A blank in a G1 difference for an actual path indicates that the comparison does not apply.

## Creating the record

First complete the [original decision replay](../adaptive-audit/REPLAY.md) and the [citation replay](../reference-linkage/POLICY.md). Commit their decisions before computing these one-step interventions. Supply the digests of `adaptive-audit/verified.lock` and `reference-linkage/routes_verified.lock` in that order. Create the decision records once. Then independently repeat them with the digest of `choices.lock` and commit the complete records and `replayed.lock` before opening either endpoint.

```sh
python -B -W error prechoice.py --record "$VERIFIED" "$ROUTES_VERIFIED"
python -B -W error prechoice.py --repeat "$CHOICES"
```

After completing both primary analyses, supply the digests of `replayed.lock`, `adaptive-audit/effects.lock` and `reference-linkage/transfer.lock`. Create the summaries once with `python -B -W error results.py --score "$REPLAYED" "$EFFECTS" "$TRANSFER"`. Then run the three reproduction commands above. Do not regenerate the publication inputs from the measured outcomes.

## Software checks

Run `python -B -W error -m unittest discover` and `python -B -W error exercise.py --artificial`. The latter uses artificial numerical questions, a ban on file access during the calculation, null and repeated drafts, all positions and the actual sample dimensions. It compares the two memory calculations in every case. The table check must recover 22,680 count rows and 336 means and reject a modified count. A first attempt stopped when NumPy tried to load its random generator after file reads had been disabled. Loading that module before the restriction preserved the same access boundary. No data from the exercise enter the studies.
