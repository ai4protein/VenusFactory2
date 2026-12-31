# Bibliographic frame

The aim is to evaluate [edits of a common program](QUESTION.md) on different journal groups. The sources are PubMed metadata. [PubMed search syntax](https://pubmed.ncbi.nlm.nih.gov/help/) allows matching a heading directly with no automatic expansion. Choose the [Proteomics](https://meshb.nlm.nih.gov/record/ui?ui=D040901) and [Protein Domains](https://meshb.nlm.nih.gov/record/ui?ui=D000072417) headings. These terms describe a literature sample, not a biological intervention.

## Enumeration

Use one query for each publication year 2016 through 2025. In the expression below substitute the four-digit year for YYYY.

```text
("Proteomics"[mh:noexp] OR "Protein Domains"[mh:noexp]) AND English[lang] AND hasabstract AND "Journal Article"[pt:noexp] AND YYYY[dp]
```

Validate the translation of every query including both headings. Record the count, the ordered identifier digest, any errors and all attempts. Use one request for up to 9,999 records. If an annual query reaches 10,000 stop before treating it as complete. Do not grow the sample to make a model comparison look stronger. Keep duplicate publication numbers within a reply as a failure. Exclude all numbers found in two or more years. In each remaining year take the first 800 identifiers, or all if fewer, sorted by the SHA-256 digest of the ASCII string `common-edit-2026-a/YEAR/PMID` with the identifier as a final tie breaker. Do not replace a subsequent exclusion. Store article identities only in the private workspace.

Use E-utilities with no API key, no more than one connection at a time and at least two seconds between request attempts, following [NCBI guidance](https://www.ncbi.nlm.nih.gov/sites/books/NBK25497/?report=reader). For the selected records use XML in small batches of at most 100 identifiers. Keep original bytes private with per-attempt digests, including transient failures. Stop on access denial, explicit rate limit or a persistent failure. A retry after a transient network fault must request the same data. Validate the exact sets of identifiers against the replies before using them. No full-text article or reference list is needed.

## Article screening

Require the original publication number, a title, an English abstract, journal identity, an author key and a nonempty publisher keyword list with Owner equal to `NOTNLM`. This field is documented by [NLM](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/el-KeywordList.html). Publishers supply these terms and [NLM does not check their accuracy](https://www.nlm.nih.gov/pubs/techbull/jf13/jf13_pm_keywords.html). Do not use MeSH assignments as an outcome. Exclude ineligible notices and ambiguous or repeated identities, including duplicate titles or DOI values. Match the historical [identity inventory](../curation-adaptation/LINKAGE.md) and all five input sets in that study, including records outside its final sample. Include known publications that were retrieved for the website catalogue in the additional exclusions. Match title and DOI aliases when available. Author matches are imperfect and require a separate sensitivity check.

An abstract must have at least 80 distinct word forms. Use the [previous eligibility and representation](../curation-adaptation/STUDY.md), with a different fixed ordering key and no title, abstract text, author, source code, keyword, identifier or word identity in any model input. Match titles for historical exclusion, but never calculate title or keyword recurrence during screening. The keyword check concerns only whether a publisher supplied at least one term. Code for each stage, pairing, role assignment and the sample minima must be committed before computing eligibility counts for that stage. Training, policy changes and scoring remain disallowed at enumeration.
