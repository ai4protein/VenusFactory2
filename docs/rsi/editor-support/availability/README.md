# Availability of independently curated citation lists

## A question-count constraint

[Mottin and colleagues](https://academic.oup.com/database/article/doi/10.1093/database/bax040/3866793) report a collection spanning 300 protein topics. We checked supplementary tables 4-a and 4-b from the [archived supplement](https://pmc-oa-opendata.s3.amazonaws.com/PMC5502361.1/bax040_Supp.zip). Their curation process records selected articles. Absence does not label a paper irrelevant.

Pooling by anonymous question number yielded 291 represented numbers. The source files may have missing topics. We did not inspect the protein index to resolve omissions or confirm individual mappings across categories. Within each file a row of the projected table links an article identifier to a question. The two projections share 1,526 question and article pairs. All pooled calculations assume that the two question number systems coincide.

| Count | 4-a | 4-b | Union |
|---|---:|---:|---:|
| Question numbers represented | 281 | 290 | 291 |
| Distinct question and article pairs | 4,044 | 5,862 | 8,380 |
| Distinct articles before exclusions | 3,121 | 4,387 | 6,211 |
| Pairs removed by prior identifier | 2,959 | 4,198 | 5,943 |
| Further pairs removed for sharing across questions | 476 | 784 | 1,139 |
| Retained pairs | 609 | 880 | 1,298 |
| Questions with at least one retained pair | 179 | 194 | 220 |
| Questions with at least nine retained pairs | 15 | 22 | 47 |

The exclusion history included 2,191,089 article identifiers and 1,938,631 normalized title hashes. It includes both retained and discarded records of previous sources where available and the candidate identifiers and available titles of the [reserved literature inventories](../../decision-signal/availability/README.md). We did not access their relevance grades. Across the unfiltered archive, 1,577 articles belonged to more than one question. All 1,298 remaining identifiers yielded an available title hash. None met the additional exclusion criteria for duplicate titles. Alias and near-duplicate errors remain possible.

## Dependence

Form a graph over questions, linking any two with a shared publication before exclusions. The largest of the 20 components contains 272 of the 291 represented questions. Keep these components intact when filtering. With at least one remaining article, 211 of 220 eligible questions belong to the largest component. Requiring at least six leaves 66 questions, all within a single component. Requiring at least nine, eighteen or thirty-six leaves 47, 12 or 5 questions respectively, also in one component.

This conservative rule can join two otherwise distinct questions through an excluded topic. It does not estimate a correlation or imply that retained records still overlap. The pooled archive cannot supply separate development and evaluation components with nine selected citations per question under the [planned split](PROTOCOL.md). It also lacks explicit rejection labels. We left the collection unscored. No retrieval policy was selected or tested with these references.

## Sensitivity to linkage

The single component depends strongly on the definition of related questions. After seeing the initial counts, we repeated the graph calculation with a link requiring a minimum overlap relative to the smaller of the two original citation lists. These [additional calculations](sensitivity.json) do not change the initial rule. The same 47 questions with at least nine remaining articles enter every row.

| Required original overlap | Components using all questions | Largest eligible group | Direct links among 47 | Components using only 47 |
|---|---:|---:|---:|---:|
| Any | 1 | 47 | 223 | 2 |
| At least 10% | 8 | 40 | 21 | 29 |
| At least 20% | 36 | 6 | 5 | 42 |
| At least 50% | 46 | 2 | 1 | 46 |

An alternative that repeatedly keeps the least connected remaining question and removes its neighbors can retain 17 of 47 with no directly shared original article. This is a feasible subset size. It gives neither the maximum size nor a count of independent effects. A weaker definition of overlap could support a future comparison if justified before choosing test data. No such change was made here. The [sensitivity script](sensitivity.py) uses the verified local projections and never requests additional data.

## Reproduction scope

The [aggregate counts](counts.json) and [acquisition log](events.jsonl) contain no article identities or relevance assignments. The first four requests checked the archive listing, member sizes, projected field types and headers. The next request extracted the two identifier columns. Two metadata requests used the [earlier hashing procedure](../../decision-signal/availability/title_keys.py). All projections remain local. The [implementation](projection.py) restricts archive access to those two tables.

From the repository root, the following public check verifies the event sequence, recorded digests and aggregate arithmetic.

~~~sh
python -B -E -S docs/rsi/editor-support/availability/check.py
~~~

With the local archive projections and historical inventories present, add `--cached` to replay exclusions and counts through a [separate graph and set implementation](independent.py). This check verifies the digest of the identifier projection. The archive byte checksum was calculated during acquisition. Public counts alone cannot establish the original metadata or resolve topic identities.
