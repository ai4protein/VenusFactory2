# Availability of longitudinal assessments at eLife

At most **3,714** manuscript identifiers could link a Reviewed Preprint to a published article in this snapshot. A comparison of the first two Reviewed Preprint versions could include at most **3,898** identifiers. The two comparisons share 3,589 identifiers. They cannot serve as independent replications.

## Enumeration

We enumerated the Git trees at [eLife XML commit 3047fb5](https://github.com/elifesciences/elife-article-xml/tree/3047fb5c159447c04242a5675d74024d6fa4678a) without retrieving file contents. The publisher separates Reviewed Preprints from journal articles. The article directory includes both traditional publications and Versions of Record. We grouped paths within each directory by numeric manuscript identifier and counted version numbers separately. A match requires the same numeric identifier across directories. The version number has meaning only within its own directory.

| Quantity | Count |
|---|---:|
| XML paths in both directories combined | 41,951 |
| Journal article paths | 32,263 |
| Distinct article identifiers | 19,811 |
| Reviewed Preprint paths | 9,688 |
| Distinct preprint identifiers | 4,982 |
| Identifiers with a first version in each directory | 3,714 |
| Preprint identifiers without an article match | 1,268 |
| Preprints with versions 1 and 2 and an article match | 3,589 |
| Preprints with versions 1 and 2 and no article match | 309 |

All 4,982 preprint identifiers had consecutive versions beginning at 1. The numbers with one through five versions were 1,084, 3,148, 696, 50 and 4, respectively.

## Interpretation

The [editorial assessment framework](https://elifesciences.org/about/elife-assessments) distinguishes strength of evidence from significance. The [publisher's parser](https://github.com/elifesciences/elife-tools/blob/57ca03cabd886a496b4e7c4328b8c12dbdf8f499/elifetools/parseJATS.py#L3761-L3779) permits multiple terms per dimension. In a [separate publisher analysis](https://elifesciences.org/inside-elife/e9d530fc/the-elife-model-comparing-elife-assessments-across-revisions), 2,918 first Reviewed Preprints through 2024 yielded 2,051 eligible pairs after excluding 516 without a Version of Record by the end of 2025 and 351 with multiple strength terms. Restricting analysis to finalized articles can select for authors who choose to finalize. A change in expert assessment does not establish the effect of a Scientist decision.

These inventory counts cover all fields at a single publisher. File paths alone cannot establish version equivalence, assessment availability, protein relevance, independence from earlier cohorts or statistical power. Any subsequent study would need to keep all versions of a manuscript together and test for overlap before splitting cohorts. No article, assessment or model output was read in this enumeration.

## Reproduction

Run from this directory with Python 3.10 or later and a local Git repository containing the pinned commit and its trees. The Git command needs no article contents. The Python script reads path names on standard input and emits only aggregate counts and provenance.

```sh
git -C /path/to/elife-article-xml ls-tree -r --name-only 3047fb5c159447c04242a5675d74024d6fa4678a -- articles preprints | python -B -S peer_inventory.py
```

The [script](peer_inventory.py) checks the SHA-256 digest of all XML paths sorted in ASCII order, with one LF after each path. The expected digest is `1e9d78aca38585009fd1e65849b9586c767495e4f5a3e2f9d9892b2043e154c2`. This check verifies the path list only.
