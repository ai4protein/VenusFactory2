# Verification of the review inventory

## Public checks without a network connection

Use Python 3.12 or later from this directory in a checkout of the repository.

```sh
python -B -S -m unittest test_public
python -B -S planning.py
python -B -S verify.py
```

The checks read the two public CLEF screening flows from [2017 and 2018](../screening-study/external/cohorts.json) and [2019](../screening-study/calibration/cohort.json), the dated source receipts and the aggregate reports. They verify protocol hashes, hierarchy of counts, candidate accounting, retry spacing, response hashes, publication coverage and the final stopping decision. These checks cannot authenticate the original external classifications or establish the absence of all historical overlaps.

For independent reconstruction of the two original pools, supply the 466,689,365-byte main ZIP from [Mendeley Data, version 1](https://data.mendeley.com/datasets/7sgmg89zb6/1). Do not supply the manual search archive. The script verifies the archive hash, reads the five CSV members in memory, checks the global list-role totals and computes family counts and connected components by pairwise intersection and graph traversal. It emits only aggregate counts.

```sh
python -B -S rebuild_pool.py /path/to/20240827_Systematic_Review_Data.zip
```

## Original-host checks

The [collection code](collection) preserves the scripts used during acquisition, including the initial failed directory inspection. Its relative paths describe the original **working directory**, outside the checkout. The parent workspace contains the checkout as `versions-study`, the historical inventories, and `lag-validation`. The latter contains `blind_public_source` and `review_catalogue` as siblings. The scripts in `collection`, the six original plans and [book-record amendment](BOOK.md), and the locally retained receipts and projections were in `review_catalogue`. The projections include public identifiers and hashes, which remain potentially identifiable. They are not distributed here. No clean checkout alone can reconstruct all exposure checks.

The original-host checks use the retained, unmodified files. In `review_catalogue` run

```sh
python -B -S -m unittest discover
python -B -S lookup.py --check
python -B -S recheck.py --finish
```

The last command compares verified inputs to saved reports and writes only reports absent from the working directory. It does not fetch records. From this study directory `python -B -S export_log.py /path/to/review_catalogue` checks the public receipt projections. The archive, identification lookups and historical reference lists are separate from the public release. The public record excludes candidate words, individual study decisions and identifying addresses. Earlier history checks are described in [the indexing study](../learner-revision/REPLAY.md).

## Failures and changes during collection

1. The initial directory script computed archive member positions relative to the downloaded central directory. Its range guard stopped the first member lookup. [The corrected version](collection/schema_offsets.py) adds the starting byte offset and checks all member boundaries. This failure occurred locally before another HTTP request.
2. The first GitHub notebook scan did not recover any category mapping. A second inspection verified the same source hash. The example refers to a label column. The list-role screen separately requires exact agreement with all three published totals.
3. The initial public staging check rejected five single-line JSON summaries with Windows line endings. The staged copies use LF. Canonical JSON values were unchanged. The original plans retain their exact digests.
4. One [metadata batch](BOOK.md) contained book entries. After HTTP success the journal-only decoder stopped. The compatibility reader accepted book identifiers for exposure accounting, marked books ineligible, and confirmed the identical response hash on retry. The original failed entry is preserved. Six book records occurred in the initial complete terminal projection.
5. The first independent review initially assumed fixed batches of twelve. Reconstructing the actual batch sizes from the receipts, including shorter batches under the URL limit, reconciled both pool and projection digests. The second calculation also reproduced the historical title exclusions, all three first-pass conditions, the 7,219-identifier union and the 460-identifier difference between total and terminal search coverage.
6. The stricter identity protocol was added during retrieval. The primary screen remains in [the first report](optimistic.json). No candidate excluded at that stage can re-enter the study during the [second check](identity_recheck.json).

No model was invoked for bibliographic acquisition, filtering or these numerical checks. There are no writer token receipts for the inventory. This cost statement does not include software development or other studies.
