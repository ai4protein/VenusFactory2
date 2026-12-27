# Shared citation fields in the historical inventory

Courtesy of the U.S. National Library of Medicine. This snapshot is historical and may not reflect current records. No endorsement is implied.

The second transfer matched the original 96,829,048 compressed bytes and the digest of all unique publication numbers. We reconstructed connected components using co-listings in the publication column, following the [exclusion plan](COMPONENTS.md). We did not interpret any other field. The largest component contained 210 numbers. Of 1,075,083 numbers, 1,074,742 appeared only in singletons after deduplication.

| Overlap of non-singleton components | Components | Numbers | Additional exclusions |
|---|---:|---:|---:|
| Historical inventory only | 55 | 120 | 19 |
| Survey only | 0 | 0 | 0 |
| Both | 3 | 217 | 44 |
| Neither | 2 | 4 | 0 |

Direct removal of the 314,513 previous numbers and all 36,000 survey numbers would leave 724,570. Removing a further 63 by shared fields gives **724,507** in 724,505 groups. Any later allocation must preserve both remaining pairs. The [aggregate receipt](components.json) includes a digest of the retained roster. This result is a constraint on future sampling. It gives no assurance about alias, venue or conceptual independence. The count predates subject, venue and metadata checks for the remaining candidate pool.

Use `python -B components.py` in the source environment to verify the saved components, sample and commitments. Independent extraction requires the identical compressed snapshot and is not guaranteed from a changing live URL.
