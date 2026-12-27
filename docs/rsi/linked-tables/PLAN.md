# Following a table reference across papers

Internal development protocol, 27 December 2026 UTC. No XML or policy writer requests before locking this protocol and the four executable files. The earlier 2011 screen retained only three articles for a different task requiring three distinct targets in one paper. It remains a failed design. Here each source contributes a single question. Three different papers from a shared publication outlet represent observation (W0), trial (W1) and later review (W2). The study measures navigation to an author's cited table. It cannot establish the evidential adequacy of a table, correctness of the article or success in an experiment.

## Sampling

Query the [Europe PMC REST service](https://europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf) once per year with the following expression, substituting 2015, 2016 and 2017 in order. No specific table number appears in the retrieval query.

```
SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND LANG:eng AND TITLE_ABS:"protein" AND HAS_FT:Y AND PUB_YEAR:{} AND RESULTS:"Table"
```

Page to the reported hit count or the end of the returned cursor stream. Require distinct records covering 99 to 100 percent of each reported count and reproduce the sorted returned membership digest before XML retrieval. Record any shortfall. The frame covers retrievable records and can miss indexed items. Use distinct MED, PMC, nonempty normalized titles and DOIs across the three searches. Require a first publication date string with year matching the query and a unique pairing of normalized journal title and ISSN among these records. Normalization retains ASCII letters and digits. Journal metadata changes can split outlets. Select at most 128 outlets by hash with at least six candidate articles per year. Within each outlet and year, examine up to six papers in independent hash order. See select in campaign.py for the exact domains. No substitution across outlets.

Proceed in year order and take the first paper with an eligible question in each year. Stop the outlet on exhausted lists, an unrecovered HTTP failure or a shared author key among the first eligible papers. A failed HTTP request can be retried at most twice. Record every attempt locally. Do not select on prediction success, rank disagreement or author overlap. Collapse outlets connected by at least one shared author key for a concentration check. Keys are normalized surname and given names together or an ORCID-like string. A paper needs a key. Missing fields, transliteration, consortium authorship and spelling variation can merge or split authors. Retain counts for incomplete names. This proxy does not prove independence.

## Masked navigation

Require matching PMC identity, research article type and explicit CC BY link. Use two to twenty main body tables with distinct numeric labels and unique identifiers, captions and readable data cells. Count only the supported JATS subset in links.py. Results must contain a paragraph with a single visible [table reference](https://jats.nlm.nih.gov/archiving/tag-library/1.3/element/xref.html), one target and matching label. Accept a full label inside the reference or an immediately preceding singular designator and a matching number inside it. Mask the reference and any attached prefix. Remove other cross-references, formulas, figures, tables, links, superscripts and notes. Reject ambiguous continuations and residual table or figure designators. Require at least five distinct non-stop words and one remaining numeric string. Hash the article and paragraph index to select a single eligible question. The code uses conservative patterns, without claiming perfect interpretation of prose. No article text, identifiers, personal keys or values copied from a table are persisted. No model requests in this screen.

Measure first-choice accuracy. Compare word-set cosine against caption plus column headers (candidate strategy) to the fraction of query numeric strings matched among data cells (incumbent). Secondary controls are the sum of both scores, cosine with all table words, first in document order, third in order (last if fewer) and uniform random expectation. The numeric method ignores signs and can benefit from copied numbers. The lexical methods exclude numeric features. Use separate candidate hashes for deterministic ties. Record tie sizes and target membership so expected credit under uniform ties and a unique-maximum restriction can be calculated. No claim of independent observations across methods or within a journal.

## Advancement checks

For each outlet and year, subtract numeric correctness from caption correctness. Count each outlet once. A positive W1 contrast favors keeping the proposed caption strategy after a forced trial, a negative contrast favors rollback. Compare always keeping against keeping unless W1 is negative. Count the outlets with different W2 scores under these rules. Swapping orientation is a diagnostic only. Distinguish a reversal of the W1 winner at W2 from persistence and count ties separately. W0 supplies context only.

Require all the following before considering an independent policy experiment.

* At least 95 percent of distinct attempted XML documents fetched, 40 complete outlets and 30 author components. No component may contain more than one fifth of complete outlets.
* At least eight wins each way separately at W1 and W2. At least 15 W2 differences and 12 outlets informative at both stages.
* At least eight reversals and eight persistences, also under uniform tie credit. At least 12 outlets where always keeping and the W1 rule produce different W2 scores in the specified direction. Among W1 losses for caption, require at least four distinct components with beneficial rollbacks and four with harmful rollbacks, both under fixed and uniform ties. Count a component once per cell and display all nine W1 by W2 cells. Cross-tabulate W0 as an exploratory diagnostic.

These are minimum opportunity counts. They do not establish statistical power. With a failed check, retain all losses, report the failure and do not start a writer comparison on this design. Even a pass licenses no inference of learning or retrospective selection of a winning gate. All papers in this screen are development only. No claim of separation from every historical archive or from pretraining.
