# When can a later version be counted?

The [analysis plan](HYPOTHESES.md) defines the comparisons. The
[writing design](WRITING.md) defines the paths that must be accounted
for. This note describes the checks between writing and scoring.

## Release in stages

1. The writing ledger must account for every request. The [evaluation
   program](alert_evaluate.py) checks the sealed writing plan, charges,
   reservation order, elapsed time stamps and program hashes. It checks
   the parentage of all 153 histories using the launch order and separately
   by block. For each round, an invalid formula leaves its proposal slot
   empty. The last valid standalone formula remains in use. The first
   stage binds the sources, expected counts and public methods. It does
   not need any private evaluation record.
2. The [calendar reader](alert_inputs.py) checks that every observation
   belongs to the proper subject and was fully observed before the first
   day of the target month. It checks that no target or observation belongs
   to the teaching material. Each field has its own zero-based order. The
   study archive supplies only the teaching set, observation dates and
   initial covariates in this stage. The earlier inclusion and partition
   steps necessarily processed version fields for the full frame. This
   is retrospective masking.
3. The [prediction file](alert_ledger.py) contains the fixed forecasts,
   the common menu, the decision traces of nine procedures and the
   uncorrected, corrected and integrated forecasts. A trace includes the
   alternatives, acting reviewer, credit, decision and predictions. No
   paper text, identifier or target outcome is part of this file. A second
   interpreter must reproduce every prediction and trace before that row
   can be saved. The two algorithms [integrate](alert_paths.py) by direct
   products or by eliminating one bit at a time. Both compute all 16
   probabilities and agree on the forecast for the four observed flags.
4. A separate execution reads this file again and repeats the independent
   calculation. Its digest, bytes and counts must all agree. A truncated
   file, extra row or earlier partial attempt cannot be used as a finished
   prediction set. The evaluation coordinator denies access to target
   dates until the replay and the current file digest agree. This is a
   Python audit hook in the coordinator. Workers receive numerical
   inputs from the coordinator. The restriction does not apply to other
   operating system processes or to the people maintaining the archive.
5. Count events from the separate date file, checking every initial date
   and field and independently checking the difference in days. Grade
   the frozen forecasts using both squared distances and the products
   of sums and differences. At this point no writer can change a
   forecast. The [aggregation code](alert_aggregate.py) retains every
   calendar month, including empty ones. Each month contains a single
   fixed comparison row and one row for each writing history.

## What the rehearsal checks

[The synthetic run](rehearsal_followup.json) uses 600 invented papers and 153
histories. It exercises fallback rules as well as accepted proposals.
A complete readback must reproduce all 91,800 pairs of paper and history.
The counts refer to software tests. The number of programs calling an
external service in this test is zero.

Use an isolated environment with NumPy and the repository's source tree
on the Python search path. Run the following from the study directory.
Four is the number of local calculation workers. Use one for a serial
check. The temporary output is approximately 168 MB. The check needs
neither model service credentials nor the source archive.

```bash
python -B rehearse_alerts.py 4
```

Compare the first digest to the `digest` in the rehearsal file. The
rehearsal uses fixed examples and the Python standard library's
pseudorandom generator. Reproducing the archival prediction file itself
requires the original disjoint source sets. Public totals allow separate
checks of the comparisons without releasing contact keys or individual
version histories.
