# Acquisition incidents and validation failures

The seven-year sampling specification was committed in `e4a8ac9`. Its eligibility rule, years and planned minimum counts have not changed. Line numbers below refer to the original append-only request journal. No interrupted retrieval produced an accepted article page.

## Retrieval

| Log lines | Failure | Recovery |
|---|---|---|
| 226–227 | The request at 21:51:58 UTC on 26 December 2026 returned HTTP 502. | The next request used the same digest and succeeded at 21:52:06. |
| 676–677 | The connection failed during a chunked response at 22:20:00 UTC. There were 583 complete page receipts. The process exited with status 1. | The existing enrollment command rechecked the preceding pages and repeated the same batch at 22:21:10. Both entries have request digest `4c8c873de2db31f2af586cd8b57268dcbdb6f14b9968b075e3295020a880eaac`. The successful projection digest is `3799c3f3b28b1a642a6d5678f1ea6b64dbd61a92d8527162b22bf38867eddb26`. |

The terminal reported `http.client.IncompleteRead: IncompleteRead(1066791 bytes read)` inside the collector's response read. The logger had already recorded the request identity. Its exception handler omitted this error type, so the original line contains neither an error name nor a projection digest. The next line comes from a separate process, which reset the attempt number. A request-only efetch line is now counted as an interruption. The receipt check rejects it unless an identical request subsequently supplies the missing projection. A separate test exercises this check. This amendment precedes the unlabelled inventory, allocation, model generation and evaluation.

## Development and verification

The initial synthetic dose test incorrectly assumed that duplicating each distinct half of F would produce the same estimate as pooling both halves. Separate tests now check the allocation of the complementary halves and equality under identical inputs. An early synthetic test expected 74 inner comparisons and observed 78. We replaced the constant with explicit family accounting. Before any data evaluation we added the two within-generation dose effects per axis to distinguish an improving dose difference from a positive effect of the extra feedback itself. The resulting protocol has 82 inner and 16 outer comparisons per assessment.

Two dry runs in temporary source copies failed on missing historical projection dependencies (`projection` and `aliases`). The copy with both earlier availability modules reproduced the full synthetic campaign. The exercise exposed missing dependencies in the copy procedure. No private archive or actual model call was used. Synthetic delivery tests also exposed acceptance of contradictory transport and response states. Both verification implementations now reject model unavailability recorded alongside success, invalid timeout states, malformed CLI versions and ambiguous exceptions.

The first Windows regression invoked Python through standard input. The two-worker reference test failed to open the process entry path `<stdin>` on Windows, with OS error 22. That run recorded 1 failed, 1,146 passed, 2 skipped and 566 subtests passed. All eight tests in the affected module passed via `python -m pytest`. The rerun uses that module entry point.
