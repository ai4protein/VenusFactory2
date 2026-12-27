# Execution and verification notes

## Catalogue

The first pagination attempt stopped after returning a repeated identifier across two pages. The [original receipt](cursor_failure.json) remains part of the audit. The subsequent [date-partitioned retrieval](RECOVERY.md) retained 9,902 earlier unique projections and retrieved the remaining 14,332 journal records by identifier. The combined 24,234 records were distributed across 2019 (4,303), 2020 (8,167) and 2021 (11,764). Of these, 5,031 contained the literal title terms.

The journal records identified 24,231 distinct preprint numbers. Exact queries returned 23,763. The second pass returned none of the 468 missing numbers. An unresolved reference supplies no evidence that the preprint was absent at publication. All 547 attempts, including four HTTP 503 responses and one HTTP 500 response, are in the [retrieval log](dated_log.json). The [collection receipt](dated_collection.json) records 542 successful requests. No article title or abstract enters the public log.

## Reproduction boundaries

The initial full exclusion replay stopped when an older loader registered a different module named inventory. [The loader](history.py) now restores both module bindings after success or interruption. The next replay uses the same cached projections. The [exclusion inventory](residue.py) includes rejected components and unresolved identifiers for later screening. Empty version lists, lists containing only the current identifier and missing lists can have the same projection. They cannot establish a complete version history. Missing or malformed sources can prevent unobserved relationships from joining a component.

A synthetic full-vote case in [the smaller library](narrow.py) produced a normalized score of 1.0000000000000002 because the sum of five reciprocal votes differed from 5/61 in the last bit. The feature is capped at one. Ranking is unchanged. For logistic estimates, a solver with a different stopping criterion can meet the same gradient tolerance yet differ enough to affect the last digit of a rounded loss. Episode checks use the frozen solver's actual probabilities and independently reconstruct the allocation and integer loss arithmetic. An initial test expected three distinct decisions across constant and evidence-based first-wave strategies. A mix of actions gives a fourth pattern. The corrected test checks identical choices among all learners and the exact actions of the constant controls independently.

## Interpretation

Each broad record met a search condition on a protein term in a title or abstract. The study did not classify the scientific focus of each work. Neither a recorded version link nor a match on a pair of titles establishes that two reports should be combined in an evidence synthesis. All comparisons are offline, with retrospective bibliographic data. The manuscript, production policy and deployed service are outside these experiments.
