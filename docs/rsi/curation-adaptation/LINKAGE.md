# Expanded article matching and complete exclusion order

## Scope

The [expansion plan](EXPANSION.md) fixes the matching criteria. Two requests for the first ten GENIA titles and the first 60 ProGene identifiers checked that Europe PMC provided title, PMID, year, journal, author and identifier fields. We retain the original replies and omit duplicate requests in the remainder. Checks against these fields only verify article identity. The truth of the biological claims in the papers was never assessed.

The GENIA loader reads the title sentences in XML document order. One attempt at reading a ProGene sentence field found an empty XML element. There are three files named `sentence.xml` in each project. The scheme and customisation files are empty of sentence markings. Each project has a populated markable layer. The experiment uses the first IOB sentence as a conservative proposed title, also requiring agreement at the beginning of the full text. All 3,308 exported token lists agreed with the corresponding MMAX2 base data. The numeric filename stems also agreed with the project URI files. We do not infer a title boundary from a partial match.

## Matching

1. Use the first ten ASCII words for title search in GENIA or the supplied PMID in ProGene. Search [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/) for MED records. For GENIA, do not query a title with fewer than six ASCII words. The full comparison normalises HTML entities, Unicode NFKC, case and punctuation. A match requires at least six words on both sides in exactly the same order, an unambiguous complete title, and concordant identifiers. Check ambiguity across all returned records. Do not count a missing query as a negative match.
2. Request a second bibliographic representation from [PubMed](https://www.ncbi.nlm.nih.gov/books/NBK25497/) by PMID. Require the same complete normalised title, compatible identifiers, journal identification and a usable year. This is a cross-check against another service using the same underlying index. It does not establish independence of the labels. Treat unresolved requests as linkage failures. Keep every response and failed attempt. Archive raw source files locally and publish only commitments, counts and software.
3. Collect title, digit, PMCID and DOI aliases from every available linked record, including incomplete matches. Use both title conventions and the legacy number keys from the original work. Drop all sides of repeated publication identities. Also drop both sides of a repeated GENIA MEDLINE identifier. When one article fails linkage its aliases can still remove another article as a possible duplicate.
4. Exclude every publication matching the [previous 697 candidates](CAPACITY.md). Apply the frozen [historical checks](COVERAGE.md) in their original order to both sources, including candidates that failed a prior filter. Report the ordered and overlapping reasons. Separately count records with multiple reasons, eligible journals and records with author metadata. Keep aliases and journal or author identifiers in the private inventory. All assessment and sample-size choices must follow the identity step.

## What the screen can establish

A retained record has a conservative link to a paper and no known bibliographic match in the checked sources. Unknown aliases, prior model training and undocumented uses remain possible. Shared publications across training and assessment are prohibited. Further protections for repeated journals and author groups are required before a study can be interpreted as testing transfer. Selection can itself change the distribution of journals and publication dates.

The GENIA corpus release is credited to the GENIA Project. The ProGene annotation project is credited to JULIE Lab, Friedrich Schiller University Jena. These materials are used for noncommercial academic evaluation. The recovered texts and labels are excluded from this repository and the production application.
