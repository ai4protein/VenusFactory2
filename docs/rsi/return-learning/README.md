# Do later programs make better use of earlier mistakes?

The last generation reduced title prediction loss relative to the starting
programs. It lost ground on a separate access task. With the primary recent
proposal, the paired G4 gates produced identical title forecasts with the
observed support history and with an empty history. The study fails the joint criteria for
sustained improvement, for learning from support and for improvement of the
combined procedure. One control submission was invalid, independently failing
the prespecified delivery requirement.

## What was measured

The [design](DESIGN.md) fixed sampling and the [specification](SPEC.md) fixed
execution before generation. The [program lock](programs.lock) and development
evidence were committed in `371d2165` before scoring the holdout.

From 130,325 records in the 2026 Europe PMC MED frame for English publications
matching "protein" in title or abstract, 126,160 passed article checks. Of
1,429 journals with sufficient dates, 1,269 supplied a 12-paper sequence after
exclusions. Of these, 240 supplied four development waves (36 writer journals
and 24 separate approval journals each), 1,008 entered evaluation and 21 were
unused. See [flow](flow.json) and [collection](collection.json). The preference
for sparse journals and exclusion of repeated name pairs affect coverage.
Neither independence of authors nor exclusion from model training is known.

* Title measures the literal occurrence of protein or proteins in a title.
  Access measures the indexed open access flag at capture. Development used only title outcomes. The tasks use disjoint journals, so both sample and outcome
  change. They measure bibliographic forecasting. They provide no direct
  evaluation of protein properties, experimental discovery or clinical utility.
* Per endpoint, each of 42 groups has six complete support journals and six
  target journals. The last three papers of 252 targets supply 756 scored
  papers. The 756 writer-target forecasts per condition arise separately from
  three writers per target. Resampling uses the **42 groups**, retaining the
  supports, targets and writers together. All intervals below are marginal 95%
  percentile intervals from 20,000 draws conditional on this development run.
* For hit counts x, y, t, z in successive triplets, compare a proposal with
  the current estimate (x+y+1)/8 on t. Keep the proposal only on strict
  improvement. A positive gate restores (x+1)/5. Score the resulting forecast
  on z. The common recent proposal (y+1)/5 isolates gate differences.
  The other modes use (x+y+2)/10 or the writer's own proposal. Warm evaluation
  uses the six supports. Cold evaluation starts without them.
* Separately, approval chooses among the active program, its available
  predecessor and a new submission on two new groups per wave. It minimizes
  average warm loss over recent and own. This fixed selector passes its choice
  to the next writer. The writer can change the proposal and the journal-level
  gate. The experiment did not evolve the program selector itself.
* Three initial programs each seeded three arms. Paired writers received real
  follow-up, permuted writers received follow-up shuffled within x and unaided
  writers received no examples. All received their own approved parent, so
  even unaided writers received indirect information through selection.

## Results from the locked evaluation

Mean Brier loss per paper multiplied by 1,000. Lower is better. Entries are
warm losses for the paired arm. [Full curves and contrasts](results.json)
include every control and generation.

| Task | Proposal | G0 | G1 | G2 | G3 | G4 |
|---|---|---:|---:|---:|---:|---:|
| Title | Recent | 147.506 | 147.136 | 144.904 | 147.136 | 144.255 |
| Access | Recent | 90.357 | 91.657 | 101.030 | 91.657 | 99.894 |
| Title | Shrink | 150.735 | 150.630 | 149.458 | 150.630 | 149.315 |
| Access | Shrink | 91.035 | 92.573 | 101.367 | 92.573 | 99.866 |
| Title | Own | 145.028 | 145.485 | 140.645 | 145.485 | 139.481 |
| Access | Own | 84.873 | 88.760 | 98.282 | 88.760 | 97.858 |

Gains below subtract the evaluated loss from the reference loss. Positive is
better. The primary proposal is recent. The last row compares history benefit
at G4 with the same benefit at G0.

| Comparison | Title | Access |
|---|---:|---:|
| G4 vs G0 | +3.251 [0.689, 6.398] | -9.537 [-12.685, -6.328] |
| G3 vs G2 | -2.232 [-4.354, -0.494] | +9.373 [6.822, 12.152] |
| G4 vs G3 | +2.881 [0.676, 5.502] | -8.237 [-11.473, -4.926] |
| G4 vs permuted writer | +1.096 [0.243, 2.140] | -1.679 [-3.114, 0.028] |
| G4 vs unaided writer | +3.269 [0.710, 6.413] | -9.555 [-12.704, -6.343] |
| G4 vs pooled forecast | +1.718 [-2.076, 5.599] | -15.839 [-19.963, -11.452] |
| G4 warm vs cold | 0 [0, 0] | -3.657 [-5.341, -2.204] |
| G4 intact vs shuffled support | +0.017 [-0.071, 0.110] | -0.120 [-0.600, 0.284] |
| Change in warm benefit | -0.191 [-0.913, 0.497] | -3.657 [-5.341, -2.204] |

The primary title comparison against the permuted writer involved just 14
different forecasts among 756, all of its advantage in one lineage. At G4,
732 title forecasts had matching history. Although intact and cold predictions
coincided, 32 support permutations changed 129 of 24,192 predictions across
17 writer-target combinations. These permutations shuffled z across all six
support journals, breaking associations with x as well. The writer control
shuffled within x. A rule can respond to some possible histories while giving the same predictions with
the observed history and without it. On access, warm and cold predictions
differed 101 times and warm loss increased.

With writer-generated proposals, G4 gained 5.547 [1.822, 9.345] on title
against G0, 1.861 [0.389, 3.336] against permuted and 5.287 [1.570, 9.123]
against unaided. These three contrasts passed for title only. On access the
corresponding gains were -12.984 [-18.049, -7.655], -3.773 [-6.057, -1.491]
and -13.857 [-19.017, -8.386]. With the unused shrink proposal even the title
gain over G0 had an interval crossing zero.

## What happened at approval

[All approval alternatives](alternatives.json) are scored on the held groups
under the two-mode approval objective. These are one-step comparisons against
the actual parent. No later writer was regenerated on a hypothetical path.

| Wave | Paired choices | Title gain | Access gain |
|---|---|---:|---:|
| 1 | 2 hold, 1 adopt | -0.043 | -2.593 |
| 2 | 3 adopt | +3.536 | -9.448 |
| 3 | 3 return | -3.536 | +9.448 |
| 4 | 3 adopt | +4.442 | -8.668 |

At G3 all three paired lineages restored their G1 states. Two still had their initial
program at G1. All three returns lost on title and helped on access.
Adopting the three submitted alternatives instead would have yielded mean
gains of +0.859 and +0.061 respectively. At G1 both rejected submissions
would have improved title over holding, while the adopted one harmed it.
A single label for a good or bad upgrade would obscure which outcome was used.

## Exploratory diagnostics after scoring

[Additional calculations](diagnosis.json) leave the original decisions intact.

* At G3 the first approval group had 6 title hits among 18 target papers,
  the second 4 among 18. Removing any single target journal preserved all
  three returns. Removing the first group replaced them with two adoptions
  and one hold. Removing the second preserved all three. This localizes
  sensitivity to the composition of the approval panel. It cannot establish
  that the observed difference in hit rates caused the reversals.
* Across 72 development writer targets the initial screen exposed 54 to a
  matching previous mistake. In 46 the two forecasts differed (40 exposed
  to missed returns and six to harmful returns). All 38 valid submitted
  gates referenced support count and rate. None directly referenced the
  mean return gain, bias, missed return regret or harmful return regret.
  A variable appearing in an expression need not influence its output.
* Omitting the first lineage changes the title G4 advantage over permuted
  to zero under recent and -0.151 under own. These are sensitivity checks,
  with all lineages retained in the main results.
* Crossing starting and final offers and gates, rebuilding supports for each
  combination and averaging the two orders allocates the own title gain
  to +3.055 from the offer and +2.492 from the gate. On access the respective
  contributions were +1.988 and -14.972. A separate partition by the first
  nine papers assigns -7.788 to all-positive, -5.308 to all-negative and
  +0.112 to mixed access sequences. There were 90 all-positive access
  prefixes and none on title. These are contributions to the overall mean,
  which differ from within-stratum effects. The causes of the transfer gap
  remain uncertain.

## Execution and reproduction

The local Codex CLI requested `gpt-6.3-astra` and `ultra`. The service
returned no independent model or effort confirmation or monetary cost.
The design equalized opportunities, with one attempt and a 720-second
limit per slot, no replacement and no extra calls for failed submissions.
Actual token use differed. [Request ledger](requests.jsonl) and
[accounting](metrics.json) include the invalid third-wave permuted
expression (26,715 tokens), whose parent was retained. There were 156
reconnections and no missing token counts.

| Group | Valid / requested | Input | Output | Total |
|---|---:|---:|---:|---:|
| Shared starts | 3 / 3 | 43,630 | 26,617 | 70,247 |
| Paired | 12 / 12 | 183,986 | 172,535 | 356,521 |
| Permuted | 11 / 12 | 183,831 | 146,190 | 330,021 |
| Unaided | 12 / 12 | 176,840 | 123,210 | 300,050 |
| Total | 38 / 39 | 588,287 | 468,552 | 1,056,839 |

From this directory within the repository or portable bundle, use Python
3.12 with the standard library. Preserve LF line endings for the byte-level
checks. No model, network or service is needed.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error replay.py
python -B -E -S -W error path_account.py
```

The first replay reconstructs prompt hashes, approvals and usage, checks
the held results with independent calculations and verifies [the recorded
digest](replay.lock). The last command reproduces the exploratory diagnostics
and checks byte equality. These checks start from anonymous counts and
submitted arithmetic expressions. They cannot reproduce the original index
snapshot or model generation. Private transcripts and article identifiers
are excluded. The offline study changes no production defaults.

## Building a portable copy

The first export at `5062b4b8` (SHA-256
`68b7f9da5937a0e8652155892521778395fce6deb4db1abfa7e07f1a6f0865de`)
omitted the shared sampling protocol. Three round-trip tests failed during
setup on Windows and Linux because the acquisition digest could not be
reconstructed. The corrected [file list](bundle.txt) includes
`docs/rsi/stability-review/PROTOCOL.md`. Use the following command from
the repository root in a POSIX shell on this revision, with a new output
path. Extract into an empty directory and run the three checks above.

```sh
git -c core.autocrlf=false archive --format=zip --output=return-learning.zip HEAD $(cat docs/rsi/return-learning/bundle.txt)
```
