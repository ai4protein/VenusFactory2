# Sensitivity to the reuse of candidate articles

This secondary analysis was designed after seeing candidate overlap in the initial inventory and before scoring the new comparison. It uses the [same frozen release and grouping](sources.md). The primary analysis remains unchanged.

## Exclusion rule

Use all 316 families occurring only through 2018, including all their selected questions. Collect every normalized PMID, DOI and nonempty title in both their full reference lists and their original 200-candidate pools. Exclude the 13 families present in both periods from both sides. For each question in the 241 families occurring only in 2019–2025, remove every candidate matching at least one earlier alias of the same type. Apply exclusions directly against the fixed earlier set, without expanding it through later records.

This deliberately conservative match removes title collisions even when persistent identifiers disagree. References to earlier candidates may also occur in the later gold lists. Flag those references and retain the full original denominator. No later question is dropped. Preserve the original relative order of the surviving candidates within each later pool, compress ranks and recompute all nine methods, including BM25 statistics and fusion ranks. Inspect at most 20 surviving positions per method. Every method receives all survivors when fewer than 20 remain. Empty pools yield nine zero counts. No replacement comes from outside a question's original list.

The procedure prevents direct matches to earlier aliases in the remaining candidate pools. It cannot detect publications whose recorded identifiers and titles differ across occurrences. It also changes the pool available to every method and may remove recoverable references. Any change in performance can reflect those changes in task difficulty.

## Audit and reconstruction

The [implementation](../../../scripts/evidence_lab/attribution_overlap.py) verifies source hashes and family membership, reconciles removed and retained positions, and checks all remaining aliases against both earlier sets. The aggregate output keeps only later questions, using their original topic and family keys.

- Early alias counts separate unique reference and candidate aliases, their intersection and their union by field.
- Flagged references and removed candidates count occurrences. The three source categories are mutually exclusive. A match to both sources may involve different aliases. Field combinations describe the exact set of matching fields per occurrence.
- The question counts distinguish overlap in reference lists alone, candidate lists alone, both or neither. The remaining pool histogram records all questions, including any with fewer than 20 candidates.

```sh
python -B -S -m scripts.evidence_lab.attribution_overlap --build ../screening-validation/elicit
```

The command writes `purged.json` once or checks a new reconstruction against the existing aggregate. It does not read the primary outcome file, generate new proposals or make any API requests.
