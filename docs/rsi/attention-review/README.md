# A count-based stop for a citation forecast

The [plan](COUNT.md) specified three populations of at least 24,000 publications each, before sampling a common metadata budget. The third population had only 19,993 records. No study identifier, article, citation trajectory, model response or result of the proposed forecast was collected. The [identifier plan](IDENTIFIERS.md) was written during counting and never activated. It imposed the same 24,000 threshold after additional exclusions. Only the feasibility of sampling was evaluated.

| Title vocabulary | Sum of sixteen annual counts | Union over 2003 through 2018 | Required before exclusions |
|---|---:|---:|---:|
| Receptor or receptors | 276,874 | 242,964 | 24,000 |
| Kinase or kinases | 93,372 | 82,761 | 24,000 |
| Collagen or collagens | 23,161 | 19,993 | 24,000 |

The [search ledger](tally.jsonl) preserves all 51 successful requests with retmax zero. We checked the literal fields, types, language, dates and operators in each translation. The [unions](counts.json) are server counts. Annual queries can overlap. There was no enumeration or independent enumeration-based verification of the unions and there was no pooling across topics.

## Interface diagnostics

Before planning the study, we checked the [NIH interface](https://support.icite.nih.gov/hc/en-us/articles/9513563045787-Bulk-Data-and-API) using its three published examples. The [first check](INTERFACE.md) could not identify the inner fields of the annual citation objects. The [second](SCHEMA.md) rejected the year-to-list assumption. This local validation failure is retained in [the second receipt](schema.jsonl). The [third](ORIENTATION.md) found a mapping from citing publication number to publication year. The example responses had identical digests. A separate publication-year lookup reproduced the complete mapping. The three examples and their incoming citations contributed 82 private exclusion fingerprints. The public diagnostics contain no individual links, yearly breakdowns or paper text. No model calls or model tokens were used.

Use Python 3.12 or newer with LF line endings in this directory to run the public checks. No network or private identifiers are required.

```
python -B -S -W error tally.py --verify
python -B -S -W error verify_counts.py
python -B -S -W error -m unittest discover
```

The raw API bodies were discarded. The checks reconstruct the requests for the count study and the first three interface inspections, reconcile the projection receipts and confirm the decision to stop. The direct publication-year lookup used the private set of incoming citations. Its response and agreement flags are committed in the receipt. The identical example digests are repeated checks of one source, not independent sampling units.
