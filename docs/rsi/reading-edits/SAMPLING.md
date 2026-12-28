# Curation yield under a fixed reading allowance

Does feedback from a particular literature ranking procedure help an editor
improve that procedure? In the [earlier study](../curation-choice/README.md)
the history described errors of the original screen. A revised rule could
ignore reversion altogether and all apparent harmful reversions disappeared.
We now start with actual shortlists and count useful additions as well as
useful papers displaced. This is an offline development study.

## Scope

Use only the [original training release](https://doi.org/10.5281/zenodo.4955411)
of DrugProt. Credit a paper once if its article number occurs in the released
training relation index. Count papers carrying at least one such annotation
in two reading positions out of eight. This measures curation yield in the
supplied collection. It cannot measure relevance to a specific scientific
question or verify a biological claim. The
[annotation report](https://doi.org/10.1093/database/baad080) describes the
selection of categories. A paper without an entry could still be useful.
No entity annotations, relation identities or categories enter the experiment.
Leave development, test and background partitions unopened.

At this stage use the article file only. The initial download checked the
archive directory, size and checksum. See [inventory.py](inventory.py) for
the pinned bytes and spelling of filenames. No outcomes or ranking results
are required for the sampling audit.

## Article exclusions

Require unique numeric identifiers. Exclude empty normalized title or body,
then any repeated normalized title or body, then matches by identifier or
nonempty title to the earlier [ACT and IAS](../curation-choice/DESIGN.md)
and [BioCreative VI triage](../judgment-support/README.md) collections,
including unused partitions. Use lowercase ASCII letters and digits in
maximal runs separated by single spaces. Retrieve the six ACT/IAS document
files from their [source list](../curation-choice/sources.json) and the two
triage members of the NCBI archive. Ignore their judgments. Earlier studies
on other corpora and model training may have exposed individual papers.
The check covers the three named collections only.

For remaining identifiers use the [Europe PMC search service](https://www.ebi.ac.uk/europepmc/webservices/rest/)
to recover first publication year and journal grouping. Exclude missing
metadata. Use year to establish temporal precedence. Records in the same
year are contemporaneous. Preserve year and opaque journal numbers in
archive order and aggregate counts for exclusions and acquisition failures.
The source files remain in memory. Publish neither text nor article identifiers.

## Before ranking

Inspect only coverage by year, number of journals and concentration.
Choose calendar cut points from those counts before opening the training
outcome index. Use an earlier block to build ranking features, then strictly
earlier feedback than assessment. A later block may use results that would
by then have been revealed in a retrospective replay. Publication dates are
proxies for availability. Dates of annotation and actual reading order are
unknown. File hashes identify internal decisions in this project.

## Credit

Training annotations adapted from the DrugProt team, BioCreative VII,
[Zenodo](https://zenodo.org/records/4955411), under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See Miranda-Escalada et al., *Overview of DrugProt task at BioCreative VII*,
[Database (2023)](https://doi.org/10.1093/database/baad080).
The adaptation retains a document indicator. No abstracts are redistributed.
