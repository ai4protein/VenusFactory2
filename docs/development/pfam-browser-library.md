# Pfam profiles in Model Plaza

[Open the library](https://venusfactory.bio/en/models/profiles) ·
[中文手册](../manual/zh/models.md) · [English guide](../manual/en/models.md) ·
[Registry](../../frontend/src/profiles/registry.json)

## Scope and counting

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

## Provenance and selection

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

## Sources, credit and changes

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

## Interpretation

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

## Release checks

Run from `frontend/` with the project's pinned Node major and installed
lockfile dependencies. The optional browser checks use a separately
installed `playwright-core` (verified with 1.57.0) and an installed browser.
Keep browser tooling out of the production bundle.

```sh
npm test
npm run build
node --import ./tests/register-ts.mjs scripts/check-structural-profiles.mjs
node scripts/check-profile-ui.mjs chrome
node scripts/check-profile-ui.mjs msedge
node scripts/export-profile-catalog.mjs profiles.csv
```

The full comparison checks 100 × 229 scores against
[the native fixture](../../frontend/tests/fixtures/structural/native-bits.json)
in registry order. It reports nonidentical scores and the largest absolute
difference, with an acceptance limit of 0.00001 bits. In the original audit both
native runs agreed, and the Node comparison reported no numerical
differences. The browser check serves only a local build, tests keyboard
and URL synchronization, rejects a truncated package, retries with the
original bytes and verifies all 229 downloaded rows for PF00041. It
also checks the model chapter against a separately hosted older manual.
The catalog export refuses to overwrite an existing file.

| Item | SHA-256 |
| --- | --- |
| Frozen selection record | `361d20d5cae5496cc70ff5dbcdbca29fc92df9860f44c4f6d54b4bede5fae1f5` |
| Browser parameter and reference bundle | `41509c36d8e5320e43a1101de23562e0f9a56a002e5dfca2a6716e5710d6c7ae` |
| Native score fixture with LF line ending | `42f092d311860eeee9ce840be5c722de75b515119175c29a0de750bf3272ab2b` |

The fixed selection record and original HTTP receipts are held separately
from the browser bundle. The committed files support offline numerical
comparison and verification of all parameter and reference digests.
A fresh query to an external service may return updated metadata.
