# Reproducibility and validation

## Design sequence

The reference commit was [15ce08c](https://github.com/ai4protein/VenusFactory2/commit/15ce08c41ed764cc1fd1da1b443555e8324eaa40). The experimental implementation is isolated from the online decision policy. The unit of a scheduled request is a single call to the local command-line client. A transport retry inside the same call does not allocate a second proposal. Cache usage is a subset of input and reasoning usage is a subset of output. Unknown costs and missing token counts remain null.

The [primary protocol](PROTOCOL.md) and generation code are referenced by [slots.json](slots.json). The evaluator, source inventory and supplementary checks were finalized while development was under way and before external scoring. The [companion allocation](forks/plan.json) was made after the primary proposals. The descriptive [gate comparison](GATE.md) was specified after the decrease in the development gap was seen. Its [file inventory](diagnostics.json) records the diagnostic code, both table exporters and their dependencies on the two method seals. These are local study records, without third-party preregistration.

## Source checks

The title ledger contains 159 requests and 159 successful responses. The [manifest](acquisition/public_manifest.json) lists nine files by their original paths. For portability the copies under [acquisition](acquisition) use the basename of each relative path. The private response projections, exclusion lists and publication rosters remain outside the repository. Download records contain digests and counts. To reconstruct the acquisition layout, restore the five entries under `post/` to that subdirectory.

An independent source reader checked the acquisition plan, ordered identifier set, request and response chronology, normalized title collisions and first exclusion reasons against the frozen ledger. The archive digest is pinned in the [inventory specification](INVENTORY.md). The recovery task uses ten topic labels and 16 ranking methods. The [unscored inventory](inventory.json) fixes 30,000 training papers and 416 groups of 300. Fifty groups estimate prior performance, another 50 supply adaptation examples and 316 provide the assessment.

The second collection uses the [dated release](replication/labels/PROTOCOL.md), six successful source downloads and [56 successful title requests](replication/titles/requests.jsonl). Earlier discovery and parser issues are recorded in [the acquisition history](replication/labels/development.json). The original identifier audit was checked against the pinned per-source roster digests. The [title screen](replication/titles/PROTOCOL.md) included every available UPCLASS title, including records not used for training or scoring. Of 55,543 attempted identifiers, 22 had no return, 20 titles matched the older inventory, two matched UPCLASS and four belonged to two collision sets. The final inventory contained 55,495 documents. A [separate implementation](../../../scripts/evidence_lab/check_operator_split.py) reconstructed the 8,322 training documents, 312 complete groups of 150 and 373 trailing records. In each source directory the entries named in `public_manifest.json` map to their basenames.

## Software tests

| Environment and scope | Result |
| --- | --- |
| Windows, first 141 test files | 897 passed, 2 skipped, 541 subtests passed |
| Linux, same 141 files | 897 passed, 2 skipped, 541 subtests passed |
| Windows, 148 files including both experiments | 922 passed, 2 skipped, 549 subtests passed |
| Linux, same 148 files | 922 passed, 2 skipped, 549 subtests passed |
| Windows and Linux, each with the second corpus, 152 files | 946 passed, 2 skipped, 553 subtests passed per environment |
| Windows and Linux, each with the supervisor and bootstrap analyses, 158 files | 970 passed, 2 skipped, 553 subtests passed per environment |
| Windows, focused evaluation of 16 study files | 79 passed, 63 subtests passed |
| Windows, focused evaluation of 20 study files | 103 passed, 67 subtests passed |
| Windows, supervisor checks and integration | 12 passed |
| Windows, consecutive changes, no-withdrawal and resampling | 12 passed |
| Linux, selected Agent, Scientist, Researcher, web, session and harness checks | 291 passed, 1 deselected |
| Linux, the deselected validation and holdout loader test in the full environment | 1 passed |
| Analytical checks of the additional comparison in [gate.py](gate.py) | 4 passed |

These are overlapping suites. Windows skipped two Linux-specific bridge checks. Linux skipped two checks that require the optional ASReview environment. The complementary environments ran the skipped cases. The minimal pytest environment warned about the asyncio configuration option. The Windows suite also reported a Starlette test-client deprecation warning. No failed test was counted as a pass. The integration tests were run in isolated environments and do not measure production traffic or uptime.

### Development failures

- The initial combined collection failed when a synthetic fixture module was still being written. The rerun included that file.
- A split test expected 303 synthetic groups. With 8,999 inputs, taking the integer part of 15% for training leaves 7,650 papers, sufficient for 51 groups in that stratum. The correct total was 304. The fixture was corrected without changing the split verifier. Its first console output is unavailable. A retrospective record is identified as such in `split-fixture.log`.
- One PowerShell call passed a literal wildcard to pytest. No tests were collected. The explicit paths exposed a fixture that created mock outcomes before sealing. The evaluator refused to run. Creating the synthetic records in the correct sequence resolved the failure. The applicable logs retain the invocation issue, failed assertion and rerun.
- The offline viewer initially failed to start Chrome under the restricted desktop environment. A subsequent isolated local preview succeeded. The viewer covers the development decisions only. Its browser checks included a wide screen, a narrow screen, filters and keyboard navigation.

The [independent numerical checker](../../../scripts/evidence_lab/check_feedback_operator.py) verified 360 assessments of the parent and proposal across 180 development batches, including 1,080 branch records. A separate Linux checkout reconstructed the primary lock and all 180 randomized prompts. The Windows and Linux test selections match by path. Synthetic tests also cover a missing call, malformed output, interrupted waves, unequal allocations, leakage from a later stage, changed evidence after sealing and mismatches in the reported loss units.

### First attempt to score

After the five records were frozen, the first attempt to open the primary evaluation stopped at the source check before any panel was produced. Two existing client files, `accounting.py` and `desktop.py`, had Windows line endings. The method inventory accepted a normalized representation. The source check also required byte identity with the earlier files. The original console error was not fully captured by the stdout log. A repeat diagnostic recorded the exception type, the absence of the panel and hashes of both versions in `open-integrity.log`. A separate checkout restored the original LF bytes from Git and copied the study files unchanged. All 40 comparisons passed. This did not require new proposals, edits to the seals or a change to the evaluator. The five openings then ran in the recorded order.

### Numerical verification

A second source scorer verified 199,680 topic credit entries and 149,760 evidence-code entries, including the prior and adaptation groups. A separate calculation checked 920,160 decisions across supervisor checkpoints and control conditions. Two implementations reproduced the 46 crossed comparisons with 24,000 draws per contrast, including the digests of the ordered integer sums. Windows and Linux both replayed all five evaluations offline. The six numerical reports and the post hoc [activation analysis](supervision/activation.md) were checked on both systems. Matching numerical outputs do not establish the validity of the curation labels as measures of scientific relevance.

## Release scope

The experiment uses the local research runner. It does not change default behavior in Agent, Scientist or Researcher, apply a model-generated executable patch, or install a new rule in production. The [replay instructions](README.md) explain the difference between verifying the archived credits and reconstructing the original metadata. The offline archive includes path-redacted run logs, test selections and a Git bundle relative to the previous commit.
