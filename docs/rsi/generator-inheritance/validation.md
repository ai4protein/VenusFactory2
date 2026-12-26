# Validation and failure record

## Source and commitment

The Europe PMC search returned 1,429 records for 2024. Exclusion of earlier studies and title filtering left 1,162 eligible reviews with distinct normalized titles. A deterministic sample of 600 bibliographies yielded 536 reviews with enough retained references. Two reviews were omitted before grouping. Of 89 complete six-review groups, 88 entered 44 pairs. The unmatched final group remains in the released score table. There were 534 reviews and 48,558 candidate articles in the full inventory.

Filtering was based on all search hits for 2025 and the 600 original bibliographies, before their exclusions. The new bibliography filter removed 15,972 historical identifier matches and 54 additional title matches. Both cohorts are retrospective views of a single bibliographic index. The banks of historical development observations overlap.

The [analysis receipt](analysis.json) was created on 26 December 2026 at 10:38:55 UTC before the fresh requests and before the first study's external evaluation. Its LF-normalized SHA-256 is `af80aa1244a712e57d66755c218d2de27972b5dd3f53d68dfe37ceb60bdac6b8`. The [diagnostic receipt](axes-lock.json) is `fe6bc90a6ab136b252b22b01823608bf28d3113a3688d0dc211a9688d70b33b7`. The Git commit `c11bf4f840cce5a7a80b808acedc571319057f41` preserved both local receipts and static inputs while collection was in progress. These commitments do not authenticate model identity or constitute public preregistration.

## Development checks

An initial synthetic test equated the 100 basis points lost during B with the average over B and C. The expected first-stage contribution to the outer loss was corrected to 50 basis points. During the first diagnostic freeze an unimported module prevented generation of the file manifest. The import was added and the tests extended to check that both diagnostic files occur in the manifest. These failures preceded the real transfer evaluation and did not produce model retries.

The targeted suite passed 53 tests and 22 subtests. The Windows regression selection passed 441 tests and 266 subtests. The Linux selection passed 891 tests and 266 subtests, with two optional ASReview tests skipped. The corresponding optional tests ran on Windows. The two platform selections overlap.

The six G1 requests were shared. Two G2 pairs, on paths 1 and 2, had identical prompts but different generated programs. The model can produce different decisions even without a change of input. Counts of received feedback and differences between realized trajectories must therefore be considered separately.

## Usage and delivery failures

All 78 physical requests used local `codex-cli 0.180.0-alpha.5.1`, requesting `gpt-6.3-astra` and ultra effort. The CLI returned no separate served model identifier or invoice amount. A total of 71 completed requests reported 1,061,884 input and 287,642 output tokens, including 622,464 cached input and 274,305 reasoning tokens within their respective counters. These sum to 1,349,526 known tokens. There were 284 reconnection notices and 71 transitions to HTTPS in these receipts. Internal reconnection notices do not represent extra nomination slots.

| Round | Active timeouts | Frozen timeouts | State timeouts |
|---|---|---|---|
| G1–G2 | None | None | None |
| G3 | [2](calls/g3-c2-active.json), [3](calls/g3-c3-active.json) | [2](calls/g3-c2-frozen.json) | None |
| G4 | [1](calls/g4-c1-active.json) | [5](calls/g4-c5-frozen.json), [6](calls/g4-c6-frozen.json) | None |
| G5 | [3](calls/g5-c3-active.json) | None | None |

The linked numbers identify the paths. Each timed-out request consumed its slot, with unknown usage. The incumbent generator survived and could be fitted again on later history. Median durations were 136.81 s for the shared calls, 293.00 s for active, 245.65 s for frozen and 140.28 s for state. The comparison therefore measures performance within this time limit, including delivery. It does not isolate the effect of information in a population of equally fast completions.

## Independent verification

The ledger auditor reconstructed 120 logical decisions, including 30 empirical decisions and the shared initial model calls. It checked 47 recalibrations of an inherited generator. Across all logical paths there were 39 continuations, 38 initial refusals, 36 withdrawals and seven failed requests. All 602 metadata responses were recorded on the first acquisition attempt. Local request and result digests identify the snapshots available for replay.

The independent source reconstruction checked 76,896 numerical scores without a discrepancy. Before exclusion the two bibliographies shared 4,691 distinct MED identifiers and 4,720 normalized titles. The 2025 bibliographies also overlapped the 2024 search by 160 identifiers and 161 titles. All four comparisons between retained query and citation sets across the two years had zero shared identifiers and zero shared normalized titles. This test does not exclude topic or author overlap.

Windows and Linux independently replayed the archived decisions and the transfer analysis. An independent implementation checked 31,680 values from the four panels and all 12 simultaneous intervals. The largest absolute discrepancy was below 1.69 × 10⁻¹⁴. The [axis diagnostics](axes.json) and [nomination diagnostics](offers.json) are separate descriptive analyses. Reproduction uses the original numerical snapshots.

| Item | SHA-256 after LF normalization |
|---|---|
| Development seal | `0b3502934cb2c8c97f92bc6d59283f3dbfadf0a1fb7345afc2bcc3ff1fa981c7` |
| Decisions | `017ed7155ae8e650beecc91d3457d523c60c54bfeac9082800da7f5851845fb9` |
| Axis diagnostic | `dd0fbd16e858eb8f6c1ff4435ffdbcd002ace512b46b4ef43dd525181eb3f3de` |
| All nominations | `62db0137e23e40804c81a4de052263eccb3122698542beacf65d7a64b7280a4e` |
