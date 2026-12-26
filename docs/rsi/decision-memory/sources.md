# Protein literature transfer from expert relevance judgments

## Source and scope

[RELISH v1 on Figshare](https://doi.org/10.6084/m9.figshare.7722905.v1) supplies seed and candidate PubMed identifiers and judgments of relevance. The [database paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC7291946/) describes the annotation release as CC0 and reports a separate 400-seed blind test. This retrospective study uses the accessible v1 archive. It makes no claim to have run that blind test. Expert judgments concern related literature within a preselected pool. They cannot establish completeness across PubMed or validate a biological hypothesis.

The [archive](https://ndownloader.figshare.com/files/14376173) is a 978,490-byte gzip file. The SHA-256 of the compressed file is `1c592f487af7e0b5ca3113a1ea8f49662135efd90cbd3b28da5712f4b351986a`. The [acquisition script](../../../scripts/evidence_lab/fetch_relish.py) obtains titles from [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/) by PubMed identifier. The source annotation license does not determine rights in independently supplied bibliographic text. The release excludes raw titles and annotator profiles. Local title records may differ on a later retrieval. The panel records one digest of the normalized title dictionary to detect such differences.

## Eligibility and grouping

The [builder](../../../scripts/evidence_lab/relish_corpus.py) normalizes title strings using NFKC, case folding, and Unicode alphanumeric words joined by single spaces. The same [term screen](../../../scripts/evidence_lab/attribution_corpus.py) used in the BioASQ study is applied to the seed title. It identifies explicit protein terminology and can miss other protein-related questions. Missing or empty normalized seed titles cannot qualify.

The [prior-publication exclusion](exclusions.md) applies both to seed identifiers and to candidate identifiers. For every eligible seed, flatten the rating groups within each response, normalize identifiers to positive decimal strings and retain the intersection of candidate sets across responses. Different responses may disagree. A contradictory rating within one retained response invalidates the build. Repeated identical identifiers in an annotation receive at most one vote. The source reader also checks the archive digest, response schema and identifier format.

Remove the seed article itself, earlier identifiers and candidates without populated normalized titles. Require at least 20 candidates after exclusions. No minimum number of relevant articles or minimum observed gain is required. The metadata counter for invalid and repeated identifiers refers to occurrences removed within responses. The intersection counter counts distinct candidates lost per seed. Subsequent counters refer to candidate positions per seed. Every retained position within a seed is a different PubMed identifier.

Link retained seeds whenever any of their seed or candidate identifiers or normalized titles match, including across roles. Take the transitive closure of those links. Within each connected component, the lexicographically smallest seed PMID string determines the family key. The family and topic keys are the SHA-256 digests of `vf-group|seed` and `vf-topic|seed` respectively. All linked seeds remain together. These identifiers do not guarantee independence from unobserved common authors, assessors or overlapping research topics.

## Rankings and credits

Order each pool by the ascending SHA-256 digest of `vf-rel|seed|candidate`, with the two identifiers written as canonical decimal strings. Score only the normalized seed and candidate titles. The common hash order breaks ties, independent of source position, annotation category and method. Ranks start at 1 and are aligned to that same pool order. The methods appear in the following order.

1. BM25 sums distinct matched query terms with *k*₁ = 1.2 and *b* = 0.75. For a pool of *N* titles containing a term in *d* titles, IDF is ln(1 + (*N* − *d* + 0.5)/(*d* + 0.5)).
2. Coverage counts distinct shared words.
3. Character trigram cosine uses raw occurrence counts including spaces.
4. Word TF–IDF cosine uses raw term counts times the same local IDF in both vectors. Query-only terms contribute to the query norm.
5. Jaccard similarity uses the intersection and union of distinct words.

A zero denominator yields zero similarity. Ratings enter only after the rank arrays have been constructed. Each position stores five ranks, graded credit and strict credit. Graded credit averages 10,000 for relevant, 5,000 for partially relevant and zero for irrelevant over all responses to that seed. Strict credit awards 10,000 only for relevant. Round each exact rational mean once to the nearest integer with ties to even. The field `annotators` counts source responses to that seed, without inferring distinct people.

## Reconstruction from source files

Only the first command requires network access. The second checks the publication exclusion manifest. The third reports the inventory, pool sizes and connected components without calculating ranks or credits. The fourth writes the numerical transfer table once or compares an existing table against the reconstructed bytes. All commands run from the project root and use the standard library.

```sh
python -B -S -m scripts.evidence_lab.fetch_relish ../memory-validation --fetch
python -B -S -m scripts.evidence_lab.relish_exclusions ../memory-validation
python -B -S -m scripts.evidence_lab.relish_corpus --inventory ../memory-validation
python -B -S -m scripts.evidence_lab.relish_corpus --open ../memory-validation
```

The [synthetic tests](../../../tests/rsi/test_relish_corpus.py) check permutation invariance, transitive links, empty inputs, conflicting identifiers, response intersections, fractional credits and resistance to accidental archive replacement.
