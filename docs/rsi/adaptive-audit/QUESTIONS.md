# Retrieval questions and verification

## Inputs and outcome

Construct a query from the primary and secondary subject descriptors in the archived MEDLINE record. Candidate documents are the 12 filtered titles within the same journal and article set. The unique recorded target is the article from which the query originates. Other titles may be relevant. This task evaluates bibliographic linkage. It does not establish research validity or test a biological intervention.

Each question has a fresh order of 12 candidates, a matching index in that order and 12 similarity values for each candidate. The [similarity implementation](../citation-feedback/similarity.py) uses BM25 on the first ten primary words, all descriptor words and secondary words, TF–IDF cosine, title coverage, a position-weighted overlap, character four-grams, bigrams, stem overlap, BM25 on common title words, BM25 on uncommon query words and word Dice. A common word occurs in at least three titles. The primary list is reversed for the proximity and bigram interface, following the [previous construction](../heading-link/heading_features.py). Position refers to the order of words after the deterministic descriptor ordering. Each column is divided by its within-question maximum and rounded to integer millionths, with an all-zero column left unchanged.

## Sets and order

After the [assignment](ALLOCATION.md) has been verified, draw independent 32-byte random seeds for fitting, each of four teaching waves, pre-decision and delayed questions in evaluation, and terminal evaluation. Order query slots using the digest of the draw, plan, journal index, panel and purpose. Order candidate slots with a second purpose and the question index. Ties in retrieval scores use the resulting option order. Store these draws with the private numeric shards. A matching index in one question tells the agent nothing about the ordering for another question.

For 36 papers, use all 12 queries in the first panel as possible audits, the first five randomized queries from the second panel for feedback and all 12 queries in the final panel for the endpoint. For 24, use the first seven and last five queries of the earlier panel as the respective audit and delayed sets. The final panel remains independent in both designs. Every delayed probe has exactly one predetermined turn. A controller must select an unused audit before it can access that question's answer.

## Opening sequence

Commit to every numeric shard before any model call. A separate process reconstructs all columns from the authenticated input projections with the [scalar implementation](../heading-link/heading_review.py). It verifies the serialized bytes including order and matching indices. The projection process has no scoring policy. It reports integrity, counts and digests only. The two implementations share the original field projection and schedule, so numerical agreement alone cannot rule out mistakes in those steps.

Fitting and teaching data may inform development only through the specified writing procedure. Evaluation support stays outside the writing process until the complete writer archive is frozen. Endpoint matrices and answers remain separate until the support decisions, their replay and the analysis contract are committed. Opening a set requires the corresponding saved bytes. No new draw can replace a missing shard. Public numerical records contain no tokens from the titles or headings. Code-level access guards and checksums provide an audit trail under cooperative execution. They cannot exclude a privileged person intentionally consulting an original source.
