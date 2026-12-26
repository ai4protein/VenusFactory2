# Publication overlap with earlier studies

The exclusion set covers 1,382,087 distinct PubMed identifiers retained in earlier article inventories. We compared them with all 163,289 distinct identifiers in the [RELISH v1 archive](https://ndownloader.figshare.com/files/14376173), before any title filter. Each response contributes its complete list of candidate identifiers. The assignment of ratings to articles plays no role in this calculation.

| Earlier inventory | Distinct PMIDs | Also in RELISH |
|---|---:|---:|
| [BioASQ source](../attribution-study/sources.md), including all questions, reference lists and candidates | 704,111 | 14,967 |
| [SYNERGY+](../screening-study/sources.md), including ineligible reviews | 317,878 | 3,135 |
| [CLEF 2017–2018](../screening-study/external/sources.md) and [2019](../screening-study/calibration/sources.md), all judgment pools | 333,298 | 1,747 |
| Earlier Europe PMC inventories and seven follow-up article tables | 59,017 | 426 |
| Union | 1,382,087 | 19,710 |

RELISH contains 3,278 records for 3,194 distinct seed articles and 161,184 distinct candidates. Of these, 294 seed IDs and 19,538 candidate IDs occurred in earlier inventories. Some articles have both roles and the prior sources also overlap. Adding the separate overlap counts overstates the number to exclude. Counts here describe the entire archive. The eligible protein literature sample may have fewer matches.

## Coverage and limits

The [implementation](../../../scripts/evidence_lab/relish_exclusions.py) normalizes positive numeric identifiers to decimal strings without leading zeros. It checks the full BioASQ release, including 53,062 distinct reference and 686,669 distinct candidate IDs across 5,486 questions. The SYNERGY+ list combines labels and work archives across all 119 reviews. The CLEF content judgment files contain the union of identified articles from the corresponding abstract and ranking files, including all four domains in 2019.

The three historical JSONL samples contributed 26,563, 2,932 and 3,722 PMIDs. The seven CSV tables contributed 25,800 additional IDs. These article inventories cover the observations retained in earlier studies. Search responses outside the retained inventories are not fully recoverable. Identifier matching can miss alternate versions with different or absent PMIDs. It cannot exclude conceptual overlap, prior model training or unrecorded access. The resulting set is a lower bound on previous exposure.

## Verification

In [exclusions.json](exclusions.json), entries under `excluded` are sorted SHA-256 digests of individual canonical decimal PMIDs without a newline. They are public identifiers and hashing them offers no confidentiality. The inventory digests cover ascending numeric IDs, one per line with a final LF. The exclusion digest covers the lexically sorted hashes, one per line with a final LF. Only the identifiers shared with RELISH are represented individually.

Run the following from the repository root to check the pinned RELISH archive and recover the exact published intersection without any legacy inputs.

```sh
python -B -S -m scripts.evidence_lab.relish_exclusions ../memory-validation
```

To reconstruct the intersection from the prior inventories, supply the parent of the historical directories as the second path.

```sh
python -B -S -m scripts.evidence_lab.relish_exclusions ../memory-validation --rebuild ..
```

The full check requires the BioASQ files in `screening-validation/elicit`, the six CLEF content judgment files and `synergy_excluded_pmid.txt` in `screening-validation/clef-external`, plus the three sibling JSONL records files named in the manifest. These paths are relative to the historical parent. The seven CSV files are relative to the repository root. The full SYNERGY+ PMID list can be regenerated with [screen_exclusions.py](../../../scripts/evidence_lab/screen_exclusions.py). The sibling historical samples are local and are not bundled with the repository.
