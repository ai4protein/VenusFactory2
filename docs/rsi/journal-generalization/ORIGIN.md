# Availability of the four generations of revision programs

The [journal transfer experiment](../journal-transfer/DECISIONS.md) produced 96 requests for revisions of a decision rule. Each of eight blocks contains three histories. Feedback describes the current program's decisions in the matched arm, another sequence of consequences in the reassigned arm and no outcomes in the absent arm. Each history had one opportunity per generation. All three arms had a 1,200 second deadline per call and an 8,000 character response limit.

The [typed records](../journal-transfer/transfer_archive.lock) contain 96 reservations and 96 terminal events. Four responses had invalid expressions. Two came from the matched arm and two from the reassigned arm, all in generation 4. Each invalid submission consumed its opportunity. The [recount](origin_counts.json) retains the failed slots. The totals below include them.

| History | G1 valid | G2 valid | G3 valid | G4 valid | Input tokens | Output tokens | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Matched | 8 | 8 | 8 | 6 | 568,128 | 395,178 | 963,306 |
| Reassigned | 8 | 8 | 8 | 6 | 567,929 | 407,703 | 975,632 |
| Absent | 8 | 8 | 8 | 8 | 567,058 | 276,778 | 843,836 |
| Total | 24 | 24 | 24 | 20 | 1,703,115 | 1,079,659 | 2,782,774 |

Realized token use differed between histories. Cached input (79,104) and reasoning output (1,035,361) are subsets of the input and output totals. The receipts identify 384 reconnections. Every request specified `gpt-6.3-astra` and effort `ultra`. None of the 96 receipts independently confirmed the serving model or effort, and none reported a price. No cost has been imputed.

## Status of the original experiment

The original [launch record](../journal-transfer/launch.json) identifies an executable as well as a version. Three subsequent version queries reproduced the version string. The [executable digest differed](client_comparison.json). The queries made no inference calls. This comparison documents the local client at preflight. It cannot establish when the file changed or which executable served any individual historical turn.

The fifth cohort was never launched. The [scope rule](../journal-transfer/journal_teacher.py) requires an authenticated disposition of that cohort even for a four-generation analysis. No such disposition exists. The original teaching supplement, adaptation data and assessment endpoints remain closed. The initial delivery record establishes the availability of proposals, with no estimate of their effects on that assessment. No delivery was repeated. The production policy remains unchanged.

## Checks

From this directory, `python -B -E -S -W error origin_audit.py --check` verifies the archived file hashes and the two events for each request, recomputes metering for each history and checks the absence of later openings. The [test cases](test_origin_audit.py) include duplicate records, absent usage and unsupported model attribution. The [preflight source](version_probe.txt) was supplied to a fresh Python process on standard input from the journal-transfer directory. It reads the existing launch record and asks for the client version three times. A later machine can differ.

The [evaluation software](../journal-evaluation/EVALUATION.md) was committed while all late positions remained sealed. Its four- and five-generation rehearsals used artificial ranks. Neither rehearsal is an estimate from the historical articles.
