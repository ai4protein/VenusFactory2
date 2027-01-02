# A stopped comparison of feedback histories

**The study reached the first reservation, but no model turn started.**
We could assess the availability of teaching errors. We could not
estimate whether those errors improved later forecasts (RQ3) or choices
among keeping, accepting and reversing an update (RQ4). Neither the
direction of change after G3 nor a difference between fields is known.

## Which papers were available?

The [collection](collection.json) covers 44 subject quarters. All 1,507
pages were retrieved. Bioinformatics contributed 30,269 version records
and cancer biology 14,295. The 44,564 rows represented 44,554 distinct
work and version pairs. Ten pairs appeared twice within a page. None of
the ten affected works belonged to a component containing an eligible
candidate. The [identity checks](eligibility.json) considered all 33,157
works, including papers that later failed eligibility.

| Step | Papers |
| --- | ---: |
| Distinct works | 33,157 |
| First version unavailable | 1,254 |
| First posting outside the sampling windows | 7,097 |
| Outside the vocabulary screen | 15,443 |
| Candidates | 9,363 |
| Candidates excluded through historical links | 1,848 |
| Retained | 7,515 |
| Assigned a role | 2,376 |
| Retained without a role | 5,139 |

Both candidates with ambiguous identities were already covered by the
historical exclusion. The [allocation](partitions.json) reserved 480
targets in each field across 30 months from January 2024 to June 2026.
Each field also contributed 480 distinct earlier observations, four per
group of targets. The 456 development papers came from bioinformatics.

## What could the reviewer have learned from?

A fixed selector used the lowest cumulative squared error on completed
observations to choose among available forecasts. Its [development
record](admission.json) met the [admission criteria](ADMISSION.md).
The outcome was a second version in the same feed within 180 days.

| Development group | Papers | Second versions |
| --- | ---: | ---: |
| Fitting | 133 | 25 |
| Example library | 67 | 19 |
| Wave 1 | 64 | 11 |
| Wave 2 | 64 | 7 |
| Wave 3 | 64 | 9 |
| Wave 4 | 64 | 13 |

| Teaching wave | Harmful installs | Harmful returns | Missed changes |
| --- | ---: | ---: | ---: |
| 1 | 7 | 0 | 17 |
| 2 | 5 | 3 | 11 |
| 3 | 8 | 2 | 14 |
| 4 | 5 | 3 | 22 |
| All | 25 | 8 | 64 |

Among 256 teaching targets, the selector installed a proposal 65 times
and returned to the previous forecast 26 times. Keeping the current
forecast missed an advantageous installation on 48 targets and an
advantageous return on 39. The 64 distinct misses include 23 for which
both options would have helped. A change counted as harmful or beneficial
at an absolute difference of at least 0.001 in Brier loss relative to
keeping. These counts describe the fixed selector before model writing.

## Where the comparison stopped

The [design](design.lock) allocated nine shared first drafts and 36
drafts at each later generation. The [first packet](packet_g1.lock)
fixed their order. The [reservation record](interruption.json) closes
the first three slots with permission errors and an empty launch list.
The other 150 slots were never reserved. Input, output, cached, reasoning
and total token counts and price are missing for all three reservations.
No model setting was confirmed by a response. Neither field was scored.

The original check verified the client version in a temporary directory.
It did not test whether the process could write the response schema.
In a separate offline reproduction the file guard denied that write
inside the protected tree. The same write and read succeeded in a
separate temporary directory with the guard unchanged. This reproduces
the failure before launch. The three original records report the error
class without a traceback, so they cannot identify the failing line
individually. The [writing rules](../revision-alerts/WRITING.md)
prohibit repeating any reserved slot.

## Verification

Run this command at the repository root with Python 3.12 or later.

```sh
python -B -S scripts/rsi/evaluation/audit_transfer.py
```

The [offline reader](../../../scripts/rsi/evaluation/audit_transfer.py)
checks the method fingerprints, sample counts, admission criteria,
schedule, reservation, projection hashes and missing values. It needs
no model or network. Rebuilding identities from individual listings or
checking the original prompt bytes requires the private archive. The
[synthetic rehearsal](REPRODUCE.md) tests the calculation on invented
data and supplies no observation of learning.
