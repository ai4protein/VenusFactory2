# Sampling the transfer task

The question is whether the same proposed rules can identify a cited title from a citation context after they were devised for retrieval from subject headings. This is an external test of the programs on a different kind of question. Reusing the writing histories cannot provide an independent sample of writers.

## Population and exclusions

The [first search](frame.json) returned 4,618 positions. All 3,539 records from 2023 through 2025 matched the old citation catalogue on at least one available field. The 2026 search also overlapped earlier retrieval criteria. The old structured abstract search could only be [partially reconstructed](abstracts.json). Of the three historical periods, only the first matched exactly. The complete first search remained excluded.

The [second population](SCOPE.md) covers 2026 English-language reviews indexed by Europe PMC with accessible text and reference lists. It includes January and August through December. The proteomics subset uses proteome or proteomics vocabulary in the title or abstract. The molecule class subset uses peptide, enzyme or antibody vocabulary in the title and excludes the first subset. Both exclude literal mentions of protein or proteins in title or abstract. The population therefore underrepresents reviews that use the general term. Access, indexing and publication date impose further restrictions.

| Stage | Proteomics | Molecule classes | Total |
|---|---:|---:|---:|
| [New metadata positions](scope.json) | 236 | 306 | 542 |
| [Passed metadata screen](admission.json) | 230 | 255 | 485 |
| [First structural pilot](format.json) | 12 | 12 | 24 |
| [Second structural pilot](edition.json) | 8 | 8 | 16 |
| [Versioned reviews requested and returned](corpus.json) | 210 | 235 | 445 |
| Passed structural checks | 178 | 186 | 364 |
| [Sufficient references and contexts after exclusion](exclusions.json) | 157 | 135 | 292 |
| [One review selected per journal component](placement.json) | 61 | 50 | 111 |
| Assigned to a role | 56 | 50 | 106 |

The pilot rows are reservations deducted from the 485 reviews. All 72 attempts on the 24 first-pilot reviews returned HTTP 500. Those reviews were not retried in the second source. Fourteen of 16 different versioned reviews passed the second pilot. Forty singleton journal components were excluded in total. The remaining 445 reviews were each returned once. Exclusions comprised 42 long bibliographies, 19 article type mismatches, eight publication year mismatches, six previous search term matches, five failures of the CC BY 4.0 link check and one review without a usable author signature. See [the acquisition trace](corpus.jsonl) and [the structural rules](FORMAT.md).

The [historical index](identity_scan.json) covered 7,470,000 and 7,560,000 positions in 249 and 252 input files and 180,000 preliminary positions. These are input counts. Multiple records may denote the same article. Matching available fields cannot rule out unrecorded aliases, related publications or previous model exposure.

## Reference candidates

The 364 reviews provided 35,496 title positions and 2,054 candidate paragraph links. The [exclusion ledger](exclusions.json) records both first reasons and overlapping flags.

| First reason | Title positions |
|---|---:|
| Historical, pilot or earlier catalogue match | 15,888 |
| Identity also in the source pool | 13 |
| Shared reference after the earlier exclusions | 1,573 |
| Retained before checking review capacity | 18,022 |

Across the entire candidate pool, 3,672 positions were flagged as shared and 15 were also source identities. These totals overlap earlier exclusions. Fourteen further reviews lacked 12 eligible titles. Another 58 lacked a remaining linked paragraph. Four of the 14 short reviews also lacked links. The 292 qualifying reviews retained 15,042 candidate titles and 1,033 linked paragraphs. There were 74 eligible journal components in proteomics and 64 in molecule classes, with 27 occurring in both. The assignment kept one review per component and used each selected component in at most one role.

## Independent units and sensitivity

| Assignment | Proteomics | Molecule classes | Total |
|---|---:|---:|---:|
| Audit reviews | 23 | 18 | 41 |
| Delayed feedback reviews | 13 | 16 | 29 |
| Support histories | 10 | 8 | 18 |
| Possible audit questions | 70 | 56 | 126 |
| Delayed observations | 50 | 40 | 90 |
| Terminal journal components | 20 | 16 | 36 |
| Terminal questions | 60 | 49 | 109 |
| Terminal components without an earlier author flag | 16 | 14 | 30 |
| Questions in these components | 49 | 44 | 93 |

Five selected reviews did not fill another complete support history. Of the 106 assigned reviews, 26 carried a match to an available earlier author signature. These included at least one contributing review in five of ten proteomics histories and all eight molecule class histories. Only the evaluation side can be restricted to unflagged reviews while preserving all assigned interventions. The [sensitivity calculation](OVERLAP.md) keeps the full test as primary. The available historical author inventory omits the concurrent heading assignments. Flagging a shared name is an imperfect proxy for a shared author.

Each terminal component contributes one to four questions from one review. The 328 combinations of support history and terminal journal within topic share both rows and columns. The [analysis](ANALYSIS.md) accounts separately for writers, histories and journals. Each terminal journal receives equal total weight within topic.

## Verification

Run `python -B -S source_counts.py` from this directory to check the published stage totals and ledger digests. The eight intake stages logged 561 attempts, 489 returns and 72 HTTP failures. The accounting covers metadata, pilot requests and collection. It does not count requests to the language model. Source reconstruction from the article identifiers requires additional protected material.
