# From anonymous context to a retrieval matrix

The [format rules](FORMAT.md) define candidate and paragraph eligibility.
For the later study only, [projection.py](projection.py) constructs the
same library for every eligible context in a paper. Each row contains
the twelve [similarity features](similarity.py) in the order below.
Labels are indices into the library in a separate, salted answer key.
No ranker has access to the indices at decision time.

For N titles, a term appearing in d titles has weight
`log(1 + (N - d + 0.5)/(d + 0.5))`. For a query term of frequency f in
the candidate title of length m, multiply its weight by
`2.2 f / (f + 1.2 (0.25 + 0.75 m / mean_length))` and sum over distinct
query terms for BM25. Vocabulary, term frequency and length use the
filtered words in this paper only. A context contains up to 26 words
before and 12 words after the hidden citation.

| Column | Similarity |
|---|---|
| left_bm25 | BM25 for the nearest ten words on the left |
| wide_bm25 | BM25 for the available context on both sides |
| right_bm25 | BM25 for the right side only |
| idf_cosine | Cosine of log-frequency times inverse-document-frequency vectors |
| title_coverage | Fraction of distinct candidate words in the context |
| proximity | Inverse-distance sum of distinct shared word weights, halved on the right, using the larger weight per word |
| character | Dice overlap of the sets of four-character sequences in boundary-padded words |
| bigram | Dice overlap of adjacent word pairs, without crossing the citation |
| stem | Dice overlap of words after simple plural normalization |
| background | BM25 using the citing article title |
| residual | Context BM25 after removing citing-title words |
| dice | Dice overlap of distinct words |

Dice is twice the intersection size divided by the sum of set sizes.
A zero denominator gives zero. Scale each column to a peak of one
within the query, round to millionths and retain zeros when no title
matches. These scores support within-query comparisons, not comparisons
of absolute magnitudes across questions.

Candidate order is a deterministic hash permutation independent of list
position. Neither the index, author identity, publication year, order,
journal, section, cited title identity nor past citation frequency is a
feature. The title fingerprints and author signatures used by allocation
are private. The [unit tests](test_projection.py) check that permuting
the answer assignment and reversing the candidate input enumeration
does not change the matrices. This checks the scorer conditional on the
extracted paragraphs. Paragraph eligibility itself requires a resolvable
citation. It can favour articles with more structured reference lists.

The distinction between a narrow context and context augmented with
document information is motivated by [earlier work on local citation
recommendation](https://aclanthology.org/2020.sdp-1.11/). The outcome
is author link recovery within the selected bibliography. It is not
open-corpus discovery or a relevance judgment.
