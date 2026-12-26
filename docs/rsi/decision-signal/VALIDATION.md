# Verification and exceptions

The inputs are immutable numerical records from the [parent study](../lineage-study/README.md) at [1a18987](https://github.com/ai4protein/VenusFactory2/commit/1a1898713f6cc94d40e1ef46a304806297843f0d). The two historical test years were already open. No additional language model slot, token charge or label query was used to assess a model. [Existing model delivery history](../lineage-study/validation.md) remains unchanged.

## Timing and independence

The local design was written before fitting. The [nested split note](NESTING.md) was added after noticing that an outcome donor could otherwise occur in a nested training set. Both implementations used the correction before computing results. An independent reviewer who read only the first document initially reported the note missing. It is preserved as a separate file. The later orientation test followed inspection of the primary results. There was no external preregistration.

The first implementation used floating point least squares. A separate implementation calculated integer cross-products and solved with rational arithmetic. Their initial agreement on mean scores was followed by a complete action comparison. The public copies use repository-relative source paths. The second also returns the action sequences for direct verification. The primary fit no longer writes over any result file. [Verification](verify.py) compares rather than regenerates the archive. A supplementary deletion condition in the independent implementation is reported separately in the [analysis](README.md).

Automated review flagged the inclusion of missing offers in the reassignment, possible dependence between topics, and the distinction between effective and nominal adoptions. The study has not received independent human validation.

## Offline checks

| Selection | Windows | Linux |
|---|---:|---:|
| [Timing, rotation, hand calculations and deliberate corruption](checks.py) | 10 passed | 10 passed |
| [Inventory, collector guards, connected components and planning](availability/checks.py) | 9 passed | 9 passed |
| Existing 17 lineage study modules | 103 passed, 13 subtests | 103 passed, 13 subtests |
| Isolated numerical promotion checks | 18 passed | 18 passed |

The standard-library verifier and optional NumPy replay both passed on both systems. All 18,000 action codes and 30 mean regrets matched. The second implementation also reproduced the raw counts of terminal errors, the value of withdrawals relative to uniform selection within sets, and the four comparator deletion ranges. Windows additionally rebuilt the private historical ID and title inventories, checked all 31 public metadata receipts and reproduced the aggregate alias exclusions. Linux tested their public summaries and synthetic examples. Neither platform tested a production deployment.

## Failed attempts and limitations

- A metadata lookup for the public archive revision received HTTP 403 due to a rate limit. The public Git reference and a pinned manifest identified both source files. The [archive log](availability/events.jsonl) records the failed request and repeated verification. A second pass confirmed complete topic coverage. The final scripts also fail on incomplete yearly coverage and prevent network collection inside the documentation directory.
- During an exploratory check, passing year indices in place of years raised a key error. Using the source years restored the lookup. The separate graph implementation verified the matching on 512 synthetic three-by-three graphs. The [metadata log](availability/metadata.jsonl) recorded no failed requests. Missing metadata and repeated records remain exclusions.
- A Linux interpreter check initially loaded a package compiled for Python 3.12 into Python 3.10. The compatible isolated Python 3.12 installation completed the NumPy calculation. Python 3.10 separately completed the standard-library check.
- A Windows invocation passed a literal wildcard to the test runner and found no files. An expanded selection also included an older promotion module. Importing its runtime failed without WebSockets on Windows and FastMCP in the isolated Linux environment. An additional Linux run in a full environment was interrupted during import after 169 seconds. These were collection failures. We reran the 17 study modules with explicit file selection.
- For the separate numerical checks we copied the constants and first six test functions from [the existing promotion tests](../../../tests/rsi/test_lineage_promotion.py) into scratch files, loading only math, pytest and the actual promotion guard. Their 18 parameterized cases passed. The other five integration cases in that module were outside this check. No result for the full older module is claimed. A test configuration warning about asyncio mode persisted.

- The initial packaging check expected 27 files and omitted this validation record from its count. An explicit list of all 28 public files replaced that count. The list excludes identifier projections, title hashes and article data. All 32 local documentation links resolved.

This change consists solely of research documentation, archived outputs and offline reproduction scripts. There is no change to deployment, manuscript sources, default decision policies or learned model parameters.
