# Panel capacity and priority

The [eligibility screen](ELIGIBILITY.md) establishes candidate identities. Use those identities to assess sample capacity before constructing a single similarity matrix. The file [capacity.py](capacity.py) accepts only a journal component, prior allocation flag, article position, issue year and available author signatures. The 2010–2014 pool supplies training and feedback for revisions. The 2015–2019 pool supplies independent evaluation. No selected journal component, article slot or observed author signature may recur within or between allocations. Differences in signature formats can leave unobserved dependence.

## Question sets

Prefer 36 articles per journal, in three sets of 12. The earliest set supplies a pool of potential immediate audit questions. The middle set supplies a separate delayed observation after each decision. The last set supplies all 12 queries for the common endpoint. The titles presented for a question come exclusively from its own set. This design keeps all three title lists disjoint. Equal issue years at a boundary remain possible and are counted. Only the separation between training and evaluation is strict by construction.

If capacity is insufficient, use 24 articles. The earlier set then supplies seven possible audit questions and five delayed observations with distinct queries but shared title candidates. The last 12 articles still supply an entirely separate evaluation set. Both designs allow five revisions with one immediate and one delayed observation per turn.

## Priority and capacity

Use the SHA-256 ordering of the canonical study salt, purpose and opaque key. For evaluation, prefer journals outside all four prior allocations, then use the journal ordering. For training, prefer components too small in the later period to contribute an evaluation set. Within that ordering use previously assigned journals first, with the hash as a final tiebreak. Attempt one evaluation, one training and one evaluation assignment repeatedly until neither can grow. A failed journal consumes no signatures. Within a journal take articles in hash order, skipping author conflicts, and retain the first complete set. Order the chosen papers by issue year and a fresh purpose-specific position hash.

Set the evaluation cap to 384 journals. Compare requests for 120, 100, 80, 60 and 40 training journals, each intended for one fitting set and four teaching waves. Apply the following criteria in order.

1. Take the first 36-article design in descending order of training count with a complete training assignment of at least 60 and at least 144 evaluation journals.
2. If none qualifies, apply the same criterion at 24 articles.
3. If neither qualifies, take the first complete assignment at 36, then 24 articles with at least 40 training and 96 evaluation journals. Treat that design as exploratory.
4. With less capacity, publish the counts and reassess the frame before any scoring.

Publish all ten capacity estimates. Do not use article text, feature values, retrieval performance, writer outputs or decision counts in this choice. These are feasibility thresholds, not a power calculation. Preserve the first complete assignment under the rule even if another design would later look more informative.
