# Forming independent sets of journals

## Scientific target

Use the programs already written for [heading linkage](../adaptive-audit/WRITERS.md) to study retrieval of an author's cited title from the surrounding text. The test changes query type, publication dates and the population. The comparison concerns transfer of numerical decision rules. It cannot establish that a model reasoned about the cited claims. Another reference could support the same statement.

The [structural pilot](EDITION.md) found too few reviews with many usable contexts to treat one review as a full history. Construct each decision history from several reviews in the **same stratum**. Evaluate the resulting actions on unseen journals from that stratum. A decision cannot receive any information from the evaluation journals.

## Assignment before measuring similarity

Use [eligible identities](EXCLUSIONS.md) only. Hash the canonical JSON array of the string `review-placement-2026-1`, a purpose and the arguments listed in [placement.py](placement.py). The study uses the two specified strata and a single assignment. Do not select a placement by outcomes or a rule's recommendations.

1. Process journal components in hash order. Within a component prefer the review with the largest number of eligible contexts capped at five, then break ties by a separate hash. Reject a review sharing any available author signature with a previously selected review. Accept at most one review per journal component across both strata. This procedure favors reviews with many distinct usable references. Name signatures are imperfect.
2. Within each stratum order the selected reviews by an independent purpose hash. Reserve the first third, rounded down, for evaluation. Each supplies up to four contexts with equal weight within the journal. A journal with one, two, three or four contexts receives the same total weight. No unused context goes to another role.
3. From the remaining reviews form histories with seven potential audit questions and five separate delayed questions. Fill the audit set first. For each role choose the largest available contribution not exceeding the remaining need, capped at five per review. When none fits, use the smallest available contribution exceeding the need and discard excess contexts. Break ties by a separate hash. A contributing journal cannot serve any other role, history or stratum. Stop when 12 contexts can no longer be assembled. Preserve the unassigned count. This greedy construction is not a proof of maximum packing.
4. Record all capacities. The reassigned-delay control requires at least two histories per stratum. Journal resampling requires at least two evaluation journals per stratum. If either is impossible, stop for a new design decision with the numerical features unopened. Meeting these minima has no implication for statistical power.

## Construction of a question

For each contributing review choose the required number of distinct paragraph links by a purpose-specific random order. Create one panel containing their recorded reference titles, then fill it with a random sample without replacement from the remaining eligible titles of that same review to reach 12. Shuffle the 12 options independently for every question. Shuffle the audit and delayed questions within each history separately. A different role cannot have the same journal, article, reference identity or exact retained author signature.

Reserve separate random seeds for support and evaluation after the journal assignment. Commit their digests before calculating retrieval features. Neither questions nor replacement draws can depend on policy performance. A match is the recorded citation. Evaluate the rank of that title, with ties broken by the randomized option order. The inputs are [12 fixed covariates](../citation-feedback/similarity.py). The common vocabulary for the background feature comes from the citing title. It is recomputed for the citation task, while rankers, priors and method weights are fixed by the original heading study.

## Units

Every support history in a stratum is evaluated on the same complete set of reserved journals in that stratum. This is a crossed design. Do not consider all combinations of histories and journals independent. The two strata receive equal weight. No review text or citation context is given to a model. Reusing the programs adds no writing opportunity and no additional model tokens.
