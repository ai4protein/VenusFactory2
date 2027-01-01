# Too few independent preprint revisions for a test of learning

The [sampling plan](INTAKE.md) required at least 1,280 works across seven groups. The 1,213 eligible works left a shortfall of 67. **All seven groups fell below their minimum.** We stopped before measuring changes to titles or bylines, fitting forecasts or requesting any policy revisions. This study provides no estimate of learning. There were no model requests or model tokens.

## What limited the sample?

The [version file](source.json) contained 86,083 rows for 35,992 deposit identifiers. One identifier occurred twice at version 1. The other 35,991 occurred once each at version 1. This accounts for the 35,993 first-version rows. After basic checks and removal of duplicate aliases, 3,029 works qualified by topic. Matches to earlier inventories then removed 1,751 works. Taking one work per corresponding author key removed a further 65.

| Reason | First applicable | Any occurrence |
| --- | ---: | ---: |
| Version history | 230 | 230 |
| Date order or window | 275 | 391 |
| Required fields | 38 | 38 |
| Notice in the title | 97 | 99 |
| Title outside the topic | 32,321 | 32,928 |
| Shared article alias | 2 | 22 |
| Match to an earlier inventory | 1,751 | 10,226 |
| Repeated correspondent key | 65 | 65 |
| Retained | 1,213 | — |

The first numerical column partitions 35,992 deposits. Reasons in the second can overlap. The check for repeated correspondents applies only to otherwise eligible works. The [full counts](intake.json) distinguish all 14 historical sources. An identity match can refer to a paper previously screened and never used to teach or evaluate a model.

## Assignment by the date of version 2

| Group | Works | Exact protein term | Dates | Minimum | Shortfall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fitting | 243 | 137 | 205 | 256 | 13 |
| First wave | 121 | 56 | 79 | 128 | 7 |
| Second wave | 125 | 60 | 80 | 128 | 3 |
| Third wave | 118 | 56 | 77 | 128 | 10 |
| Fourth wave | 121 | 62 | 69 | 128 | 7 |
| Title assessment | 243 | 138 | 199 | 256 | 13 |
| Byline assessment | 242 | 133 | 204 | 256 | 14 |

The exact term column counts titles with the word *protein* or *proteins*. It is a subset of the group. Works sharing a date stayed together across the fitting, teaching and assessment periods. The two assessments would have used different works from the same period.

## Reproduction

Two parsers agreed on all fields. The separate [eligibility and assignment check](version_check.py) matched the [first implementation](versions.py) on exclusions, order and counts. The [first attempt](INVENTORIES.md) stopped on a naming collision before grouping. A second full pass with the [repaired source labels](intake_names.lock) reproduced the ordered membership digest and the public counts. Repeating the historical overlap search requires the original local identity inventories. Counts alone cannot recover these identities.

From this directory, the following tests run with the Python standard library and synthetic records and the public counts.

```bash
python -B -S -m unittest test_intake test_inventory test_check_sample
python -B -S check_sample.py
```

Use [the recorded count summary](intake.json) and the [public reader](check_sample.py) to verify the allocation arithmetic and stopping decision without article data.
