# Verification, exclusions and unsuccessful attempts

## Counterfactual checks

The independent G5 reconstruction for broad subject overlap matched all 918 chain-by-pair cells for the original substitution rule, the original ranking rule and continuation at the substitution gate. Its expected loss under random withdrawal within exact initial-signal strata was 0.07766206712 points. The four crossed losses were 0.07803932043 (dd), 0.07834516345 (dm), 0.07862524265 (md) and 0.07886830985 (mm). They agree with the [stored analysis](results.json) to the digits shown. The main script checks all six generations, both indexing definitions and unconditional use as well, for 14,688 comparisons with archived cells.

Windows generated the four panels. The isolated Linux replay reproduced them from the numerical archives. The SHA-256 digest of results.json after LF normalization was `571d49afea833818620a87ffecdb2c8bf904c283c9b5ed41c6ea723cef7d6d4c`. A separate code review checked the two-way document and supplier exchange, the use of only calibration outcomes for fitting and the denominator of each contrast. All 156 earlier physical request slots remain in the two source histories. This study used no additional model requests.

## Rejected source for independent assessment

The [TREC 2004 guide](https://dmice.ohsu.edu/trec-gen/2004data.html) describes a full assessment collection. The [public directory](https://dmice.ohsu.edu/trec-gen/data/2004/) supplied the topic file in rest.zip and the positive-only [judgments](https://dmice.ohsu.edu/trec-gen/data/2004/04.qrels.txt). The earlier full-file request returned HTTP 404, as recorded in the [original request log](../trial-learning/attempts.jsonl). A local request to the [NIST mirror](https://trec.nist.gov/data/t13_genomics.html) returned HTTP 403. The [access ledger](requests.jsonl) records this follow-up.

The public file contains 8,268 topic-document pairs and no rows coded zero. The [readme](https://dmice.ohsu.edu/trec-gen/data/2004/04.readme.txt) reports 48,753 assessed pairs, including 40,485 nonrelevant pairs. It specifies 2 for definitely relevant and 1 for possibly relevant. For all 50 topics, counts for codes 1 and 2 in the positive-only file instead matched the definitely and possibly relevant columns, respectively. For example, all 138 entries for topic 31 have code 2, while its table row lists 138 possible and zero definite judgments. The aggregate correspondence does not verify the correct interpretation of individual judgments. We excluded this candidate from evaluation, retained its earlier identifier exclusions and never converted missing judgments into negative labels.

| Local input | SHA-256 |
|---|---|
| 04.qrels.txt | `771e1d257201baae6d16f32b2813ff31aa0dffc7853b2b3d428a07a6c38a7ce9` |
| 04.readme.txt | `ed7976d86b3eadf565f2d83505ae1912445b2d88d3a8797f4f5de5d373ed33b6` |
| rest.zip | `406014df09291d3dfb27e1552fb098ec8cb6bc2ca91ac2e73fe35c3aa703e374` |

## Test history

An initial unit test expected a total loss of zero after a correct withdrawal, overlooking the five units of provisional harm incurred before review. Only the test expectation changed. All seven new tests then passed on Windows and Linux, including exhaustive comparisons of fitted thresholds and a direct enumeration of matched allocations. The full Windows RSI collection stopped with 172 collection errors, including missing dependencies and Unix-specific fcntl imports. The isolated Linux integration selection first reported four import errors with langchain_core absent from the module path. Local failure logs are retained.

The regression selection comprised 104 test files referencing evidence_lab. On Windows 689 tests and 274 subtests passed, with two Unix-only tests and two optional ASReview tests skipped. A separate Windows run with the benchmark dependencies passed 18 tests, including the two ASReview checks, and skipped the two Unix-specific tests. On Linux 691 tests and 274 subtests passed, with the two ASReview tests skipped. The selections overlap. They do not establish a pass for the entire repository.

The first Linux web and integration run with the additional dependency directory collected 292 tests. Thirty failed and 262 passed. The reduced checkout omitted configuration and manual files. Restoring versioned files from the same baseline yielded 289 passes and three missing-package failures (datasets, openpyxl and tqdm). With the existing optional packages, 279 application tests covering the three modes, web endpoints, checkpoints and context handling passed. All 13 additional model-state tests passed in a separate isolated job. This covers the original 292 tests. A supplementary run with local wheels passed 291 and explicitly deselected the dataset-loader fixture. The loader passed in both the 279-test selection and a separate 55-test rerun. An unused fallback upload of CPU packages was cancelled once the affected test passed. No model, queue or application defaults were altered.
