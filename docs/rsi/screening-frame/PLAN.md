# Can an expert article screen support a test of learning how to revise?

This is a new sampling and precision study. Neither the
[previous duel](../ranking-duels/README.md) nor any other failed screen
is extended. We will not score a document, train a learner, generate
a proposal or select a winning procedure in this audit.

## Source and blinding

Use only the fourth supplement of
[the published document triage study](https://doi.org/10.1186/1471-2105-12-482),
available through [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC3314711/)
under [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/).
The published description concerns 89,884 expert screening decisions.
Use only PubMed article numbers for the Level 0 screening task. The source
is a cross-validation collection. It is not the paper's independent
evaluation. Do not use other levels, other targets, the selected group
in supplement 6, or a second release from the same service as a replicate.

First inspect the workbook layout for identifier columns. Suppress sheet
names, example rows, and values outside the identifier projection. The
file includes outcomes. A spreadsheet reader may decode them in memory.
No code may use outcome cells to decide inclusion, construct a group,
stratify, train, or report performance. Discard source ordering and
sheet membership. Sort the unique identifiers by a fixed hash before
queries. Exclude all instances of repeated identifiers. Report incomplete
coverage and any difference from the source count, and resolve layout
ambiguities before the metadata run. Preserve file hashes, retrieval
failures and fixes. Do not save the workbook, document text, author
names, identifiers or labels in the repository.

## Overlap and publication groups

Reconstruct the article identifiers and nonempty normalized titles from
the six BioCreative ACT and IAS document files, both BioCreative VI
triage partitions and the DrugProt training documents using the checksums
in the [previous inventory](../reading-edits/inventory.py). No prior
classification targets are required. Do not open the other partitions of
DrugProt. Count exclusions for the combined historical set first by
identifier and then by title. Never infer membership from a total or a
whole-file digest. This comparison does not cover every historical
article inventory, model pretraining, or past annotation activity.

For unmatched identifiers request only bibliographic records through
[Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/).
Use MED results and the lite response, projecting first publication year,
journal title, article title and DOI. Hash normalized titles using ASCII
letters and digits as in the earlier inventory. Hash normalized nonempty
DOIs. Identify a journal by its case-folded, NFKC normalized alphanumeric
name. A common name may merge several journals. A name change may split
one. Use name rather than mixing names and ISSNs for different records.
Record missing fields. Drop missing returns, missing or invalid dates,
unidentified journals, empty normalized titles, prior title matches,
all repeated titles and all repeated nonempty DOIs, in that order.
Count duplicates before applying metadata filters across all returned
records. If prior identifier matches were not queried, duplicate testing
is limited to queried papers. Do not impute unknown dates or titles.
Preserve counts of missing responses and failed requests. A truncated
or unverifiable batch is not a group of missing papers.

## Prospective separation

Assign whole journals by the unsigned big-endian integer represented by
the SHA-256 of UTF-8 "vf-frame-01/" plus the normalized journal name,
modulo ten. Values 0 and 1 denote fitting document models, 2 and 3
development of the update procedure, 4 and 5 calibration of feasibility
and variability, 6 through 9 final evaluation. Use the same salts even
if unbalanced. No resampling of the split. Require pairwise disjoint
identifiers, known DOI, normalized titles and journal keys. Time ordering
is a further check within journals. Publication year does not date the
review decisions. Keep no mapping to individual publications in the
public results. Release only aggregate counts, anonymous journal sizes
by year, provenance, and whole-set fingerprints for reconstruction.

## Precision before performance

A possible unit is one journal. One episode could use three nonoverlapping
pools of eight articles, for feedback, decision checking and terminal
application. Profile 24, 48, 96 and 192 distinct papers per journal.
Also check the stricter design in which each third comes from strictly
later years than the previous third. Use one paired difference per
journal regardless of the number of proposals or checkpoints.

For four planned contrasts use a two-sided family error target of 0.05
with Bonferroni adjustment and marginal power 0.80. For a target effect
of 0.02 hits per two reading positions, calculate the required number of
independent journals at paired standard deviations 0.04, 0.08, 0.12 and
0.16. Conversely calculate minimum detectable differences for the observed
counts. These are Gaussian scenarios, not empirical estimates of power.
Dependence, imperfect journal grouping, model adaptation and multiplicity
across candidate designs could increase the requirement. A larger number
of papers does not by itself make this task well powered.

The intended contrasts compare the update procedure at identical starting
predictors with no historical updates, with reassigned outcomes on the
same opportunities, with ordinary supervised updating and with an early
checkpoint measuring change in the ability to improve. Strong fixed and
direct ranking controls and on-policy audit of acceptance, refusal and
rollback are also necessary. This inventory cannot establish effect
sizes, action coverage or the utility of a learned rule.

A future performance study needs a separate frozen protocol, a justified
effect and variance model, sufficient beneficial and harmful opportunities
in calibration, and a documented account of overlapping historical
inventories. Keep the proposed evaluation labels out of that preparation.
A metadata screen alone cannot authorize a claim of independent transfer.
