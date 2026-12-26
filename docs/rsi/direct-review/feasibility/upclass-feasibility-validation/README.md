# UPCLASS bibliographic feasibility

## Source and scope

Douglas Teodoro (2020), [UPCLASS: a Deep Learning-based Classifier for UniProtKB Entry Publications](https://doi.org/10.5281/zenodo.3672781), Zenodo, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The changes to the source data comprise lowercasing, publication-level grouping and the exclusions described below. Only the record metadata and its upclass_labels.tar.gz attachment were requested from Zenodo. No other attachment was retrieved. All inspection of the compressed archive used a sequential tar reader without writing its members to disk. No external code was executed. No title lookup, model call, retrieval ranking, training or evaluation was undertaken.

The [record metadata](https://zenodo.org/api/records/3672781) and [label archive](https://zenodo.org/api/records/3672781/files/upclass_labels.tar.gz/content) both returned HTTP 200. The compressed size was 27,589,770 bytes. MD5 was 0834177121b6b4f3f651a13221568aab, matching the registry. SHA-256 was f78b174f6d99b8dae68cca9b20089efc2f605733beeb08d420b1472463b49e0e. Two more record metadata requests checked the schema description and attribution. No further attachment was requested. The web viewer did not render the Zenodo metadata and several GitHub subdirectories. The local HTTP ledgers cover direct retrievals only. The GitHub REST tree request returned HTTP 403 due to rate limiting. No further GitHub REST request was made. The three public project directory listings and ten reads of public code text succeeded. Their URLs and hashes are in code_requests.jsonl.

## Identification of the columns

The labels archive has one tab-separated member of 82,345,349 uncompressed bytes, with six columns and 483,159 rows. The audit examines field two, the decimal PMID, and field six, curation categories separated by two vertical bars. It discards all other fields. The pinned [author grouping script, lines 9–12 and 67–69](https://github.com/dhteodoro/upclass/blob/9e6ac765e469078d323ab0af5e7ff0d23cc5f6cd/scripts/create_train_test.py#L9-L12) identifies the two columns. [The original encoder](https://github.com/dhteodoro/upclass/blob/9e6ac765e469078d323ab0af5e7ff0d23cc5f6cd/input/utils.py#L11-L33) lowercases each topic and uses a composite key from fields two and three. The older grouping script resets the label set on each visit to a PMID. Here the retained publication-level set is the union of its normalized row labels. This changes the unit of analysis and avoids dependence on file order. We also report the intersection of all row labels for each PMID.

## Reconciliation of raw and normalized labels

The first pass, inventory.json, counts literal spellings. Its 12 strings include Unclassified in 102,537 rows and unclassified in 9,389. The two counts can overlap. After lowercasing, exactly the 11 strings in the authors' vocabulary remain. The unclassified marker occurs in 111,459 source rows, so 467 rows contain both spellings. There are ten specific topic labels. The first independent check incorrectly compared canonical membership totals with case-sensitive totals and stopped. The ValueError is retained in fold_events.jsonl. The corrected check reproduces the raw totals independently before calculating canonical counts. Use fold_counts.json for every canonical topic count.

| Quantity | Original archive | After historical exclusion |
|---|---:|---:|
| Rows | 483,159 | 321,169 |
| Distinct PMIDs | 201,358 | 158,114 |
| PMIDs with multiple rows | 61,622 | 45,299 |
| PMIDs with differing normalized sets | 30,982 | 20,324 |
| PMIDs with both case variants | 97 | 64 |
| Literal PMID–label pairs | 366,509 | 275,011 |
| Lowercased PMID–label pairs | 366,412 | 274,947 |
| Lowercased pairs present in every row for the PMID | 296,539 | 230,813 |
| PMIDs with the unclassified marker only | 4,099 | 2,987 |
| PMIDs with both the marker and specific topics | 12,713 | 8,564 |
| PMIDs with at least one specific topic | 197,259 | 155,127 |
| PMIDs with more than one specific topic | 84,487 | 61,510 |
| Specific PMID–topic pairs | 349,600 | 263,396 |

The preceding 1,850,983-ID history contains 41,861 archive PMIDs. It includes all earlier indexed cohorts, the complete 2023 and 2022 review searches and their 600 reference lists per year. The full 11,880-ID MGI roster contributes 8,126 additional exclusions to that history. Of 2,283 archive PMIDs also in MGI, 1,383 are newly excluded. The total exclusion roster therefore contains 1,859,109 PMIDs. The retained count is 201,358 − 41,861 − 1,383 = 158,114. No title or DOI deduplication was possible from this label-only source.

The ten specific topics have retained PMID counts of 91,138, 52,785, 26,074, 22,608, 20,422, 19,509, 15,650, 12,201, 2,201 and 808 in descending order. Counts overlap. The marker alone carries no specific topic. Absence of a topic does not imply an explicit negative relevance judgment. A document-level label is a curation association, and the original records can address different aspects of the same publication. In the retained inventory, reading just the first or last row gives different labels for 17,149 PMIDs. Selecting only the last row misses part of the union for 13,925 PMIDs. Intersection leaves 4,562 PMIDs without a common topic.

## Partitions

The [official dev/test loader](https://github.com/dhteodoro/upclass/blob/9e6ac765e469078d323ab0af5e7ff0d23cc5f6cd/input/regressors.py#L24-L40) reads separate PMID lists. The label archive contains neither those lists nor a recoverable official split. Original train–test PMID overlap is unknown. A single file named for training cannot establish either presence or absence of contamination across the authors' splits.

As a feasibility calculation, fold_counts.py assigns each retained PMID to one of five new groups using SHA-256 of ASCII vf-upclass-feasibility| followed by the decimal PMID, interpreted as an unsigned big-endian integer modulo five. All records associated with a PMID stay together. The resulting counts are 31,742, 31,343, 31,907, 31,475 and 31,647, with zero pairwise PMID overlap by construction. The groups are illustrative and were never used for fitting or scoring. This check establishes capacity for publication-level partitioning only. The ten categories share publications, and related topics and duplicate publications may remain. This audit cannot establish the availability of independent expert search judgments or validate any self-improvement claim.

## Offline replay and scope of release

Run in the original audit directory with its cached compressed attachment, adjacent mgi-screening-validation folder, venus-research checkout and earlier bibliographic caches. The first command verifies local source receipts. The next two commands recompute and check the archived numeric reports. These read the original snapshots and append verification events to the local audit logs. They do not contact the network. The published logs are snapshots of the initial run.

```sh
python -E -B -S -X utf8 source.py
python -E -B -S -X utf8 inventory.py
python -E -B -S -X utf8 fold_counts.py
```

The raw report SHA-256 is 18d74d6cfd6f7487630cf20ae56511049e5fecec0deb970c0e506cb90ea9e574. The normalized report SHA-256 is 7894f210d84b916d1a5a99da01c10ae156d2a53d860d730e3e71d353f5ebb66b. Both include script fingerprints. Preserve LF line endings. A new acquisition in a separate directory can use source.py --fetch to obtain just the two permitted inputs. New receipt timestamps change the receipt digest. Compare data hashes and counts independently of the local timestamps. A new acquisition cannot reproduce the exclusion stage without the prior local identifier inventories.

Only the files named in public_manifest.json and the manifest itself are proposed for release. Private compressed source data and local snippets of the authors' source text are excluded. The schema summary, taxonomy and split loader note contain the projected vocabulary and method references. No article text, individual accession, PMID list, ranking or model response is included.
