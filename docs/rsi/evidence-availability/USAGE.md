# Writing opportunities, revisions and measured usage

All 12 blocks began with one shared program. Each of the three histories
then received four opportunities per block. The [budget](BUDGET.md) fixed
the number of requests and the same ceilings on inputs, replies and time.
Differences in prompt length and completion cost remained. The comparisons control for revision opportunities. Actual token use varied.

| Budget | Attempts | Valid | Distinct | Input | Output | Total tokens | Reconnects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shared G1 | 12 | 12 | 12 | 138,182 | 184,036 | 322,218 | 48 |
| Paired | 48 | 48 | 48 | 614,175 | 987,776 | 1,601,951 | 192 |
| Displaced | 48 | 48 | 48 | 611,693 | 983,870 | 1,595,563 | 192 |
| Withheld | 48 | 48 | 48 | 575,231 | 947,424 | 1,522,655 | 192 |
| All | 156 | 156 | 156 | 1,939,281 | 3,103,106 | 5,042,387 | 624 |

Each continuation row excludes G1. Adding those three rows and the first
row gives 156 calls. The [external comparison](../deposit-coverage/TRANSFER.md)
used the resulting programs without further calls.

Each row below accounts for twelve opportunities.

| Round | Condition | Valid | Distinct | Input | Output | Total tokens | Reconnects |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | Shared | 12 | 12 | 138,182 | 184,036 | 322,218 | 48 |
| G2 | Paired | 12 | 12 | 149,508 | 231,873 | 381,381 | 48 |
| G2 | Displaced | 12 | 12 | 149,619 | 244,896 | 394,515 | 48 |
| G2 | Withheld | 12 | 12 | 140,172 | 228,903 | 369,075 | 48 |
| G3 | Paired | 12 | 12 | 152,145 | 250,594 | 402,739 | 48 |
| G3 | Displaced | 12 | 12 | 151,731 | 259,240 | 410,971 | 48 |
| G3 | Withheld | 12 | 12 | 142,495 | 241,338 | 383,833 | 48 |
| G4 | Paired | 12 | 12 | 154,875 | 253,169 | 408,044 | 48 |
| G4 | Displaced | 12 | 12 | 154,154 | 253,837 | 407,991 | 48 |
| G4 | Withheld | 12 | 12 | 145,002 | 236,452 | 381,454 | 48 |
| G5 | Paired | 12 | 12 | 157,647 | 252,140 | 409,787 | 48 |
| G5 | Displaced | 12 | 12 | 156,189 | 225,897 | 382,086 | 48 |
| G5 | Withheld | 12 | 12 | 147,562 | 240,731 | 388,293 | 48 |

Across G2–G5, the difference in total tokens for paired feedback
relative to displaced feedback was +6,388 tokens (+0.40%). Relative to withheld
feedback it was +79,296 tokens (+5.21%). The denominator for each percentage is the
total in that control. G1 is excluded from both comparisons.

A distinct program has a different tuple of six canonical expressions
within the row. The same expression can occur in different rows, and
different expressions can yield the same decisions.

## What changed from the last usable version?

| Report | Changed | Unchanged | Invalid | Initial | Correction | Accept | Return | Credit | Selection |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Paired | 48 | 0 | 0 | 48 | 48 | 48 | 48 | 48 | 48 |
| Displaced | 48 | 0 | 0 | 48 | 48 | 48 | 48 | 48 | 48 |
| Withheld | 48 | 0 | 0 | 48 | 48 | 48 | 48 | 48 | 48 |

The first three columns after the report identify mutually exclusive
outcomes among 48 opportunities. The remaining columns count edits to
individual [functions](PROGRAMS.md). One opportunity can alter more than
one function. The initial and conditional forecasts, acceptance and return
scores, credit rule and selection of past examples all enter this accounting.

All 156 deliveries yielded valid programs. Each of the 144 revisions
changed all six expressions. Changes to coefficients, including a common
scaling of choice scores, need not change the action taken.

[The program table](programs.csv) retains the history, block, generation,
status and measurements for every attempt. A leading apostrophe marks a
formula as text in a spreadsheet. The [completion record](completion.lock)
contains the checksums for the table, numerical responses and usage summary.
See the individual expressions and receipt checksums for [G1](charges_g1.json), [G2](charges_g2.json), [G3](charges_g3.json), [G4](charges_g4.json), [G5](charges_g5.json).

## Where do the programs use a mistake?

This descriptive count was added after writing and before the four later
flags in each assessment journal were released. In the [expression table](programs.csv),
we count a variable once per function even if it occurs in several terms.
G1 is counted once. The three continuation rows cover G2 through G5.

| History | Drafts | Error in selection | Error in credit | Any outcome in credit | Credit in both choice scores |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared | 12 | 12 | 1 | 11 | 12 |
| Paired | 48 | 48 | 2 | 48 | 48 |
| Displaced | 48 | 48 | 0 | 43 | 48 |
| Withheld | 48 | 48 | 4 | 48 | 48 |
| All | 156 | 156 | 7 | 150 | 156 |

The [error code](writer.md) `e` appears in all 156 functions that select
examples for the next edit. It appears in only 7 functions that update
credit for the next decision. Among paired programs at G1 through G5,
those counts for the credit update were 1, 1, 0, 0 and 1 out of 12.
The reviewer on the active sequence can be an earlier program.

An update can also use the size or sign of a gain. In 150 programs it
included at least one of `y`, `l`, `e` and `j`. All programs included
at least one of the two credit signals `m` and `n` in each choice score.
These counts concern formulas. A term can be zero or too small to change
a decision. A selector has no later edit to inform at G5, and a withheld
report supplies no selected cases to the writer. The [error analysis](ERRORS.md)
tests what the credit update did by removing individual signals during replay.

To repeat the count from the repository root, use the Python standard library.
The five numbers on each line follow the columns above.

```python
import csv
from pathlib import Path

folder = Path("docs/rsi/evidence-availability")
with (folder / "programs.csv").open(encoding="ascii", newline="") as table:
    rows = [row for row in csv.DictReader(table) if row["status"] == "valid"]

for arm in ("shared", "paired", "displaced", "withheld"):
    part = [r for r in rows if r["arm"] == arm]
    print(arm, len(part),
          sum("e" in r["select"] for r in part),
          sum("e" in r["update"] for r in part),
          sum(bool(set("ylej") & set(r["update"])) for r in part),
          sum(all(set("mn") & set(r[f]) for f in ("install", "restore")) for r in part))
```

## What the client measured

The local client was `codex-cli 0.180.0-alpha.5.1`. The [writing protocol](writing.lock)
requested `gpt-6.3-astra` and `ultra`. None of the 156 responses confirmed
the model or effort setting used by the server.

| Field | Recorded sum | Missing attempts |
| --- | ---: | ---: |
| `input_tokens` | 1,939,281 | 0 |
| `cached_input_tokens` | 233,600 | 0 |
| `output_tokens` | 3,103,106 | 0 |
| `reasoning_output_tokens` | 3,069,170 | 0 |
| `total_tokens` | 5,042,387 | 0 |
| `seconds` | 76,035.344 | 0 |
| `reconnects` | 624 | 0 |
| `cost_usd` | — | 156 |

For every request we summed the recorded input and output tokens. The
input count includes cached tokens. The output count includes reasoning.
The client recorded four reconnects per request. Each reconnect belongs
to the original attempt. Durations sum across
concurrent calls and do not equal elapsed study time. The table shows sums
of available measurements. A missing price cannot be counted as a zero charge.

| Round | Shortest input, bytes | Longest input, bytes | Longest reply, characters | Longest call, s |
| --- | ---: | ---: | ---: | ---: |
| G1 | 8019 | 8019 | 377 | 509.27 |
| G2 | 8315 | 9795 | 452 | 560.633 |
| G3 | 8674 | 10219 | 465 | 609.161 |
| G4 | 9032 | 10692 | 456 | 570.398 |
| G5 | 9386 | 11075 | 467 | 597.284 |

The [numerical release](usage.json) gives the corresponding sums by arm,
generation and their combinations, with counts of missing values. The
[offline check](READBACK.md) recomputes the budget from the individual
projections. It cannot verify an invoice or recover a missing provider field.
