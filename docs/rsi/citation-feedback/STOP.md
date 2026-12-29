# A missing usage record prevented evaluation

The [protocol](AUTHORING.md) reserved 32 opportunities in each of
three writing conditions. All 96 have a [terminal status](requests.jsonl).
One reassigned-feedback request in the fourth wave
(`citation-7-reassigned-4`) reached its 720-second deadline.
The [failure record](exceptions.json) reports no completed turn
and no usage fields. The measured duration of the invocation,
including process overhead, was 720.186798 seconds. No replacement
was requested. The other 95 requests returned valid programs.

The [batch recorder](../reviewer-upgrades/batch_log.py) committed
all 32 batches but did not issue a completion receipt. Its final
metering check raised `ValueError: Invalid or incomplete batch history`.
The [archive](writer_archive.lock) binds the projected rows, events,
feedback summaries, submissions and exception. The [eligibility
calculation](submissions.json) returns false because the full input,
output and total counts are unknown. The minimum number of valid
replies alone was sufficient in each arm and generation.

## Recorded usage

| Feedback | Reserved | Measured | Input | Output | Sum of measured input and output | Cached input | Reasoning output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Matched | 32 | 32 | 575,377 | 388,581 | 963,958 | 0 | 371,196 |
| Reassigned | 32 | 31 | 558,129 | 340,813 | 898,942 | 13,184 | 322,777 |
| Absent | 32 | 32 | 571,893 | 248,918 | 820,811 | 26,368 | 232,123 |
| All | 96 | 95 | 1,705,399 | 978,312 | 2,683,711 | 39,552 | 926,096 |

Each known total is the sum of the input and output counters.
The last two columns are subsets. The complete cost and token use
are unknown. Across the 95 completed requests, median elapsed time
was 344.47 seconds (range 189.89 to 677.90). There were 384 recorded
reconnection events across all 96 attempts. The [event ledger](attempts.jsonl)
covers 13,806.786013 seconds from first reservation to last terminal
record. All invocations reported `codex-cli 0.180.0-alpha.5.1`.
The requested settings were `gpt-6.3-astra` and `ultra`. None of the
96 receipts independently confirmed either setting.

## Disposition

No late observations or terminal results were released. The planned
53 comparisons remain unestimated. This experiment provides no result
about whether learning improves, whether G3 declines or whether the
incumbent can judge its successor. Its submissions are ineligible for
a subsequent authorization experiment.

Run `python -B -E -S -W error stop_receipt.py --check` here to verify
the projected request sequence, reproduce the [accounting](delivery_stop.json)
and confirm the absence of late disclosures from this study. The check
does not call a model or require raw receipts. File absence on the
research machine is a procedural check and cannot establish external
custody.
