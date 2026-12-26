# Sources and local verification for the screening study

## Data and attribution

The source is the ASReview [SYNERGY+ v4.0 release](https://github.com/asreview/synergy-dataset/releases/tag/synergy_plus_v4.0), pinned to [commit d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f](https://github.com/asreview/synergy-dataset/tree/d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f). The [project documentation](https://github.com/asreview/synergy-dataset#attribution--license) identifies the dataset and OpenAlex metadata as CC0 1.0. See the [repository license](https://github.com/asreview/synergy-dataset/blob/master/LICENSE), the [CC0 1.0 dedication](https://creativecommons.org/publicdomain/zero/1.0/) and [individual review attributions](https://github.com/asreview/synergy-dataset/blob/master/ATTRIBUTION.md). This study keeps the source archives local and excludes article titles, abstracts and eligibility text from its public files.

The maintainers recommend citing van der Kuil T, Westerbeek E, de Bruin J, Fang Q and van de Schoot R (2026), *SYNERGY+: A Large-Scale, Curated Benchmark Dataset of Expert Screening Decisions for Systematic Reviews*, [Zenodo preprint](https://doi.org/10.5281/zenodo.23687208). Cite the release separately to identify the data version.

## Scope

The pinned source contains 119 review directories. Each supplies `labels.csv`, `metadata.json` and one or two compressed OpenAlex work archives. The 121 ZIP files account for 1,450,750,754 of the 1,495,180,702 bytes across the 359 files. The study manifest records the SHA-256 of each file under `reviews[review].sha256`. These are local digests of the pinned files. The original acquisition also checked every ZIP member against its CRC.

The label files contain 494,338 review–record pairs and 464,810 distinct OpenAlex identifiers. All rows carry a binary final inclusion label. Nonempty identifier counts are 494,338 for OpenAlex, 453,435 for DOI, 108,699 for PMID and 92,115 for Lens. These counts describe raw rows before eligibility filters. Review metadata totals 494,569 records, 231 more than the label files. Use the actual labels and matched work records for sample accounting. Article identifiers can recur across reviews, and inclusion decisions belong to a particular review.

The [upstream overview](https://github.com/asreview/synergy-dataset#synergy-dataset) describes a filtered benchmark. The [ASReview reader](https://github.com/asreview/synergy-dataset-py/blob/main/synergy_dataset/base.py) checks open access, a cleaned abstract and minimum inclusion counts. For this study, consult [the local selection code](../../../scripts/evidence_lab/screen_corpus.py) and [the frozen manifest](corpus.json) for the exact retained sample.

## Acquisition history

The public GitHub release and raw files at the pinned commit provided the data. The GitHub API returned HTTP 403 on the latest-release, tag-list and recursive-tree requests. The data tag did not contain the root documentation or index files checked during discovery. The alternative DataverseNL endpoint for [the official dataset](https://doi.org/10.34894/DDCVCV) failed local TLS certificate verification and a separate request timed out. These discovery requests are separate from file retrieval.

The file log records seven unsuccessful attempts across three files. A 3,000,000-byte limit rejected each of two large label files three times. Their final sizes were 3,142,466 and 5,930,484 bytes. Both were retrieved under an 18,000,000-byte cap. One archive request for `Kerschbaumer_2022/works_1.zip` timed out and succeeded on retry. No requested files remain missing.

## Reproduction

Use a private directory outside the checkout. From the checkout root, verify an existing copy without network access or writes.

```sh
python scripts/evidence_lab/fetch_screen_archives.py --verify-only ../private-screening/raw
```

To restore missing files in a separate directory, run the following command on a filesystem with hard-link support.

```sh
python scripts/evidence_lab/fetch_screen_archives.py ../private-screening/restored
```

The script validates the pinned release and file map before reading the archives. It downloads missing files directly from the fixed commit, checks each digest before publishing and stops on an existing mismatch. It never extracts or executes downloaded content. A full copy requires about 1.5 GB of free space.
