# Evidence and validation

## Request accounting

The [main schedule](dispatch.json) comprises six shared requests and four arms of 24 further requests. The [paired schedule](forks/dispatch.json) adds 24 parents with two independent continuations each. Six chains and five rounds produce 120 linked trajectory decisions, plus 30 decisions from the numerical comparator without additional model requests. Reuse of G1 adds no token charge.

| Physical requests | Count | Input | Output | Total | Cached input | Reasoning output |
|---|---:|---:|---:|---:|---:|---:|
| Shared G1 | 6 | 87,834 | 5,005 | 92,839 | 52,224 | 4,211 |
| Recorded history | 24 | 363,902 | 41,713 | 405,615 | 221,952 | 38,223 |
| Current-rule replay | 24 | 363,398 | 39,961 | 403,359 | 143,616 | 36,433 |
| Permuted outcomes | 24 | 363,539 | 31,905 | 395,444 | 226,560 | 28,350 |
| State alone | 24 | 351,344 | 20,372 | 371,716 | 165,504 | 17,186 |
| Paired record | 24 | 363,884 | 34,918 | 398,802 | 236,032 | 31,422 |
| Paired replay | 24 | 363,866 | 35,400 | 399,266 | 252,672 | 31,919 |
| Total | 150 | 2,257,767 | 209,274 | 2,467,041 | 1,298,560 | 187,744 |

The [main](decisions.json) and [paired](forks/decisions.json) ledgers record all attempts, including each outcome of the admission process. The two token subsets in the last columns are already included in the input and output counts. No usage counter was missing. There were 600 connection notices and 150 HTTPS fallback flags across the 150 CLI attempts. All attempts returned valid proposals. The flags reflect transport behavior within the recorded attempts. The counters cannot establish usage for a transport attempt that the provider did not report.

The local executable reported `codex-cli 0.180.0-alpha.5.1`. The request specified `gpt-6.3-astra` and ultra reasoning effort, disabled shell and multi-agent tools, and used structured responses. The CLI did not identify the actual served model or a price on these receipts. No additional temperature was specified. Equal opportunity means the same number of proposals, disjoint admission blocks within a path and identical reading depth. It does not mean equal token consumption.

## Failed decisions

Across 102 distinct development requests, 48 proposed rule changes passed and 54 failed the second check. The delayed development observations marked 17 acceptances and 17 second-check denials as costly. All 102 proposals retained the first threshold of −10,001 and a 50% first-signal weight, with 51 distinct cutoff vectors. Early rejection could never occur within the signal range. Across the 24 record steps that could enter G5 prompts, the delayed outcomes identified three costly acceptances and four costly second-check denials for the rule itself. The full breakdown including rankings and reference returns is in [mechanism](../withdrawal-study/gate.json). The external scores were computed separately.

The two attempts to acquire the TREC files from the NIST address returned HTTP 403. Both files were available from the [OHSU research archive](../withdrawal-study/sources.md). All 139 RELISH title page requests and 110 TREC title page requests returned without a recorded page failure. Eight requested TREC records lacked a usable title at that step. The local review package keeps the acquisition logs. It excludes the raw third-party texts.

## Seals and cross-checks

All digests below are SHA-256 values over files normalized to LF. Before computing expert scores, the collection process required both request seals and verified the request inventories. These hashes support local consistency checks. They do not establish a trusted time of acquisition or certify model identity.

| Object | Digest |
|---|---|
| [Main request seal](locked.json) | `af971d0ce63dd5f7d7984614ec53d0772fd676a06e863f672eb24fe9dc8ca2db` |
| [Paired request seal](forks/locked.json) | `d1ace3aefd0376ab2b4f67bcbe7f478f18bd9c64fd6b4e7ceac488c15da76ff1` |
| [Expert numerical table](transfer.json) | `87cb1ac3226cb2e639ef581b805c6d63aef88b2169421a42b2e63be837a99633` |
| [TREC aggregate panel](../withdrawal-study/panel.json) | `08cc37a3fd6e5db4d01d0f98171049ffb8462e061d73d8e2e198cbbd47a10504` |

* The [source verifier](../../../scripts/evidence_lab/check_memory_source.py) found zero discrepancies across 673,000 development ranks and 134,600 labels, and 71,970 expert ranks and 28,788 labels. The expert inventory was scored only after receipt collection.
* The [main checker](../../../scripts/evidence_lab/check_memory.py) reconstructed 150 transitions and both rating analyses. The largest absolute numerical discrepancy was 1.43 × 10⁻¹⁴ or less. The [paired checker](../../../scripts/evidence_lab/check_memory_forks.py) reproduced the continuation estimates with zero reported difference.
* The [withdrawal checker](../../../scripts/evidence_lab/check_withdrawal.py) reconstructed all 16 fixed scores per pool from the local 15,161 document records under both rating schemes. It verified 4,680 topic scores per scheme and four point contrasts, with an absolute discrepancy below 6 × 10⁻¹⁸. A separate calculation reproduced all four adjusted intervals and deletion ranges for each rating scheme. The [withdrawal freeze](../withdrawal-study/frozen.json) binds the primary evaluation. The separate [calibration commit](https://github.com/ai4protein/VenusFactory2/commit/873243ef3d71d3d592ee07f4800ade6b7659a001) records the additional fit before opening the topics.
* The [offline replay](../../../scripts/evidence_lab/replay_memory.py) checks the eligible topic list, sequence, coverage and exclusion of topic 135 against the original inventory. Ten offline checks passed on Windows and Linux. The source-level verification additionally requires the archival inputs described in the [reproduction instructions](README.md).
* The Windows research and screening regression suite passed 321 tests and 182 subtests. The Linux selection across Scientist, Agent, Researcher, web access and security passed 771 tests and 182 subtests. Two ASReview tests skipped on Linux for lack of that optional environment. Both ran on Windows. The selections overlap. These are targeted regression checks, with no live deployment or end-user browser session.

The numerical checks and manuscript review were internal, including independent implementations and separate AI review passes. They do not substitute for replication by another research group.
