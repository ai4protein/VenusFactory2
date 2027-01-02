# Why the biochemistry and biophysics intake stopped

The [original protocol](https://github.com/ai4protein/VenusFactory2/tree/04c175428f57941cb7153bdaf214403d0e1f1698/docs/rsi/revision-alerts)
required a unique record for each preprint DOI and version number.
The version index rejected this intake before historical matching or
allocation. No model request was made. No evaluation outcome or performance
score was computed. The earlier numerical rehearsal used invented inputs.

## Checks on the failed frame

The bioRxiv API returned 26,977 rows in 919 pages across 44 quarterly
subject listings. One request received HTTP 503. Its retry succeeded.
The [collection record](first_collection.json) includes the failed request.
A second pass reproduced the same page and manifest digests.

The rows contained 26,967 distinct DOI and version pairs. Ten pairs
occurred twice. Both appearances of each pair were on the same page.
The retained fields for each repeated pair were identical. There were
no repetitions between pages. The archive holds a projection of the
metadata. Equality here does not establish equality of the full records
or explain why the service returned them.

| 2020 quarter | Biochemistry | Biophysics |
| --- | ---: | ---: |
| January through March | 3 | 2 |
| April through June | 1 | 1 |
| July through September | 0 | 3 |
| October through December | 0 | 0 |

No other quarter contained a repeated pair. Removing the ten extra rows
would have changed a planned exclusion after collection. We retained the
[failed uniqueness check](first_frame.json) and excluded the entire frame
from subsequent testing. The [recount](first_frame.py) used all rows,
including ineligible records and repetitions, to construct an inventory
of 186,870 distinct title and DOI keys. These are matching aliases and
can exceed the number of papers. Only the count and digest are public.

A separate intake must screen against this inventory in addition to the
22 earlier inventories. Its sample definition and treatment of incomplete
and repeated records must be fixed before the new period is queried.
No subject from this intake can serve as a replacement evaluation field.

Run the following from the repository root to verify the published
counts and the stop decision without the private index.

```bash
python -B -S docs/rsi/revision-alerts/first_frame.py
```
