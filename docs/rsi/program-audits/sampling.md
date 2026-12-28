# Delayed review of whole screening programs

## New source and limits

The [earlier calibration](../revision-calibration/README.md) compared
matched and reassigned decisions within ranking programs. Both informed
arms saw the true delayed results of whole-program choices. That comparison
could not identify the effect of linking those results to an upgrade.

Use a new bibliographic outcome and separately collected publication
groups. A [first count](counts.jsonl) queried English MED records with
the term protein. We abandoned that search before choosing any outcomes
because the [historical frame](../return-learning/README.md) already
included this 2026 population. Use the [adjacent search](adjacent.jsonl)
instead. The records cover several protein-related fields. They need
not represent specialist journals or previously unseen articles. Exclude
the singular and plural protein terms in the title and abstract search.
Restrict the first publication and first indexing dates to 2026. These
restrictions reduce overlap with historical work. A revised search index,
other previous collections, alternative article versions and pretraining
can still introduce overlap. Do not claim complete historical independence.

The first January page of 1,000 records was a feasibility sample. Only
12 had a database cross-reference flag, while 367 had the text-mined
accession flag. Use only the latter binary flag, hasTMAccessionNumbers,
to study whether an article should be queued for bibliographic link review.
Exclude all January publications. This outcome was selected after the
January check. No record from the January probe is a development example
by publication date. Exclude missing or nonbinary flags from model use,
and stop if any selected record lacks a binary flag. No accession values,
database records, named subjects, abstracts, molecular features or
interventions are inputs to this task. The flag at retrieval is an
indexing outcome. Do not interpret it as data availability, link accuracy,
expert relevance or biological validity.

## Allocation before collecting fit or development judgments

Retrieve [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/)
lite metadata one month at a time, February through July. Check the
source, page sizes, expected counts, repeated cursors, response lengths
and continuity across pages. Preserve all failures. Do not impute missing
pages. The [published example](https://www.ebi.ac.uk/training/online/courses/embl-ebi-programmatically/wp-content/uploads/sites/128/2020/11/Webinar-slides-Europe-PMC-programmatically_2020.pdf)
shows the flags returned in a lite record. The search string in
[the collector](collect.py) is fixed. Use only the title projection from
the [earlier method](../revision-calibration/title_models.py) as model
input. Temporary feature projections are not anonymous publications
and must not be distributed.

Count every duplicate across all six months before exclusions. Remove
all copies of repeated article numbers, nonempty normalized titles and
nonempty DOIs. Reject missing titles, journals or dates. Retain missing
DOIs and count them. Normalize journal, title and DOI as in the [prior
frame](../screening-frame/collect.py). Hash a journal as SHA-256 of
UTF-8 program-journal-01/ followed by the normalized name. Use the integer
digest modulo five. Fit on February and March records in residue zero.
Develop on April through July records with residues one or two. Use no
other judgments. Reserve residues three and four and later months for
possible future designs. Do not collect the later months in this study.
Each journal is assigned as a unit. A name may not uniquely identify a
journal. Article dates impose order and do not reconstruct past index
states. Keep the previous expert evaluation partition closed.

Reconcile the selected sets using an independent verifier. Do not
display or aggregate development responses until the decision study
plan is fixed. Fit the four prior title procedures on the new fit
partition only. Release anonymous rank permutations, binary judgments
and aggregate counts. Each article enters at most one decision episode.
Count repeated evaluations on that episode as dependent. Use the full
development set only for feasibility, blinded to later transfer outcomes.
No new model call is warranted by sample size alone.
