# Can a reviewer recover the table referenced in a quantitative passage?

Development feasibility study, 27 December 2026 UTC. The count-only Europe PMC probe returned 9,357 records under the base search and 1,872 after requiring a mention of Table 3 in Results. At this point no full-text XML was requested. The protocol is internal. The task tests navigation of protein-related research articles, without assessing the scientific truth of a statement, extracting a procedure, or generating research advice.

## Sample and boundaries

Use the [Europe PMC search](https://europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf) with the following exact query.

```
SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND LANG:eng AND TITLE_ABS:"protein" AND HAS_FT:Y AND PUB_YEAR:2011 AND RESULTS:"Table 3"
```

Require complete pages of distinct MED identifiers and repeat the membership check after collection. Retain distinct PMCID links with a journal identifier and no colliding PMID, PMCID, normalized title or nonempty DOI. Sample the first 256 after sorting by SHA-256 of the ASCII concatenation of "review-256-v1/" and the PMCID. This is a sample enriched for multi-table papers. Do not replace losses. Restrict retrieval to the Europe PMC fullTextXML endpoint. Confirm PMC identity, research article type, explicit CC BY link and standard machine-readable tables. Keep only anonymous aggregate comparisons, counts and checksums. No XML, identifiers, text, individual words, numbers copied from a paper, article-level keys or prompts in the release. Record fetch failures and retries. No request to a language model for this screen. No existing test cohort or new test period is used.

## Evidence and masking

Use main article tables in the body, excluding supplements, tables embedded in other tables and figures. Require 3 to 20 candidate tables, distinct identifiers and readable captions and cell text for every candidate. Take paragraphs in Results or Results and Discussion with exactly one [JATS table reference](https://jats.nlm.nih.gov/archiving/tag-library/1.3/element/xref.html) resolving to a single candidate. The reference is the author's pointer. It need not support every number in a paragraph. Drop all cross-references, inline links, table and figure content, formulas and superscripts from the query. Reject residual table designators. Require at least one remaining standalone number and five distinct words. Use the first eligible paragraph for each distinct target, requiring three or more distinct targets. Select the first three by a deterministic hash independent of scores. Their order defines a simulated review, without a claim that it represents reading order. Present all candidates for each question. Use a separate hash for candidate ties. Neither identifier nor document order enters any ranking score.

Measure top-one retrieval in three windows, one query per window. W0 provides evidence. W1 and W2 measure navigation. Rank by (i) lexical cosine overlap with the caption and header, (ii) fraction of unique query numbers matched in cells, (iii) equal-weight mean of these scores, (iv) cosine overlap with all table words and (v) the first table in document order as an explicit shortcut check only. Words and standalone numeric strings are sets. Exclude numerals from both word features. The two lexical approaches are also masked-number controls. The numeric rule can benefit from copied values. Report the frequency of ties at the maximum before tie breaking. Retain simple per-document rankings as diagnostics and do not choose a favorable subset after retrieval.

## When to advance

Require at least 95% of selected XML requests to complete, 40 eligible documents in at least 8 journals, and at least 8 documents each where caption beats numeric and where numeric beats caption on W1 plus W2. Also require at least 15 documents with different W2 correctness between these methods. These are design checks on opportunities to make a decision, not statistical power or sufficient evidence of generalization. If any check fails, retain the findings and do not conduct a confirmatory writer experiment under this design. The article is the unit. Shared journal styles, authors, repeated terms and candidate tables limit independence. This development screen supplies no new test data for evaluating policy writers. Separately evaluate changes to Scientist on previously published numerical traces, clearly labeled as retrospective development.
