# Article recovery from frozen candidate lists

The [Elicit BioASQ evaluation](https://github.com/elicit/elicit-paper-search-eval/tree/010b6abc530d9e37d9e1fc3bd115f841395dc494) supplies the questions, reference articles and a single provider's frozen results. We compare rankings within the same returned pool. No provider was requeried. BioASQ references are evidence selected for question answering. Other publications can also be relevant. A missed reference can be absent from the candidate pool. The outcome measures reference recovery, with no inference about the accuracy of biological claims.

## Inputs

Save the following files together outside the checkout. The cohort builder checks each SHA-256 before processing. The [provider's description](https://github.com/elicit/elicit-paper-search-eval/blob/010b6abc530d9e37d9e1fc3bd115f841395dc494/README.md) notes that resuming the final query overwrote the original run metadata. BioASQ and NLM terms apply to third-party content. Only aggregate counts and opaque question and family keys are saved.

| File | Bytes | SHA-256 |
|---|---:|---|
| [bioasq.jsonl](https://raw.githubusercontent.com/elicit/elicit-paper-search-eval/010b6abc530d9e37d9e1fc3bd115f841395dc494/data/bioasq.jsonl) | 42,848,562 | `7031ed7d91f6bb07147d1e212914b1eba7a6c7ff8b975741d4e263bac1c1aa69` |
| [elicit_results.jsonl.gz](https://raw.githubusercontent.com/elicit/elicit-paper-search-eval/010b6abc530d9e37d9e1fc3bd115f841395dc494/data/elicit_results.jsonl.gz) | 62,898,641 | `5710792f4afef89d2bd89d16afe9efb52954c42ce7ce1b62f320f1abd2858795` |
| [manifest.json](https://raw.githubusercontent.com/elicit/elicit-paper-search-eval/010b6abc530d9e37d9e1fc3bd115f841395dc494/data/manifest.json) | 1,676 | `a4087747bd1c4ff9ece1003c7634952d0d674717f92a8e8a03123e87671d1714` |

## Eligibility and grouping

Normalize titles and questions with Unicode NFKC, case folding and whitespace between runs of alphanumerics. The [builder](../../../scripts/evidence_lab/attribution_corpus.py) screens whole words in the original question using a fixed dictionary of protein terms with specified inflections. No search reformulations, article metadata or system performance enter this screen. The screen can miss protein names lacking an explicit class term and include incidental mentions.

First link all 5,486 questions by identical normalized question text or any shared gold PMID, DOI or normalized nonempty title. Each connected component defines one family, even if a connecting question fails the screen. Different works with the same title can conservatively combine families. The earliest key in lexical order defines the family identifier before hashing. Retain every matching question including repeats and questions with zero hits. The 673 selected questions span 2014–2025 according to the recorded publication cutoff, which equals the BioASQ year in every source record. Of 570 families, 316 occur only through 2018, 241 only later and 13 in both periods. These are retrospective questions evaluated with a later search system.

## Ranking and scoring

The first 20 of 200 candidates receive review. In index order the methods are the supplied ranking, BM25, coverage, trigram cosine, recency and four reciprocal rank fusions of the original with each alternative. Only question text and candidate titles enter lexical methods. Every tie preserves original order.

- BM25 uses unique query tokens, no stop list, pool document frequency, natural log IDF of `1 + (N − df + 0.5) / (df + 0.5)`, k₁ = 1.2 and b = 0.75.
- Coverage ranks by the number of distinct query words found in the title. Trigram cosine uses unpadded count vectors including spaces and scores empty vectors zero.
- Recency uses descending publication year. Fusion adds reciprocal ranks with offset 60 and one-based ranks.

Credit each gold PMID at most once in the selected 20 positions. All gold lists have distinct, positive PMIDs. Accept decimal PMIDs and numeric PubMed links, ignoring leading zeros. The candidate PMID field contains 1,820 PubMed URLs among the 134,600 eligible records. Remove a leading DOI resolver or DOI prefix and ignore DOI case. Match on PMID, then DOI, then title. At the first matching tier require a unique reference and agreement of both persistent identifiers wherever available on both sides. Reject ambiguous or contradictory matches without fallback. Duplicate records still consume reading slots. This conservative identity check and the term screen differ from the provider's evaluation.

Overlap diagnostics count unique aliases per identifier type, shared aliases, affected families and distinct pairs of affected families over all 200 candidates. Cross-period counts require a candidate on each side of 2018 in different families with no local gold alias in either question. Each diagnostic is separate because a PMID, DOI and title may refer to the same article. Unlabelled candidates can overlap despite family separation. These diagnostics do not imply independence or measure reuse in other datasets.

## Offline reconstruction

```sh
python -B -S -m scripts.evidence_lab.attribution_corpus --inventory ../screening-validation/elicit
python -B -S -m scripts.evidence_lab.attribution_corpus --open ../screening-validation/elicit
```

The first command verifies file hashes and prints the unscored question inventory. The second creates `cohort.json` once or verifies it against a fresh reconstruction, allowing line-ending conversion only. The study needs no model call to repeat this step.
