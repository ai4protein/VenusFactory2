# A separate sampling frame for the transfer test

## Why a second frame?

The initial pilot was [empty](ABSTRACTS.md). All titles in the three earliest years matched the earlier citation catalogue. The 2026 search overlapped other search criteria. Reconstruction of the [structured abstract searches](abstracts.json) returned 37,286 distinct identifiers. The first period matched exactly. June contained 4,074 records against the earlier 4,075. August contained 3,083 against 3,084 and November 3,708 against 3,707. The July to November total was unchanged but the membership checksum differed. A count difference cannot identify the affected articles. All historical screening precedes retrieval of any full text.

## Scope before new counts

Keep the earlier search closed to transfer scoring. Count one diagnostic subset of that frame and two **new** collections of reviews from 2026. Both new collections concern proteins and use different vocabulary from the earlier title query. They cannot establish performance on the original title population. Index filters, dates and missing synonyms may shift publication and journal composition.

For all three counts, require the same MED, English, open access, full text, reference list, CC BY and review fields as in the [initial query](PILOT.md). Require first publication in 2026 and the publication year 2026. Replace the topic restriction as follows.

1. **Original residual**. The original protein title query excluding the singular term in the title or abstract. The [return study](../return-learning/DESIGN.md) used that singular query. Retain a count only. Even a residual record may have appeared in the structured abstract studies.
2. **Proteomics**. Title or abstract mentions proteome, proteomes, proteomic or proteomics.
3. **Molecule classes**. Title mentions peptide, peptides, enzyme, enzymes, antibody or antibodies. Exclude the proteomics query to form disjoint search expressions.

For both new frames exclude the terms protein and proteins in either title or abstract. Restrict first publication to January or August through December to exclude the entire February to July [program audit](../program-audits/collect.py). The formal expressions are in [scope.py](scope.py). The two new strata widen topic coverage at the cost of a different source population. They test transport within protein-related bibliography. They are not replications with new writers.

## Before article selection

Use the [same bounded requests](PILOT.md). No XML at this stage. A nonempty stratum with at most 3,000 returns can proceed to a complete metadata screen. A larger stratum requires a separate protocol. Neither the pilot nor subsequent evaluation may include the original 4,618 records, recovered PubMed matches or articles in the older accessible identity inventories. Since two PubMed rosters changed, also exclude any XML showing the literal mention needed by the earlier abstract study. The historical index is mutable and the two services can differ. Never infer that every historical encounter has been excluded.

Check capacity before accessing new text. Reserve pilot journals before the first XML request. Record the rules for processing and qualifying pilot articles before delivery and the study design before numerical scoring. Each position has one role. No rule may be selected using success on the new task.
