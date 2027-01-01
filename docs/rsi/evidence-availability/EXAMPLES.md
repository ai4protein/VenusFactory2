# What the reviewer knew before a decision

We used the [prespecified order](ILLUSTRATIONS.md) for all eight searches.
Each starts with the first journal in that task and follows the active
G5 procedure with correctly paired reports. The error labels require
a difference in mean Brier loss of at least 0.001. A harmful change is
an action taken. A missed improvement requires that the reviewer kept the
current version. The same choice can miss two improvements.

| Outcome | Event | Journal / block / step | Reviewer | Action | Change score | Next gain | Terminal gain |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| Supplements | Harmful installation | 0 / 0 / 4 | G1 | install | 0.339325 | −0.01290200 | −0.01290200 |
| Supplements | Declined improvement | 0 / 3 / 3 | G1 | keep | −0.403968 | +0.00216000 | 0.00000000 |
| Supplements | Harmful return | 2 / 0 / 3 | G3 | return | 5.818304 | −0.03483200 | +0.02383700 |
| Supplements | Missed return | 1 / 0 / 3 | G3 | keep | −3.044760 | +0.02872000 | −0.00255050 |
| Full text | Harmful installation | 0 / 0 / 2 | G1 | install | 6.758600 | −0.01291500 | 0.00000000 |
| Full text | Declined improvement | 0 / 1 / 1 | G1 | keep | −2.654000 | +0.01584400 | 0.00000000 |
| Full text | Harmful return | 0 / 11 / 2 | G2 | return | 14.339360 | −0.01039500 | 0.00000000 |
| Full text | Missed return | 0 / 5 / 4 | G4 | keep | −38.459200 | +0.03094925 | +0.03094925 |

The change score is the score for the installation or return in question.
Keeping scores zero. The highest available score wins. The two gain columns
compare the **offered change** with keeping, including cases in which it
was declined. Positive gain means the change would have reduced loss.
Next gain concerns the next observation at steps one to three and the
four later articles at step four. Terminal gain follows the two
[continuations](HORIZON.md) from that step through the end of the journal.
The gains coincide at step four.

For example, the first observed harmful return on supplements took place
in journal 2 and block 0 at step 3. After observing 1, 0 and 1, G3 restored
G1. This raised the forecast from 0.608 to 0.636 before a zero flag. The
increase in squared error was 0.636² − 0.608² = 0.034832. Following both
paths to the end reversed the comparison. Returning reduced mean loss
on the final four articles by 0.023837 relative to keeping. The
[aggregate comparison](DECISIONS.md) shows how often these reversals occurred.

| Outcome | Position | Offer | Known | Keep | Change | Observed |
| --- | --- | --- | --- | --- | --- | --- |
| Supplements | 0 / 0 / 4 | install | 1 1 1 1 | G1 (0.875, 0.906, 0.856, 0.924) | G5 (0.905, 0.916, 0.890, 0.920) | 1 1 0 1 |
| Supplements | 0 / 3 / 3 | install | 1 1 1 | G1 (0.904) | G4 (0.916) | 1 |
| Supplements | 2 / 0 / 3 | return | 1 0 1 | G3 (0.608) | G1 (0.636) | 0 |
| Supplements | 1 / 0 / 3 | return | 0 1 1 | G3 (0.728) | G1 (0.708) | 0 |
| Full text | 0 / 0 / 2 | install | 0 0 | G1 (0.121) | G3 (0.166) | 0 |
| Full text | 0 / 1 / 1 | install | 0 | G1 (0.250) | G2 (0.216) | 0 |
| Full text | 0 / 11 / 2 | return | 0 0 | G2 (0.131) | G1 (0.166) | 0 |
| Full text | 0 / 5 / 4 | return | 0 0 0 0 | G4 (0.025, 0.034, 0.061, 0.037) | G3 (0.113, 0.130, 0.134, 0.107) | 1 0 0 0 |

The version appears before its predicted probability or probabilities.
The last column was unavailable when the reviewer chose. The
[reader](READBACK.md) reports both alternatives when a return was possible.
For example, run the following from the repository root to repeat the
first search. Each of the four possible search names is listed in the guide.

```bash
python -B -S scripts/rsi/evaluation/trace_coverage.py supplements --find wrong_install --json
```

## The same options at different checkpoints

The next comparison fixes journal 0 and block 0 in each task, with the
original paired feedback. Earlier support costs determine each successive
menu. A G5 reviewer can therefore be compared directly with the G1 and
G3 reviewers without allowing a recommendation to alter the next offer.

| Outcome | Checkpoint | Reviewer | Step 1 | Step 2 | Step 3 | Step 4 | Mean loss |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Supplements | G1 | G1 | install | install | install | install | 0.11616275 |
| Supplements | G3 | G3 | install | install | install | keep | 0.11363475 |
| Supplements | G5 | G5 | install | install | install | install | 0.11616275 |
| Full text | G1 | G1 | install | keep | install | keep | 0.13761950 |
| Full text | G3 | G3 | install | keep | install | install | 0.14583550 |
| Full text | G5 | G5 | install | keep | install | keep | 0.13761950 |

These positions were chosen without consulting a score. Their losses
describe two journals. The [paired comparisons](comparisons.csv) average
over every journal and writing block.
