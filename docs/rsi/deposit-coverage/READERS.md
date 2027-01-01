# Version conflict in the first historical screen

The [original program](https://github.com/ai4protein/VenusFactory2/tree/acf7e49012981d2418cc69e3439921c673509c2e/docs/rsi/deposit-coverage)
stopped in the historical reader's `prepare` call with exit code 1.
[Its inputs](allocation.lock) and [the collection](intake.json) remain fixed.
The local failure log has SHA-256
`9cb4e078f62260ad286f9dd0883ff39b8e626f40d59d7f9c798858b6c6000596`.

The module that read the earlier journal assignment also imported a forecasting
implementation. When the archived study then loaded its own program, Python
resolved the package in the current source tree. The archive requires its
own version and rejected the import. No Crossref screening assignment or
outcome file existed at that point.

The [metadata reader](deposit_history.py) now reads the earlier assignment
and checks identifiers, disjointness, source hashes and group sizes without
importing a forecasting program. The archived reader retains its own
source check. The [revised lock](allocation_readers.lock) requires the same
collection, earlier inventories, field definitions, eligibility checks,
journal grouping and assignment tests. We used the original saved responses
for the second attempt.

In the first isolated import test for the new reader, the module could not
locate the earlier metadata code unless the collection module was imported
first. The failed test log has SHA-256
`ac1ca54fd39100815d9785be3251d26bcbc25c2d0713891c6787177f393a07c2`.
The reader now resolves the study folder on direct import as well.
