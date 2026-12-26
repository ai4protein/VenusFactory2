# Verification record

All changes to the Scientist implementation are opt-in research modules. The production entry points, defaults, server configuration, web client, deployment checkout and manuscript were left unchanged. Model responses are parsed as bounded integer data. None are run as programs.

## Acquisition and replay

- All 359 original SYNERGY+ files matched their recorded SHA-256 digests. Starting with those archives in a separate directory reproduced all 104 inputs byte for byte, comprising the two manifests and 102 review rankings.
- The first collection used 60 physical requests, 72 linked decisions and 916,336 reported tokens. The six shared first proposals account for 89,845 tokens. Subsequent history, masked and fixed paths used 277,701, 272,390 and 276,400 respectively. The total comprised 880,869 input and 35,467 output tokens. The reported 339,456 cached and 26,970 reasoning tokens are already included. No slot failed. The 240 reconnect notices and 60 HTTPS fallbacks are recorded in the individual receipts.
- Independent arithmetic from the receipts and numeric rankings matched 10,206 review-level rows, 92 common comparison panels, 36 distinct rules and 55 contrasts. Maximum absolute disagreement with the analysis summaries was below 3.1 × 10⁻¹³. The checks cover aggregation, decision histories, role-specific family deletion and token sums. They cannot verify the provider's internal execution.
- The original 2017 and 2018 CLEF judgment and ranking inputs passed six independent file checks. Regenerating the topic counts from those files and the exclusion list reproduced the saved aggregate. The two annual samples share two families and are reported separately. Unknown matches remain possible where identifiers are incomplete.
- [Historical comparison](../decision-study/baseline_audit.md) adds static controls to the earlier admission results. All prior evidence and failures remain in place.

## Software checks

On Windows with Python 3.14.3 and the isolated optional dependencies, 126 tests passed, with 110 subtests. On Linux with Python 3.12.16, 576 tests passed with 110 subtests. Two optional ASReview tests were skipped on Linux and passed on Windows. Subtests are reported separately. The Linux suite includes targeted regression tests for prior Scientist experiments, Agent access controls, Researcher reporting, session security and API routes. It is not a full end-to-end production deployment test.

The analysis lock was made after 18 first-study calls had completed and six were reserved. It binds the estimator and its tests before scoring the held-out families. The governance study binds its estimators at dispatch. Locks and timestamps are local. They protect against accidental changes and do not establish external registration or access control.

## Self-assessment trial

The governance experiment used 42 additional requests, with 653,208 reported tokens (606,364 input and 46,844 output, including 222,976 cached and 42,604 reasoning tokens). The shared round used 89,164. The later history and state arms used 290,794 and 273,250 respectively. All receipts included usage. There were 168 reconnect notices, 42 HTTPS fallbacks and no failed requests. Paired paths had the same number of opportunities but different token consumption.

Across both studies the local CLI reported 1,569,544 tokens over 102 physical calls. All recorded CLI versions were `codex-cli 0.180.0-alpha.5.1`. The requested profile was `gpt-6.3-astra` with `ultra` effort. No service-side model identifier or charge was independently verified.

From the primary rankings, original calls, new calls and external cohort counts, the independent implementation reproduced the 45 training pairs, 48 linked upgrade decisions and 180 evaluations and 11 contrasts in each year. The largest absolute disagreement in the governance results was below 1.2 × 10⁻¹³. All failed upgrades were retained. A rejection or rollback is a research outcome even when every model request succeeded.

## Reproduction across environments

The two-worker ASReview run covered all 54 held-out reviews. Repeating the procedure with one worker gave the same selected IDs, counts and summaries. The offline arithmetic check starts from those IDs. The [reference instructions](active_reference.md) describe how to retrain from the separate raw archives.

The original external scorer tested all floats for exact equality. During Linux replay, one value differed by one representable step from the Windows record. The 2017 masked G4 standard error was 1.9266719704249384 on Linux and 1.9266719704249382 in the reference file. The frozen scorer and records remain intact. The [portable comparison](../../../scripts/evidence_lab/check_directed.py) permits one representable step for positive finite standard errors. Counts, actions, point estimates and all other fields in this comparison must still agree exactly. Tests reject larger changes, nonfinite values, shape differences and altered decisions.

Both Python 3.12.16 on Linux and 3.14.3 on Windows passed all ten [offline replay checks](../../../scripts/evidence_lab/replay_screening.py), including the separate [first-threshold analysis](governance/threshold.json). No replay inferred model identity, independently authenticated provider accounting or established prospective clinical utility. The original open data and numerical aggregates are separate from the local paper snapshot referenced in the [claims audit](claims_audit.md).

The acquisition history appears in [sources](sources.md). In software verification, an early test discovery attempt preceded creation of a new test file, and a later Linux invocation contained an unexpanded path. No tests ran in either invocation. Both were rerun with the intended test list. These harness errors consumed no model slots.

## Additional 2019 transfer

The [calibration analysis](calibration/results.md) adds no model calls. The analysis and a separate reconstruction from the archived fits and counts agreed on all choices. The 88,128 G4 evaluations reuse 18 families. Both systems made identical final decisions on every evaluation.

After adding the 2019 cohort, both platforms passed all twelve offline checks. The expanded Windows suite passed 159 tests and 126 subtests. The Linux suite passed 609 tests and 126 subtests. Both optional ASReview tests skipped on Linux passed on Windows. The totals for the expanded suites include previous checks and should not be added to the earlier totals.
