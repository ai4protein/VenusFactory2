# The writer study stopped before model inference

The [sample](SAMPLE.md) supported the prespecified development
screen. In 320 assessment journal components, the incoming approval
rule made an erroneous rejection, acceptance or restoration in 246,
75 and 23 components, respectively. A component could exhibit more
than one error type. The corresponding numbers of decisions were
1,854, 351 and 64 of 7,680. The [independent recount](recount.json)
recovered both levels of the capacity check. The [tie analysis](ties.json)
records when alternative choices had identical value. These are
properties of the development tasks and the initial rule.

## Disposition of the first batch

The local client was configured to request `gpt-6.3-astra` with
`ultra` effort and a 1,200-second limit for each opportunity. The
[plan](WRITERS.md) included eight histories under each of three
feedback conditions over four waves. On 29 December 2026 UTC the
first three reservations failed before the local version check
could launch a client. Each has a `PermissionError` and a
`transport_exception` status in the [interruption record](interruption.json).

| First history, wave one | Elapsed seconds | Events | Token counters |
| --- | ---: | ---: | --- |
| Matched | 0.027336 | 0 | Unknown |
| Reassigned | 0.029024 | 0 | Unknown |
| Absent | 0.026456 | 0 | Unknown |

The writer process inherited the offline historical inventory check
through [the blinding module](scale_blind.py). This check rejects a
process creation event, including the initial client version probe.
The original receipts contain no CLI version or exit status, no model
response and no observed model or reasoning setting. The failure can
be reproduced with the audit event alone. No external service failure
or model behavior can be inferred. Missing token and cost fields remain
null in all three receipts.

The first batch has a reservation and a start record but no completion
record. The remaining 93 opportunities were never reserved. No
replacement was requested, no subsequent writing cohort was started,
and the later answer sets remained closed. There is no estimate of
performance, decision learning or transfer for this study. Its
development observations cannot substitute for such an estimate.

## Reproduction

From this directory with the adjacent methods available, run the
following commands.

```sh
python -B -E -S -W error scale_interruption.py --check
python -B -E -S -W error -m unittest test_scale_interruption
```

The first command checks the frozen inputs, reconstructs the three
request digests from the first teaching wave and verifies the
interruption record. The second exercises false or missing records,
altered counts and inconsistent timing. In the original restricted
workspace, `--private` also compares the reservation, event order,
private failure records and projected rows against that record.
These checks do not launch a client or reopen this study.
