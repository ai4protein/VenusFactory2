# Reproduction and independent checks

## Sequence of decisions

The [pilot](pilot/README.md) used exposed records only. The [protocol](PROTOCOL.md) was included in the development dispatch before the first request. The two citation inventories were built before transfer scoring. Primary assessment code, prior files, acquisition records and the [earlier mechanism checks](MECHANISMS.md) were sealed during model collection. A Linux read of the archive found 45 matching method inputs before transfer. The [review checks](REVIEW.md) followed the design review. [Joint withholding](DELIVERY.md) was specified after six G3 timeouts. Both are supplementary. The program freeze includes all recorded decisions and the selected and recalibrated checkpoints. The joint withholding analysis has a separate freeze.

These are local content checks. They do not certify independent custody, a public preregistration date or technical impossibility of early access. In the primary development code C is computed along with A and B. Only A and B enter the decision function. The separate audit decides before evaluating C and compares the event, parent, gains and costs with the recorded path.

## Inventory and labels

| Bibliographic projection | 2023 | 2022 |
| --- | ---: | ---: |
| Initial review records | 1,455 | 1,770 |
| Selected for reference collection | 600 | 600 |
| Reference records | 70,684 | 73,029 |
| Below the minimum of 30 | 56 | 78 |
| Remainder outside complete groups | 4 | 0 |
| Review queries | 540 | 522 |
| Candidate titles | 46,466 | 44,495 |
| Six-query groups | 90 | 87 |
| Paired decisions per path and checkpoint | 12,960 | 12,528 |
| Triples of groups | 30 | 29 |
| Upgrade evaluations per path and checkpoint | 2,400 | 2,320 |

The [2023](acquisition/2023) and [2022](acquisition/2022) ledgers record 1,204 requests in total. The history check used 1,751,761 earlier identifiers and 210,918 available normalized titles for the first sample. For the second it also included all retrieved 2023 identifiers and titles before selection, bringing the inventories to 1,802,253 identifiers and 270,704 titles. There were no exact retained overlaps under these checks. Different records can still describe closely related work. Earlier title coverage was incomplete.

The scorer uses each review title as a query. Five components rank candidate titles in each of nine pools. Sixteen weighted combinations use integer reciprocal ranks with offset 60. Each of the ten retained titles earns 1,000 basis points when its assigned source is the query review. Missing a recorded link is different from judging a title irrelevant. Each review contributes three pool triples and each triple contributes eight different method pairs. The analysis uses groups of six reviews to preserve shared pools.

## Delivery and reconstruction

The desktop client `codex-cli 0.180.0-alpha.5.1` requested `gpt-6.3-astra` with `ultra` effort. No receipt identified the actual backend model or returned a dollar cost. Each arm received 30 logical slots and the same 360-second limit, five search positions and development opportunities. Identical inputs used a shared physical call. The [tables](tables.md) distinguish physical usage from logical exposure. Failures incurred no replacement requests.

Of 75 requests, 54 produced usable programs and 21 timed out. The successful requests used 797,976 input and 186,448 output tokens, including 444,288 cached input and 178,380 reasoning tokens in those categories. The known total is 984,424. The 21 missing totals are unknown. Successful receipts reported 216 reconnects and 54 HTTPS fallbacks in aggregate. Reconnect and fallback counts were unavailable for the timeouts.

| Generation | Physical requests | Physical timeouts | Logical failures | Learning | Reset | Fixed | State |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| G2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 |
| G3 | 17 | 6 | 9 | 3 | 3 | 3 | 0 |
| G4 | 18 | 7 | 10 | 4 | 2 | 4 | 0 |
| G5 | 19 | 8 | 11 | 5 | 2 | 4 | 0 |

The final four columns count missed proposals in each arm. The learning arm received 18 usable proposals and the state arm received 30. Thus the equal allowances did not produce equal delivery or equal use of tokens. A timeout is part of the end-to-end comparison. It precludes evaluating the proposal that would have been generated with a longer deadline. In the [matched replay](DELIVERY.md), 14 of 30 path-rounds lacked at least one response. Masking the remaining 26 delivered proposals in those rounds left 16 per arm, including all six initializations.

Six timeouts were shared across logical recipients. In G3 through G5, 21 of 36 physical prompts containing historical feedback timed out, compared with none of 18 state-only prompts. At the program level, the learning and reset arms shared 24 of their 30 logical calls. The 96 logical upgrade slots from G2 through G5 included 30 missing proposals and 48 distinct delivered requests. The 80 offers per target path retain repeated and failed slots. Conditioning on delivery would remove part of the assigned treatment.

## Replaying the evidence

The title-based source checker reconstructed 77,760 ranking credits for 2023 and 75,168 for 2022. It verified the top-ten assignments against the stored panel using the same projected metadata and five component rankers. The separate numerical implementation checked 61,560 and 59,508 loss values, respectively, and 15 paired comparisons for each year. Candidate groups and offers can recur across checkpoints and arms. These counts describe computational checks, not independent observations.

The Windows and Linux replays agreed on the [evaluation receipt](evaluation.json), the lag and donor statistics, matched delivery, and the retrospective supervisory bounds. The [tables](tables.md) also matched byte for byte. To reproduce the path-specific search exercise run `python -E -S -B docs/rsi/direct-review/audit/axis_check.py` from the checkout root. The unaltered comparison reproduced all 2,124 group losses across two checkpoints on six paths.

The planned intervals combine the standard errors of the path means and the group means in quadrature. They use a multiplier of 6.13836972712 with five degrees of freedom across 30 planned contrasts. Path samples share historical records, and any pair of target paths shares four supplier paths. The intervals are conditional approximations. Their nominal simultaneous coverage has not been established under these dependencies. The additional whole-path deletions remove a supplier from all remaining banks.

## Software checks

The [Windows and Linux test logs](audit/software.txt) cover the same 128 files in the first regression selection with 823 tests passing and two platform-dependent skips. A further ten lag and donor checks, five matched delivery tests and five ceiling tests passed on each platform. The expanded end-to-end test passed again, yielding 843 distinct passes per system. Windows ran the two ASReview checks skipped in the minimal Linux environment. Linux ran the two POSIX checks skipped on Windows. The first test selection reported an unknown asyncio configuration setting and a Windows test client deprecation. The [test history](test-history.md) documents two artificial examples that required corrections.

The separate Linux application suite passed 291 checks spanning Agent, Scientist, Researcher, the harness and web routes. The held-out dataset split check also passed in the full dependency environment. It ran separately for 1,388 seconds. The tests covered an isolated checkout and selected application regressions. They did not change any production setting, manuscript or deployment.

See the [reproduction instructions](README.md) for numerical and source replay. All saved comparisons are conditional on the recorded programs and samples. Independent implementations on the same inputs do not supply additional experimental replicates.
