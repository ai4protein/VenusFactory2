# Reproduction and scope

## Chronology

The development specification and dispatch inputs were fixed before model collection. The transfer criteria and historical panel hashes were recorded locally after the first 17 physical responses, before any external scores. The evaluation code and acquisition logs were then sealed before opening the external panels. The prompts contained numerical development feedback only. [Plan](plan.json), [method lock](methods.json), [receipt lock](locked.json) and [evaluation receipt](evaluation.json) document the sequence. These are local records without external timestamp certification. The matched-withdrawal and direct-feasibility analyses are exploratory.

## Delivery

The local desktop client reported `codex-cli 0.180.0-alpha.5.1`. It requested `gpt-6.3-astra` with `ultra` effort. No actual backend model identifier or dollar cost was returned. Every physical record reported four reconnects and HTTPS fallback. No request ultimately timed out or produced an invalid program. There were no additional draws after a failed proposal. The 84 requests used 1,225,002 input tokens and 82,809 output tokens, totaling 1,307,811. Cached input (678,912) and reasoning output (74,058) are subsets. All totals were available. These counts cover only this development run. Replaying earlier supplier records consumed no new model calls.

| Generation | Logical opportunities | Physical requests | Initialized | Accepted | Rejected | Rolled back |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 24 | 6 | 24 | 0 | 0 | 0 |
| G2 | 24 | 12 | 0 | 16 | 8 | 0 |
| G3 | 24 | 20 | 0 | 14 | 10 | 0 |
| G4 | 24 | 23 | 0 | 7 | 17 | 0 |
| G5 | 24 | 23 | 0 | 12 | 11 | 1 |

Each arm received 30 logical proposals and the same opportunity counts, 360-second request limit, program bounds and five search positions. Counting shared calls in every recipient's exposure gives 475,986 tokens for inheritance, 471,365 for reset, 454,791 for inheritance without the error table and 453,878 for reset without the error table. These four counts overlap. Realized tokens, computation and wall time were not matched. The state controls retain a calibrated step and parent. The feedback manipulation changes the availability of a numerical history of actions, outcomes and errors together.

## Source accounting

The historical exclusion set contained 1,721,175 identifiers and 177,100 known normalized titles. The expert archive download failed three times before its successful retrieval. All 85 title requests and all 215 indexing requests succeeded. Of 12,604 expert records, 790 matched a prior identifier, 17 additional records lacked a title, five matched prior titles and 31 were excluded as aliases. One of the 18 unavailable titles had already been excluded by identifier. Of 11,761 retained documents, 1,200 formed the reference, 10,494 the candidate groups and 67 the remainder.

From 25,103 indexing records the sequential exclusions were nine for indexing method, 126 for completion year, 6,293 for prior ID, 15 for prior title, 35 for duplicate titles and 61 outside complete groups. The resulting 91 groups used 546 query documents and 18,018 candidates. The initial source lists overlapped on 20 identifiers and 20 normalized titles. No selected indexing record overlapped the full expert list on either available key. Source checks use the archived projections and hashes. The original XML and inaccessible historical aliases cannot be recovered from a hash.

## Independent calculations

The source audit reconstructed the assignments and top-ten credits from the local bibliographic projections using the same normalization and five component rankers. It found zero mismatches among 45,792 expert and 78,624 indexing credits. The numerical checker reconstructed the 78 historical proposals and their gains independently. Across 57,024 values covering 11 procedures, six paths, six checkpoints and 144 document groups, it checked the loss against the primary implementation. A separate calculation reconstructed action changes, five cost terms, support tests and all 20 contrasts, including intervals, marginal deletions and the conjunction of the two endpoint decisions. The checks use different implementations on the same data and do not count as experimental replications.

Run the following from the checkout root in addition to the [primary replay](README.md). Only the last command needs the original cache.

```sh
python -E -S -B docs/rsi/review-inheritance/audit/independent_contrasts.py --self-test
python -E -S -B docs/rsi/review-inheritance/audit/independent_contrasts.py
python -E -S -B docs/rsi/review-inheritance/audit/check_direct.py
python -E -S -B docs/rsi/review-inheritance/audit/matched_withdrawal.py --self-test
python -E -S -B docs/rsi/review-inheritance/audit/matched_withdrawal.py
python -E -S -X utf8 -B docs/rsi/review-inheritance/audit/independent_panels.py "$CACHE"
```

## Software checks

Windows Python 3.14.3 and Linux Python 3.12.16 reproduced the same evaluation and ceiling hashes and the same independent contrast report. The Windows source replay also rebuilt the panels from both local caches. The 45 new policy, panel, audit and replay tests passed. Both platforms ran the same 115 selected literature test files, with 754 tests passing and two skipped per system. Windows covered the two optional ASReview checks omitted on Linux. Linux covered the two POSIX checks omitted on Windows. The test runs reported an unrecognized asyncio configuration setting and a Windows test-client deprecation warning.

A separate Linux regression run passed 291 checks covering Agent, Scientist, Researcher, web routes and harnesses. The optional dataset split check uses a separate dependency environment.

A Windows archive preview converted LF to CRLF. The loss replay still agreed but a raw-file checksum comparison failed. The corrected package reads repository objects directly. Its clean extraction reproduced the archived checksums, losses, independent contrasts and matched analysis. A source checkout should preserve LF line endings to compare raw checksums.

The test scope covers the isolated offline modules and selected regressions. No production default, running service, deployment directory, manuscript or Overleaf project was changed.
