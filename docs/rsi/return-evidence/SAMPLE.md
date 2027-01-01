# Which abstracts entered the comparison?

The [calendar sample](CALENDAR.md) drew twice a month from 2016 through 2025. The [240 date listings](enumeration.json) contained 78,740 MED records. No publication number recurred across dates. The monthly cap of 240 records left 28,545 for screening. All 397 [metadata batches](received.json) were recovered, with no missing record.

## Eligibility

The first applicable reason in the [prespecified order](PAIRING.md) excluded 6,939 records for field, notice or text criteria, two for duplicate identities, and 12,674 for matches in earlier inventories. Of these field and text exclusions, 5,386 lacked an eligible keyword list. The [screening table](sampling.json) also gives counts using each reason separately. The overlapping counts include 5,650 records without eligible keywords. The last column below counts records that met at least two exclusion criteria. The year is the first publication year used to select the record.

| Year | Listed | Reviewed | Eligible | Multiple reasons |
| --- | ---: | ---: | ---: | ---: |
| 2016 | 6,515 | 2,880 | 222 | 1,621 |
| 2017 | 7,726 | 2,880 | 308 | 1,481 |
| 2018 | 5,996 | 2,768 | 149 | 1,691 |
| 2019 | 7,777 | 2,798 | 624 | 1,034 |
| 2020 | 8,695 | 2,880 | 933 | 741 |
| 2021 | 8,342 | 2,880 | 837 | 803 |
| 2022 | 7,907 | 2,880 | 746 | 810 |
| 2023 | 8,490 | 2,880 | 1,162 | 509 |
| 2024 | 7,241 | 2,819 | 1,861 | 186 |
| 2025 | 10,051 | 2,880 | 2,088 | 156 |
| Total | 78,740 | 28,545 | 8,930 | 9,032 |

The last two years account for 20.0% of screened articles and 44.2% of eligible articles. The study describes the resulting sample. The exclusions and sampling of dates limit generalization across publication years.

The original [identifier response](IDENTIFIERS.md) included additional alias fields. Screening later stopped on [missing entries](KEYWORDS.md) in keyword lists and on a [name conflict](IMPORTS.md) between the current and historical readers. Replaying the same responses with the corrections gave the same screening and assignment digests twice. No article was added to replace an exclusion.

## Pairing and independence

Of 8,930 eligible records in 2,074 journal groups, 1,394 lacked a partner and 1,914 were beyond the six-pair cap. This left 2,811 pairs. The quotas and two-pair cap within each fitting or teaching group left 980 of these pairs unused. All 1,831 assigned pairs had distinct articles, and each of the 1,158 assigned journal groups contributed to only one role. The two [assignment implementations](allocation.lock) agreed on every pairing, order, journal group and author flag.

| Role | Pairs | Journals | Within-pair match | Match to prior studies | Match to current learning | Retained pairs | Retained journals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fitting | 15 | 8 | 0 | 11 | — | — | — |
| Teaching wave 1 | 384 | 205 | 10 | 298 | — | — | — |
| Teaching wave 2 | 384 | 206 | 15 | 319 | — | — | — |
| Indexed keywords | 524 | 369 | 14 | 363 | 372 | 130 | 123 |
| Title | 524 | 370 | 10 | 357 | 365 | 137 | 125 |

The primary assessments retain every assigned pair. In the sensitivity analysis, matches of surnames and initials to either [earlier assignment](HISTORY.md) or to the current fitting and teaching articles remove the entire pair. The two matching criteria overlap for 341 keyword pairs and 335 title pairs. The remaining samples exceed the minima of 24 pairs and 12 journals apiece. Common surnames can match different authors. No exclusion rests solely on an author shared between the two articles of a pair. The checks do not rule out exposure during model pretraining.

The [two assessments](MEASUREMENT.md) use different journal groups and reference fields. Both use the same teaching pool and writers. Agreement between assessments would describe transfer within this study. Each [teaching check](TEACHING.md) and the [comparison of examples](SELECTION.md) must be evaluated separately before editing.
