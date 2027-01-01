# Reproducing the indexing study

The [study question](QUESTION.md), [sample definition](PAIRING.md), [selection test](SELECTION.md), [writing protocol](WRITING.md) and [scoring rules](SCORING.md) apply in that order. A later stage is available only if the preceding checks pass. An empty budget or a study that stops at intake has no effect estimate.

Use a clean checkout with LF line endings. Run the commands from this directory using Python with NumPy. The local checks used Python 3.14.3 and NumPy 2.5.5. Each upper-case argument below is the lowercase hexadecimal SHA-256 of the indicated file. No command here requests an edit, obtains a new article or contacts a service.

## Public checks

The following commands use synthetic material. Run the transport test separately to isolate the inherited client modules.

```sh
python -B -W error -m unittest discover -v
python -B -W error check_transport.py -v
python -B -W error exercise_edits.py --check
```

The sealed [mock result](exercise.json) covers 216 generated requests and 1,152 simulated writer-by-pair cases. The [additional test](test_score_edits.py) starts from separately simulated cases. It checks the numerical archive through process boundaries, the reader and the exported tables. A mock response or test case is never a measured model turn.

When a round completes, substitute the digest of `closed_one.lock` or `closed_two.lock` for its corresponding argument. The receipts contain numbers, validated expressions and digests only. For a scored study use the digest of `results.lock` for RESULTS.

```sh
python -B -S meter_reader.py --check one FIRST_CLOSURE
python -B -S meter_reader.py --check two SECOND_CLOSURE
python -B -W error read_effects.py RESULTS
python -B -W error read_effects.py RESULTS --csv keyword
python -B -W error read_effects.py RESULTS --csv title
```

The last two commands print anonymous effect cells to standard output. Multiply the integer comparisons by 1/80 for differences on the original scale. Each file stores a 12 by number-of-pairs by 60 array in that order, little-endian signed 16-bit integers, compressed with zlib and encoded as Base64. Each row retains its journal group and author sensitivity flag. The pair indices are local to a reference type. They disclose neither publication identifiers nor the reference bits. The [public reader](read_effects.py) recalculates the estimates, paired resamples, individual omissions, restricted samples and group decisions. It cannot reconstruct a provider's internals.

| Material following release | Contents |
| --- | --- |
| `assignments.json` | Both submitted programs per condition, differences in the fields of valid revisions, comparisons among all 36 pairs of selectors in every block and edit, and counts of examples actually disclosed. |
| `opportunities.json` | Missing and repeated offers, reviewer and ranker visits after each decision, matched voting differences, eligible actions, and bounds on linear effects calculated without outcomes. |
| `contrasts.csv` | All paired tests on the two references. The individual 95% limits vary both writers and journals. The three adjusted lower bounds and the other checks are shown separately. |
| `means.csv` | Journal-weighted means on the full and reduced samples. The common rankings follow offer order within each writer. The five active scores track the ranker in control. |
| `decisions.csv` | Unweighted counts of actions, errors and opportunities. The overall rates use all turns. The three conditional rates use turns with a better option than keeping, an offer worse than keeping, or a return worse than keeping respectively. A blank conditional rate has no denominator. |
| `estimates.json` | Uncertainty limits, omitted-journal and omitted-writer checks, and grouped decisions. |
| `changes.json` | Counts of empty and nonempty target references, both sources of evaluation, losses and repairs, all writer means and pairwise comparisons of outputs for identical and different inputs. |

In the last file a difference is the right condition minus the left one. D, J and L refer to the corresponding edit. N is the final active performance for both rows of a condition pair and must be counted once. A null output comparison indicates a missing proposal. An empty list denotes identical valid programs. Identical examples with a different order do not count as new evidence. Hit counts on a delayed check use two positions. Scores on the second article use sixteen. Raw frequencies in the decision table need not equal journal-weighted rates.

## Checks requiring retained data

A copy of the original Europe PMC responses and numerical projections is necessary to audit the selection of pairs, decisions and hit counts. Public metadata may change. A new request cannot substitute for the original response. Keep the private inputs outside this checkout. Verify the receipts and order of both sets of messages with [the independent assignment reader](assign_edits.py). Only a passing record may be used to lock the measurement sources.

The [observation stage](assessment_inputs.py) checks the historical seals and releases matches for one side of each pair only. It reads each permitted reference with two separate word readers. Workers receive the fitted controls, accepted input programs, labeled observations and unmarked target vectors. They return records in pair order. The [path archive](choice_archive.py) verifies both reconstructions and compresses up to eight pairs per private file. The replay recalculates all choices before issuing confirmation. Byte comparisons use decompressed records. Every chunk must also match the digest of its original stored bytes.

Only then may the other side provide matches. The [scorer](score_edits.py) reads the sealed actions and evaluates them without revising a program. A mismatch, missing receipt or unclosed request must remain in the study record. No failed assignment, article or source may be replaced.
