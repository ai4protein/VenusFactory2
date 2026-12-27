# Does a narrower literature search change the value of a proposed match?

This separate development question was specified while retrieving the 2019–2021 catalogue, before scoring any observed pairs. The [closed-bank ceiling and stop rule](RETRIEVAL.md) remain unchanged. This diagnostic concerns the reliability of a fixed first recommendation in a smaller library. It does not test superior retrieval. No model calls or learned supervisor evaluations are authorized by this diagnostic.

## A single, observable coverage rule

Consider a broad journal search and a preprint library limited to titles containing the normalized word protein or proteins. Take the [entire eligible cohort](DEVELOPMENT.md) of broad MED queries once each. Restrict the PPR bank by its own literal title words. No simulated deletions, forced replacements or duplicate views. The library is a subset of an already linked collection. Absence from this library does not imply absence of a preprint in the wider literature.

Index this single smaller bank. Use the full bank for its corpus statistics and the same inclusive date filter as in the closed study. Freeze the reciprocal rank fusion recommendation before examining any label. Label a proposed pair one if it is the reported counterpart, zero otherwise. Distinguish a missing counterpart, a present counterpart that was missed and an empty recommendation. Empty lists get probability zero and cannot consume review slots. Report the whole denominator and the subgroup of literal MED title matches. Membership uses stored hashed words. Predictors exclude identifiers, links, dates, venue, authors, source ranks and the reported target. The query literal indicator is observable and enters the models, so its usefulness is tested directly.

## Fixed competence benchmarks

Use 2019 journal records to fit. Choose a method by minimum whole-population Brier loss on 2020, with ties resolved by the listed order. Freeze the fitted models without refitting and describe 2021 performance. Journals can recur. This is a retrospective development partition and all years are ineligible for confirmation.

1. Constant proportion of correct nonempty recommendations among training proposals.
2. Exact normalized title identity with the recommended item.
3. Literal query title indicator.
4. Cosine similarity of the recommended item with the query, using the restricted bank's unigram TF–IDF.
5. Nondecreasing least squares calibration of that cosine on nonempty proposals, linear interpolation and constant endpoints.
6. Ridge logistic regression with intercept and the ten features below. Minimize summed binary log loss plus half the sum of squared coefficients including the intercept. No hyperparameter search.

The ten features are literal query title indicator, exact title match, unigram cosine, adjacent-pair cosine, normalized word edit similarity, normalized fusion score, fusion gap to second place, first-place vote fraction over five methods, ratio of shorter to longer title length, and Jaccard similarity of distinct tokens. Both fusion values divide by 5/61, the maximum possible first score. Missing second score is zero. Compute similarities directly on the recommended title even if it is outside a contributing list. All features are in [0,1]. Use no initial API sort position. Stop if no training recommendations or if a split is empty.

## Distinguish probability accuracy from opportunities for review

Count false matches and missed correct recommendations at probability strictly above one half. At a review budget of floor(N/10), rank nonempty proposals by distance to one half, closest first with independent query pseudonym ties. Count classification mistakes covered. Compute the maximum additional mistakes that could be covered with the same budget and the same frozen classifier. This bound is min(budget, total mistakes) minus mistakes covered. It assumes perfect identification of mistakes and does not measure time saved, expert accuracy or correction of missed retrievals. The review queue and classifications are separate from the decision to install an upgrade.

If this upper bound for the selected 2020 method is below one event per hundred queries in 2021, stop the review allocation advantage claim. Even above that threshold, a gain needs independent testing. Do not substitute the result of a subgroup or another cutoff for the full 2021 denominator. Report gains in probability accuracy separately. A better Brier loss need not change a review decision. Before applying decision policies to this task, separately specify offer construction, learning and audit groups, order, independent support, controls and resolution. Findings on this entire development bank can only be exploratory.
