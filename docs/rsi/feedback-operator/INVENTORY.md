# Publication-level recovery of curated topics

## What the observations measure

Douglas Teodoro (2020), [UPCLASS: a Deep Learning-based Classifier for UniProtKB Entry Publications](https://doi.org/10.5281/zenodo.3672781), Zenodo, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), provides the topic assignments. We lowercase topic strings, aggregate rows by publication, exclude previously inventoried records and title aliases, and use bibliographic titles as inputs. [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/) supplies the separately obtained title metadata. The attribution for the curated labels does not confer redistribution rights over titles.

The task asks how often a title-based ranking places papers carrying a particular topic among the first ten positions. A missing topic earns no credit. The absence of an assignment does not establish that a human rejected the paper as irrelevant. Topic recovery cannot establish the truth of an assertion in a paper. The ten topics reuse the same papers in each pool, and an article can have several topics. The group is the sampling unit.

## Source and eligibility

The [builder](../../../scripts/evidence_lab/operator_panel.py) is offline. It uses the neighboring local directories `upclass-titles-validation` and `upclass-feasibility-validation`. Its only UPCLASS input is `upclass_labels.tar.gz`, with SHA-256 `f78b174f6d99b8dae68cca9b20089efc2f605733beeb08d420b1472463b49e0e`. It streams the pinned member in memory. Only the decimal PMID in column two and the topic strings separated by `||` in column six enter the analysis.

The [original encoding code](https://github.com/dhteodoro/upclass/blob/9e6ac765e469078d323ab0af5e7ff0d23cc5f6cd/input/utils.py#L11-L33) uses a composite record key and lowercases the topic strings. Lowercasing reconciles two spellings of the unclassified marker. Our document-level outcome takes the union of all lowercased topics across every row sharing the same PMID and omits this marker. A paper with a concrete topic and the marker retains its concrete topic. The original [development and test memberships](https://github.com/dhteodoro/upclass/blob/9e6ac765e469078d323ab0af5e7ff0d23cc5f6cd/input/regressors.py#L24-L40) require separate files. This study defines its own split. No claim is made about overlap in the original split.

The [title reader](../../../scripts/evidence_lab/operator_titles.py) checks the local source ledger, identifier inventory, historical exclusions and title availability. Normalize titles with Unicode NFKC and case folding. Join runs of Unicode alphanumeric characters with one space. Exclude unavailable and empty titles, historical title matches and every member of a duplicate normalized title set. Perform title exclusions before dropping papers with no specific topic. This ordering prevents loss of a label from turning one copy of a repeated title into an eligible document. Undetected aliases, related subject matter and prior model exposure remain possible.

Sort eligible PMIDs by the ascending SHA-256 digest of ASCII `vf-operator-split-v1|` followed immediately by the canonical decimal PMID. The first 30,000 papers form the sole training corpus. Divide the remainder into consecutive groups of 300 papers and omit any trailing incomplete group. In each group take the first 100, second 100 and final 100 papers as three disjoint pools. No outcome counts or class-balancing steps enter the partition. Document order in a pool is the hash order.

The fixed topic order is expression, family & domains, function, interaction, names, pathology & biotech, ptm/processing, sequences, structure and subcellular location. These are category names in the source vocabulary. A paper contributes once to the training corpus and once to each applicable topic frequency.

## Training statistics

Split a normalized title on spaces. Use three vocabularies of distinct terms per document, comprising individual words, ordered adjacent word pairs and contiguous three-character strings. Character triples include internal spaces and no added boundary symbols. For each vocabulary retain terms present in at least two training titles. Statistics are fitted once, without any contribution from evaluation titles or annotations.

Let $N$ be the number of training papers, $M$ the total number of training word occurrences, $K$ the number of training papers assigned to the topic, $d$ the number containing the term, and $h$ the number both containing it and assigned to the topic. The log enrichment $L$ compares a topic's document frequency with that of the whole corpus after smoothing toward the corpus frequency with four additional observations. The inverse document frequency $I$ is used for words.

$$
L=\operatorname{round}\left(10^6\ln\frac{Nh+4d}{d(K+4)}\right),\qquad
I=\operatorname{round}\left(10^6\ln\frac{N+1}{d+1}\right).
$$

Use Python's nearest-integer rounding with ties to even. Subsequent arithmetic uses integers. In the table, $f$ denotes the number of occurrences of a word in the candidate title and $m$ its full word count, including words outside the vocabulary. Each sum is over distinct retained terms in that title. Replace a zero denominator by one. Floors round toward negative infinity, including for negative scores.

| Method | Score for a document and topic |
| --- | --- |
| 1. Word coverage | Count of words with $h\geq2$ and $L>0$ |
| 2. IDF-weighted coverage | Sum of $I$ over words meeting the same two conditions |
| 3. Word enrichment | $\sum L$ |
| 4. Mean word enrichment | $\lfloor\sum fL/m\rfloor$ |
| 5. TF-IDF centroid | $\lfloor(\sum f I^2 h)^2/\max(1,\sum(f I)^2)\rfloor$ |
| 6. BM25 with positive enrichment | $\sum\lfloor22fM\max(L,0)/((10f+3)M+9Nm)\rfloor$ |
| 7. Word-pair enrichment | Floor of mean $L$ over distinct retained adjacent word pairs |
| 8. Character enrichment | Floor of mean $L$ over distinct retained three-character strings |

Method 5 compares a raw-TF title vector with the sum of binary training-document vectors for the topic, weighting both vectors by $I$. It omits the squared norm of the topic vector because that is constant across papers. Method 6 uses BM25 length and frequency saturation with $k_1=1.2$ and $b=0.75$. Terms without positive enrichment have zero weight in that score.

## Ordering and credit

Rank papers by decreasing score. Break every tie by earlier hash order. Starting from the eight complete within-pool rankings, methods 9–16 respectively combine methods (1, 2), (3, 4), (5, 6), (7, 8), (1, 2, 3, 4, 5, 6), (4, 6, 7, 8), (2, 7, 8) and (1, 2, 3, 4, 5, 6, 7, 8). For every position $r$, starting at one, each contributing method adds $\lfloor10^9/(60+r)\rfloor$. Sort sums in descending order with the same tie rule. This fusion uses positions among the 100 candidates. It never uses topic membership in the pool.

For each pool, complete the 16 rankings for all ten topics before looking up held-out labels for credit. Each of the first ten articles earns 1,000 basis points if it carries the topic. Sum these credits. Retain zero-credit pools. The numerical file stores one sequential group identifier in `topic` and an array in `reviews` in topic, pool and method order, with dimensions 10 × 3 × 16. No individual titles, identifiers or rankings enter that file.

## Closed inventory and opening conditions

From the repository root, the following call checks eligibility and produces only the inventory. The inventory includes counts, the vocabulary and methods, the title-reader audit and digests covering the assignment, training identifiers, normalized titles and grouped label sets. Inventory digests hash compact UTF-8 JSON with sorted object keys, literal Unicode and no trailing newline. Topic sets are sorted before hashing.

```python
from pathlib import Path
from scripts.evidence_lab.operator_panel import build

inventory = build(Path(".."))
```

This call neither fits rankers nor computes any retrieval scores. Scoring requires an explicit Boolean `score=True` and the local `frozen.json` receipt in this study directory. It must cover `slots.json`, `decisions.json`, `inventory.json`, `PROTOCOL.md`, `locked.json` and the three repository modules `operator_panel.py`, `operator_episodes.py` and `operator_titles.py`. All receipt keys are repository-relative paths with SHA-256 digests of the file bytes. Every listed path must stay in the checkout. Before fitting, the reconstructed inventory must agree with the frozen one. The receipt and files are checked again before returning a panel. This local integrity check provides no independent timestamp or external custody.

The [synthetic tests](../../../tests/rsi/test_operator_panel.py) exercise duplicate removal, lowercased unions, score arithmetic, tie resolution, complete-group assignment, annotation isolation and missing or changed receipts. They use temporary fixtures and no article caches.
