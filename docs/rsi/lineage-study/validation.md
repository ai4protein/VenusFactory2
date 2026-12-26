# Reproduction and audit record

## Boundaries

The study is an isolated offline evaluation of title rankings. A production endpoint does not load the new policies. No credentials or source papers are part of the package. The only live model calls in this study are the receipts under [calls](calls/). Software checks use recorded or synthetic inputs. Two operating systems can reproduce the calculations and still share the same experimental assumptions.

## Sequence of commitments

| Record | SHA-256 |
|---|---|
| [Original allocation](slots.json) | `4fe035cfbd224f02c48f2a1de19aa31c49f97e10a88ba17d367248f6c12ea25a` |
| [Acquisition](acquisition/public_manifest.json) | `65075d1f242e14722990e3360120cc5b3dc90d665b77e6569fee73e882ae16dc` |
| [Primary methods](methods.json) | `0366ab74bcf4265525e0cfea163fd5362a2ef4c2e09ffe18c2244449df007d78` |
| [Matched withdrawals](matching_methods.json) | `592c1be7eddb439a532d245aaf18224f14006ae79dfe893d77c37cef6fbabf3f` |
| [Post hoc development diagnostic](repair/methods.json) | `139c61bcb403e8410f38e7c14b2ee883b0380cec19da03216b599eb3ce6ff6d6` |

The [locked calls](locked.json) have digest `1f31235ab2cfad838a73019fc41da53d2e6778bbcccce963c6cb688aaec58971`. The [development freeze](frozen.json) has digest `279017eacb20620394ea2191533f3bd892ae295fe986230521ce6849cba64283`.

The development rules and allocation preceded the first call. The two assessments remained unscored when the primary and secondary methods were fixed. After observing the lack of divergent decisions through G3, we added the two development checks described in [reachability](reachability/README.md) and [one-step correction](repair/README.md). The latter was fixed during the collection of G4 proposals and before G5 began. Neither determines eligibility or changes the descendants. Hashes are local integrity checks. They do not provide externally witnessed registration.

## Software tests

| Run | Result |
|---|---|
| Windows, initial 167-file selection | 1,034 passed, 4 skipped, 566 subtests |
| Linux, initial 167-file selection | 1,036 passed, 2 skipped, 566 subtests |
| Windows, expanded 171-file selection | 1,050 passed, 2 skipped, 566 subtests |
| Linux, expanded 171-file selection | 1,050 passed, 2 skipped, 566 subtests |
| Windows, all 17 study test modules including development diagnostics | 103 passed, 13 subtests |
| Linux, all 17 study test modules including development diagnostics | 103 passed, 13 subtests |
| Linux, numeric checks for the legacy promotion guard | 18 passed, 5 deselected |

These are the final counts for the study-specific suite. It passed 102 tests and 13 subtests on both platforms before the last export regression test. The selections overlap. Windows could run the two optional ASReview checks once its benchmark dependencies were available. The two Linux checks for spool permissions and the standard I/O server ran on Linux. Both environments reported a pytest configuration warning for asyncio mode. The Windows regression suite also reported a Starlette test client deprecation warning. No count here is a measure of live service reliability.

The ranking check independently calculates reference decisions, group credits, interventions and portfolios under the same initial state. A separate check reconstructs paired supervision outcomes and the contrast matrices. The statistical audit reproduces the integer resampling sums in draw order, their signs and the percentile limits. The withdrawal comparison additionally checks every count in the matching strata. For the two post hoc diagnostics, threshold enumeration verifies the smallest action-changing distances. The historical correction implementation and a separate implementation both reduce the gate space using integer boundaries. A test enumerated all 201 admission thresholds and all 20,301 weight and continuation threshold pairs on each of eight synthetic histories. It grouped identical decisions and verified coverage of all 4,080,501 parameter triples per history. These checks address arithmetic and implementation errors. They cannot ensure unbiased samples or accurate measurement of scientific merit.

## Failure record

- The first combined preflight passed 20 of 21 checks. The independent checker assumed 16 observations and did not yet accept a pair. The revised checker accepts two or sixteen as appropriate. All 21 passed before collection. An earlier synthetic case varied an unused outcome column. The corrected fixture used a column affected by the action. A separate initial history test read the wrong level of the synthetic ledger. Both corrected test sets passed.
- A synthetic check of the units before opening uncovered a missing factor of four in the supervision divisor. One percentage point in every group now gives one point of regret when every offer is refused. This invariant and the two independent calculations use the scale specified in [the methods](ASSESSMENT.md). No assessment result was available when the conversion changed.
- The [acquisition notes](acquisition/README.md) record a preliminary wrong digest for the historical bibliography and two corrected test fixtures. There were 1,206 service requests, including two HTTP 500 failures followed by successful retries. All attempts appear in [the ledger](acquisition/requests.jsonl). These retrieval attempts are separate from model calls.
- An early wildcard selection also matched an older promotion test. The first test collection lacked the WebSocket package. An attempted reuse of an internal dependency path required another protocol package. Isolated Windows dependency checks then encountered missing HTTP, MCP, Windows bindings, language model client and numerical libraries. The module ultimately required the Unix file-locking interface. We ran the 18 numerical guard checks in an isolated Linux directory. The five unselected cases are outside that numeric subset. No production installation changed.
- An ad hoc preflight probe for missing method files called its own mock recursively. Repeating the probe with the original digest function verified the paths. The subsequent seal used the real inventory, without mocks. The previous release archive also passed a clean extraction check with the additional methods.
- On the first export of the exploratory reachability table, the shared exporter treated the adjacent README as an extraneous table. We added a check specific to that directory and a regression test for a changed or unexpected file. The original CSV and the independently regenerated values matched exactly. Its SHA-256 remained `825e031ec4d64672d0bbd7c0da61932e049629b0e95495d8f27bd93dd33dfa75`. This change did not modify the sealed assessments.

## Verification of the recorded run

Independent checks covered the 161 entries of the [call manifest](locked.json), 240 reconstructed prompt contexts, 720 development batches and 11,520 pairs of development credits. The 159 model requests were made with Codex CLI 0.180.0-alpha.5.1. The client recorded 596 reconnection notices and 149 HTTPS fallbacks. These are transport records within the allocated requests. The [individual receipts](calls/) retain the configured profile and the available usage. One valid response, [g4-p04-mixed](calls/g4-p04-mixed.json), recorded 360.002 seconds of elapsed time and a successful exit. The setting of 360 seconds describes the configured timeout.

The local source replay reconstructed 70,848 ranking scores in 2021 and 64,800 in 2020, using all nine pools for validation. Only 36 of the 54 pools per group contributed to the score. The remaining 18 first observations were available for decisions. The [source record](source_check.json) identifies the original numerical matrices and ordered top-ten selections. On Linux the public replay from these matrices reproduced the same results as the Windows source replay.

| Record | SHA-256 |
|---|---|
| [Primary evaluation](evaluation.json) | `949bfc9401515f49461452ee1f97c156d4b6455908987a279c2f1bc88cbbb995` |
| [Matched withdrawals](targeting.json) | `12b8499a0e86d5f2241fe895d0f4467ca51d0a31537d83bbe7f44f74677916a6` |
| [Reachable decisions](reachability/summary.json) | `be0efd77613b143f498ca345346ef651d7be4af6662095086929d49cc7666ba1` |
| [Chronological development replay](repair/results.json) | `1683b72ac1313b7aa964790fe1379dd88357583edd34bb594300c0796cbca555` |

The arithmetic and interpretive reviews were automated checks conducted as part of the study. Independent human review and external replication remain outstanding.
