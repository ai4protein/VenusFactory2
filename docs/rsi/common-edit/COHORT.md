# Separation of the new article sample

The [ten annual queries](FRAME.md) supplied 800 distinct publication numbers per year. The [retrieval record](recovered.json) contains 162 metadata requests. The original five server errors remain in that record. Three complete requests returned 100 articles each and the remaining 154 returned 50 each. All 8,000 numbers were present. Enumeration year refers to the PubMed publication-date filter.

## Attrition

The [sampling table](sampling.json) counts the first applicable exclusion for each article. Some records met more than one exclusion. These counts refer to bibliographic screening before any evaluation, separate from the number of model assignments in earlier retrospective studies.

| First applicable exclusion | Articles |
| --- | ---: |
| Correction, editorial or other excluded notice | 179 |
| Inadequate title | 67 |
| Missing eligible publisher keywords | 2,240 |
| Fewer than 80 distinct abstract words | 232 |
| Website catalogue references | 3 |
| Earlier catalogue inventory | 1,299 |
| Earlier second input inventory | 1,093 |
| Additional historical inventory | 809 |
| References in the citation study | 30 |
| Eligible | 2,048 |

There were 3,149 records with multiple flags. For example, twelve records matched website catalogue keys. Nine had already failed an earlier criterion. Excluding only the articles used in previous scores would not enforce the historical inventory restriction.

The 2,048 eligible articles belonged to 681 journal groups. Within-group pairing left 500 unmatched articles. Capping journals at six pairs excluded 464 further articles. Of 542 pairs, 47 were unused because their journals supplied teaching material. This left 495 pairs in 296 journal groups. Two allocation procedures [reproduced](allocation.lock) the order, assignment and author sensitivity. The assignment order digest is `91f6b31a5deefb8c6b4a78dc8147770f1f8f53076f355b2e82f8e6abe54e7a92`.

| Role | Pairs | Journal groups | Pairs without a teaching or previous author match | Remaining groups |
| --- | ---: | ---: | ---: | ---: |
| Fitting | 15 | 10 | — | — |
| First teaching wave | 24 | 16 | — | — |
| Second teaching wave | 24 | 17 | — | — |
| Publisher keyword assessment | 216 | 126 | 64 | 55 |
| Title assessment | 216 | 127 | 72 | 54 |

The [author sensitivity](ELIGIBILITY.md) removes 152 and 144 pairs from the two assessments. Surname and initial matching can merge names of different people and miss variations in the same name. Eight pairs in the first assessment and ten in the second share a key between the two members of the pair. The sensitivity removes matches with teaching and the previous 301 pairs. It does not remove within-pair matches by definition. The two assessments use disjoint journal groups. They share writing histories.

## Calendar composition

| Enumeration year | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Eligible articles | 48 | 34 | 45 | 110 | 210 | 213 | 243 | 326 | 357 | 462 |
| Keyword targets | 4 | 3 | 6 | 14 | 19 | 16 | 27 | 41 | 41 | 45 |
| Title targets | 4 | 4 | 4 | 14 | 21 | 24 | 33 | 38 | 23 | 51 |

Equal initial sampling by year yielded more recent articles after exclusions. A target can precede its paired article. The target was later in 84 keyword pairs and 102 title pairs. Publication order did not determine the two roles. The design studies transfer across articles within a journal group. It cannot establish performance on future scientific publications. The availability of enough pairs and journals is one of several requirements before requesting any new edit.
