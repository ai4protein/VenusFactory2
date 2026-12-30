# Recovering a masked citation

## Measurements and comparators

Use [the frozen matrix columns](SIMILARITY.md) without further access
to text. Score the author's cited title against every retained title
from the same bibliography. Average reciprocal rank (MRR) is primary,
higher is better. Within any tie take the exact expectation over all
uniformly random permutations. This gives the average of reciprocal
ranks in the tied interval, not the reciprocal of its average rank.
Round each utility to the nearest millionth, resolving half ties to even.
Secondary outcomes are expected first place, expected top five,
and the fraction of other titles outranked with ties worth one half.
Retain secondary metrics for evaluating the same decisions. Do not
retune for those metrics.

A diagnostic reverse task ranks the recorded paragraph among four
paragraphs in its own panel, using the same column scores for the
recorded title across the four queries. No candidates come from
another panel. Recompute adaptation and choices under this outcome.
Per-query scaling can affect between-paragraph rankings. This sensitivity
shares documents, answers and algorithms with the main task and cannot
count as independent replication.

The eight methods in [retrieval.py](retrieval.py) are indexed from zero.

| ID | Method |
|---|---|
| 0 | BM25 on all available words in context |
| 1 | IDF cosine |
| 2 | Distance-weighted overlap |
| 3 | Character four-gram overlap |
| 4 | Token Dice overlap |
| 5 | BM25 on the nearest ten preceding words |
| 6 | Reciprocal rank fusion of 0 to 5 |
| 7 | Regularized conditional logit using all twelve columns |

Fusion sums six expected reciprocal ranks with an offset of 60.
Round each contribution to a trillionth before summation.
For logit use a softmax over each bibliography. Start with all
coefficients zero. Run 200 full gradient steps of size 0.30 to
maximize the mean log probability of the recorded index less
0.015 times the squared coefficient norm. Fit the 320 contexts in
the [20 fit journals](ALLOCATION.md) only. Use features on the unit
scale and round weights to millionths once at the end. Sort by the
integer dot product. No author sees or revises the coefficients.
Also report the scores of every standalone method on all terminal
queries, including the best single method in hindsight.

## Episodes and timing

Two papers from one journal are ordered by recorded date. A1 and
A2 are the two sets of four contexts in the earlier paper. B1 and
B2 are two sets of four in the later paper. The order within each
paper is the hash order chosen during pairing. This is a constructed
sequence of information releases, not observed research activity.

For each starting method p in 0 through 7 and offset pair x,y use
the triple p, p+x, p+y modulo eight. The primary offsets are (1,2),
(2,5), (3,7). A second set uses (7,4), (6,4), (5,7). There is no
overlap in unordered triples. Use primary triples for adaptation
and main evaluation. Change the triples only at test for a transfer
check. Each method occupies each role three times per set. Assign
each triple to stratum (p+k) modulo four, where k is the zero-based
offset-pair index. Strata balance offset types. They share queries.

For every triple first install p+x if its mean A1 utility strictly
exceeds p's. The resulting keeper faces the new offer p+y. Only if
p+x was installed can p be restored. Every rule has identical legal
actions in the same slot. The [learning rule](MEMORY.md) sees A1 and,
by default, A2. Alternatives to A2 are A1 again, B1, and the next
journal's A2 in cyclic allocation order. Only default choices can
enter self-review. B1 is never used to select a retrieval method
that is subsequently audited on B1. Evaluate all legal actions on B2.

For adaptation update after each of four batches. Under aligned
feedback use the same journal's B2 utilities. Under reassignment
replace its complete eight-method B2 vector by the next journal's
in that batch, wrapping at the end. Preserve the original question,
action, proposal identities and the marginal distribution of the
eight-dimensional vector. The distribution conditional on eligibility
can change. The empty state has seen no answers. Use [the same root](trial.py)
everywhere. It bins the audit difference, assigns the later gain as
credit with weight one and scores an alternative by d + 0.5 m n.
Its approval score is d. All programs break score ties in the order
keep, install, restore. No test journal updates a shared state.
