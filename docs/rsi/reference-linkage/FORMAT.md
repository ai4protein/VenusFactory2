# Structural pilot in the two new review strata

The [screen](admission.json) retained 230 proteomics reviews and 255 reviews of the other molecule classes. The strata span 122 and 126 connected components respectively. Their union has 211 components. Only 60 contain two or more candidate articles. These observations motivate measuring how many separate citation contexts a single review can provide before deciding how many questions to assign.

## Assignment

Reserve 12 eligible **singleton** components in each stratum. Rank by the SHA-256 of the canonical JSON encoding of the study salt, stratum and component key. Take the first 12 per stratum. A singleton has exactly one paper in the pooled frame. The pilot estimates structural coverage for those singletons only. A component stays out of the evaluation even on a missing article or a parse failure. Save the request order and code commitments before requesting any article. Never replace a pilot article. No evaluation article can be read during this phase.

## Structure

Use [Europe PMC](https://dev.europepmc.org/downloads/openaccess) for the open full-text XML. Follow the original bounded [request rule](PILOT.md). A response above 8 MiB interrupts the collection. Record a missing article or exhausted transient attempts as unavailable. Stop on denial, rate limits or unclassified failures.

Require an article-level link to [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and reject inconsistent Creative Commons links. Check MED and PMC identifiers, normalized DOI, a common ISSN, declared publication years all 2026, review article type, author signatures, title and body. Exclude the literal words protein or proteins in the title or abstracts. This guards against prior structured abstract membership in addition to the historical searches. XML and index records can differ. Preserve the source locators privately. No XML, title text, paragraph text, people or identifying article keys enter the public record.

Use the [existing parser](../citation-feedback/markup.py) for references and citation contexts. Reject documents with fewer than 12 or more than 200 retained bibliographic titles. Discard repeated title and article aliases. Restrict the body to named introductory, overview, review, discussion or concluding sections and omit methods, figures and tables. Retain the first separable citation with one identifiable reference in each paragraph that has a previously unused target. Exclude reference labels and explicit reference surname words from the query. Require at least six filtered words in the surrounding context, with at most 26 on the left and 12 on the right.

Record the numbers of unique contexts and reference titles with thresholds of 1, 3, 5, 7, 8, 10, 12, 16, 17, 24 and 29 contexts and 12, 24 and 36 titles. Use these counts solely to assess feasibility. Keep article and cited-work signatures from parsed records privately for exclusions. Discard text and target positions after counting. There is no candidate scoring or comparison with a model. Protect all pilot exclusions even when subsequent qualification fails.

## Checks

Run `reserve.py --verify PIN` against [reservation.lock](reservation.lock). A fresh process checks the [pilot ledger](format.jsonl) with `trial_format.py --verify PIN`. Verification reconciles receipts with the retained structural projections. It cannot reconstruct discarded XML or independently verify changes in the source after collection.
