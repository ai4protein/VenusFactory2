# Pfam profiles in Model Plaza

[Open the library](https://venusfactory.bio/en/models/profiles) ·
[中文手册](../manual/zh/models.md) · [English guide](../manual/en/models.md) ·
[All profiles (CSV)](../../frontend/public/assets/pfam.csv) ·
[Machine-readable catalog](../../frontend/public/assets/pfam.json)

## Current library

Each entry has a distinct Pfam accession, revision, model digest, numerical
parameter digest and InterPro entry. All entries use the same single-domain
scoring procedure. The home page reports these profiles independently of
server model variants, tools, inference status and user quotas. In Model
Plaza, search results link to the relevant profile and reference set.

Each score compares one profile to one of its reviewed human references.
The browser downloads the relevant parameter bundle when scoring starts.
The library accepts no uploaded sequences. Compare ranks within the same
profile and panel. Reference sets overlap, so adding their sizes would
count some proteins twice. A gene symbol may identify multiple records.
The catalog counts distinct UniProt accessions.

<!-- profile-counts -->
**871 models** cover **1,164 distinct records**. The numerical check
compared 96,244 browser scores with the native implementation. All
scores agreed exactly in this release.

| Panel | Models | Records | Scores checked | Bundle bytes | Citation snapshot |
| --- | ---: | ---: | ---: | ---: | --- |
| original | 100 | 229 | 22,900 | 1,237,668 | 2026-12-29 |
| panel-01 | 84 | 153 | 12,852 | 1,230,852 | 2026-12-31 |
| panel-02 | 85 | 155 | 13,175 | 1,322,792 | 2026-12-31 |
| panel-03 | 68 | 116 | 7,888 | 1,116,652 | 2026-12-31 |
| panel-04 | 68 | 105 | 7,140 | 1,069,268 | 2026-12-31 |
| panel-05 | 66 | 89 | 5,874 | 1,038,908 | 2026-12-31 |
| panel-06 | 62 | 64 | 3,968 | 1,068,812 | 2026-12-31 |
| panel-07 | 62 | 67 | 4,154 | 978,892 | 2026-12-31 |
| panel-08 | 54 | 50 | 2,700 | 822,216 | 2026-12-31 |
| panel-09 | 55 | 51 | 2,805 | 701,056 | 2026-12-31 |
| panel-10 | 86 | 79 | 6,794 | 1,202,076 | 2026-12-31 |
| panel-11 | 81 | 74 | 5,994 | 1,227,180 | 2026-12-31 |
<!-- /profile-counts -->

## Selection for the additional panels

The candidate list was curated from Pfam references in reviewed human
UniProtKB records. Candidates with missing, inconsistent or unsupported
metadata were excluded. Inspection of each selected model required the
name, versioned accession and amino acid alphabet in the Pfam file to
agree with the source record. Profiles have 20–360 match states and
at least 10 seed sequences.

For each additional panel, the paper linked to an entry had to appear in
InterPro, carry a PMID and journal name, have been published by 2021 and have
at least 100 citations in Europe PMC on the date recorded in the catalog.
Records flagged for correction, retraction or related notices were excluded.
Eligible associations were matched within each batch to retain distinct
InterPro entries and PMIDs, excluding earlier selections. Preference was
given to papers also listed in Pfam, then higher citation count, earlier
publication date and lower PMID. Citation counts describe related papers.
They cannot establish use or accuracy of a profile.

Panels were defined before scoring. For each model we first sought a
distinct reviewed human accession with the corresponding Pfam reference.
The selection favored lengths near 350 residues, with ties broken by
accession. We included the two closest eligible references per model when
available and retained every cross-reference within the resulting panel.
Every model was compared against all records on its own panel. Neither
selection nor ranking used a test of predictive accuracy. The six topic
labels are navigation aids.

## Read-only registry API

The [browser catalog](../../frontend/public/assets/pfam.json) and the registry
API describe the same release. Choose the scope explicitly. The default
Model Plaza catalog keeps its server model and tool counts.

| Request | Response |
| --- | --- |
| [All profiles](https://venusfactory.bio/api/model-platform/catalog?kind=profile&limit=100) | First page, topic counts and the index digest |
| [One accession](https://venusfactory.bio/api/model-platform/catalog?kind=profile&query=PF00041) | The matching model and a link to its published revision |
| [Profile details](https://venusfactory.bio/api/model-platform/profiles/PF00041) | Source and parameter digests, panel metadata and linked reference accessions |
| [Server variants](https://venusfactory.bio/api/model-platform/catalog?kind=model) | Separate server catalog, including models trained on the DLKcat data set |

Send GET requests with an `offset` starting at zero and a `limit` from
1 to 100. Use `category` to choose a topic, such as `enzymes`. Search
by accession, version, InterPro entry, related PMID, English or Chinese
name, or a linked reference. Category counts reflect the query before
the topic filter. To collect a consistent snapshot, compare
`index_sha256` on every page with the SHA-256 of the downloaded JSON.
Restart from offset zero if the value changes between requests.

Follow each card's `detail_url` for its exact version. An unknown or
superseded revision returns 404. An unavailable index returns 503.
Browser profiles have `execution=browser`, `input_kind=fixed_reference`
and `predictable=false`. Follow `page` to score the fixed panel in the
browser. The detail route never launches a server prediction job.
The list of linked records is a subset of the panel. Unlisted pairs
have no established negative label.

The [HTTP tests](../../tests/web/test_profile_registry.py) check the
index, filters, version selection, handling of incomplete data and
separation from user models. Run them from the project root with
`python -m pytest tests/web/test_profile_registry.py`.

## Verification

The [panel metadata](../../frontend/src/profiles/panels/) and
[reference checksums](../../frontend/tests/fixtures/structural/panels.json)
bind each additional profile to the numerical parameters, ordered reference
accessions and native score matrix. Two native runs were required to agree
before adding each panel. The browser computes the scores on demand.
The test matrices are excluded from the browser distribution.

From `frontend/` with Node 24 and lockfile dependencies installed, run

```sh
node scripts/compile-profile-catalog.mjs
npm test
npm run build
node --import ./tests/register-ts.mjs scripts/check-structural-profiles.mjs
node scripts/check-profile-ui.mjs chrome --all
node scripts/check-profile-ui.mjs msedge
node scripts/export-profile-catalog.mjs profiles.csv
```

The first command verifies the generated imports, counts and both public
downloads against the source panels. Its `--write` option refreshes these
files for a new release. The separate export command refuses to overwrite
an existing file. The CSV preserves the original column order and appends
two topic labels and a reference panel key.

Browser checks use an installed browser and `playwright-core` outside the
application bundle. They serve the finished build on loopback. They test
keyboard navigation across pages, bilingual filtering, deep links, manual
compatibility, checksum failures, retries and downloads. With `--all`, the
test also opens each accession, runs its worker and compares displayed
values and every exported score to the native fixture. See the
[original model registry](../../frontend/src/profiles/registry.json) and
[initial fixture](../../frontend/tests/fixtures/structural/native-bits.json)
for the unchanged first panel.

## Original panel

The remaining selection statistics and checksums refer to the initial
100 models. They describe this panel alone.

### Scope and counting

The browser library contains 100 individually parameterized Pfam profile
hidden Markov models. They use one scoring method. Each entry has its own
accession, revision, source digest, parameter digest, linked InterPro entry
and selected paper. Pfam classifies these entries as 71 domains, 15 families,
11 repeats, two coiled coils and one conserved site. The homepage reports
these models separately from server variants, inference permissions and
tools. A profile link opens a browser session. It does not enqueue a job,
activate a server model or change an account's quota.

The library compares one profile at a time against 229 reviewed human
UniProtKB records. This panel is fixed. The UI, worker and export use the
same accession order. The browser checks the bundle digest, reads the
parameters and calculates the scores on request. Neither the worker nor
the site accepts user sequences for this feature. The reference score
matrix is a test fixture and is absent from the deployed bundle.

### Provenance and selection

The selection was fixed before calculating the panel scores. It starts
with a curated list of entries associated with the human reference records.
The list is neither a random sample of Pfam nor a ranking of all available
methods. The 176 candidates with linked literature and checked parameters
passed through the following filters in order.

| Disposition | Entries |
| --- | ---: |
| No cross-reference in the chosen panel | 5 |
| Outside 20–360 match states or fewer than 10 seed sequences | 22 |
| No eligible related paper | 23 |
| Already used InterPro entry or paper after ranking | 14 |
| Eligible reserve | 12 |
| Included | 100 |

An eligible paper has a PubMed identifier linked through InterPro, a
publication year of 2021 or earlier and at least 100 citations in the
Europe PMC snapshot of 2026-12-29. Records marked as retracted publications
or published errata were excluded. Candidate pairs were ordered by
descending citation count, earlier year, lower PMID, greater number of
cross-references in the panel and Pfam accession. An entry and a paper
could each occur only once in the selected list.

The [paper index](../../frontend/src/profiles/papers.json) links each PMID to
a journal and records whether Pfam also lists the paper. All 100 selected
papers appear in the corresponding InterPro entries. Of these, 24 also
appear on the corresponding Pfam entries. The range of 129–7,047 citations
describes the related papers. These counts cannot establish model usage,
independence of evidence, prediction quality or individual model citations.

### Sources, credit and changes

- [Pfam](https://pfam-docs.readthedocs.io/en/latest/pfam.html) provides
  the profiles under CC0. See the [family modelling guide](https://www.ebi.ac.uk/training/online/courses/pfam-creating-protein-families/modelling-in-pfam/)
  and [Pfam publication](https://doi.org/10.1093/nar/gkaa913).
  Source model identifiers include the revision inside each decompressed
  file. The source SHA-256 is over the decompressed bytes.
- [InterPro](https://www.ebi.ac.uk/interpro/) entry metadata reported
  version 111.0. The model archive responses carried no release header.
  The metadata version therefore identifies only the entry descriptions.
  English labels have corresponding short Chinese display names.
- [UniProt Consortium](https://www.uniprot.org/), UniProtKB/Swiss-Prot
  2026_04, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  See the [UniProt data terms](https://www.uniprot.org/help/license).
  The panel is a filtered selection of reviewed human records, encoded
  numerically with shortened display names, accessions, lengths and gene
  labels. There are 229 accessions and 228 distinct gene labels. Two records
  have the gene label TMPO. Use the accession as the identifier.
- [Europe PMC](https://europepmc.org/) supplies bibliographic metadata
  and the dated citation counts. Each model page links to the individual
  record and source entries.
- The [HMMER project](https://github.com/EddyRivasLab/hmmer) supplies the
  Plan7 reference implementation. The browser uses a TypeScript scoring
  implementation and compiled numerical tables. The public UI does not
  require HMMER, Python or a third-party inference service.

### Interpretation

The score is the log odds of a single best local path against the
length-matched background, in bits. The reference uses the generic
Viterbi implementation with a single local domain and the null model in
HMMER distributed with PyHMMER 0.12.3. Panel ranks count strictly higher
scores, plus one. The histogram uses 24 equally spaced bins, with the
upper endpoint in the final bin. Scores describe a local match and are
not calibrated E-values, Pfam gathering thresholds or functional claims.

There are 307 listed profile–record pairs involving 186 accessions.
The other 43 accessions have no listed link to these selected profiles.
An unlisted pair is not a verified negative. For 99 of the 100 profiles
the highest-scoring record carries the corresponding cross-reference.
For PF02210, O00468 and P25391 have scores of 100.38 and 85.32 bits.
Both lack that cross-reference in the snapshot. The highest listed record,
P24043, scores 81.57 bits. The panel was selected using known annotations
and these descriptive counts are unsuitable for estimating predictive
accuracy.

### Original checksums

| Item | SHA-256 |
| --- | --- |
| Frozen selection record | `361d20d5cae5496cc70ff5dbcdbca29fc92df9860f44c4f6d54b4bede5fae1f5` |
| Browser parameter and reference bundle | `41509c36d8e5320e43a1101de23562e0f9a56a002e5dfca2a6716e5710d6c7ae` |
| Native score fixture with LF line ending | `42f092d311860eeee9ce840be5c722de75b515119175c29a0de750bf3272ab2b` |

The fixed selection record and original HTTP receipts are held separately
from the browser bundle. The committed files support offline numerical
comparison and verification of all parameter and reference digests.
A fresh query to an external service may return updated metadata.
