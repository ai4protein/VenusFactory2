# An insufficient paired sample

The two-source design failed its [feasibility conditions](PAIRS.md). We did not request a model, inspect the annotation performance of a candidate, move a pair to another role or change a sample-size condition. The software tests of the [review procedure](../../../src/agent/scientist/evidence_lab/review_authority.py) used constructed integers. They measure implementation correctness only.

## Independent article identification

The [first service](public_links.py) returned 256 of 256 pages. Its 5,445 result entries include nonmatches and repeated entries. Matching the 5,308 candidate records by full title and accession, where provided, gave 1,902 GENIA and 3,151 ProGene links. [PubMed verification](summary_links.py) included candidate identifiers for the unresolved ProGene records as well. It returned 5,205 summaries in 66 of 66 batches. Both routes refer to the same underlying bibliographic index.

| Ordered reason | GENIA | ProGene | Total |
|---|---:|---:|---:|
| Input records | 2,000 | 3,308 | 5,308 |
| Title too short | 16 | 57 | 73 |
| Full title absent from the matching set | 80 | 0 | 80 |
| Ambiguous | 2 | 0 | 2 |
| Different indexed title | 0 | 100 | 100 |
| Identifier disagreement | 1 | 1 | 2 |
| Journal metadata | 1 | 2 | 3 |
| Duplicate | 10 | 8 | 18 |
| Prior catalogue | 6 | 54 | 60 |
| First historical input | 1,199 | 2,143 | 3,342 |
| Additional historical screen | 233 | 498 | 731 |
| Earlier cited reference | 1 | 0 | 1 |
| Retained | 451 | 445 | 896 |

The [full count table](expanded.json) includes zero categories and nonexclusive matches. There were 1,798 records with multiple exclusion reasons. The retained publications represent 400 distinct journal titles before grouping. Of these 896 publications, 895 had author keys. The screen cannot rule out undocumented overlap or prior model exposure.

## Allocation before annotation scoring

After the length requirement, GENIA lost 72 articles and ProGene lost 47. A further 143 ProGene articles belonged to journal components reserved for GENIA. Without a same-journal partner, 117 GENIA and 171 ProGene articles could not form a pair. The journal cap removed 26 GENIA articles. This left 118 GENIA and 42 ProGene pairs in total. Even pooling the ProGene roles would yield fewer than the required 48 pairs for an assessment alone.

| Assignment | Journal groups | Pairs | Required groups | Required pairs | Outcome |
|---|---:|---:|---:|---:|---|
| Fitting | 1 | 8 | 6 | 12 | Insufficient |
| First lesson | 3 | 4 | 6 | 12 | Insufficient |
| Second lesson | 3 | 3 | 6 | 12 | Insufficient |
| Third lesson | 3 | 3 | 6 | 12 | Insufficient |
| Fourth lesson | 3 | 3 | 6 | 12 | Insufficient |
| ProGene assessment | 16 | 21 | 24 | 48 | Insufficient |
| GENIA assessment | 55 | 118 | 24 | 48 | Sufficient |

[Allocation details](capacity.json) record one possible author overlap between ProGene training and assessment, one within a fitting pair and four within GENIA pairs. These are bibliographic matches, which may include different researchers with the same name.

The identity and pairing criteria are committed in [expanded.lock](expanded.lock) and [pairing.lock](pairing.lock). Only counts and commitments are public. The request histories, data, excluded identities, unused sample and all unsuccessful attempts remain local. Subsequent studies must account for this feasibility assessment. This screen contributes no performance result.
