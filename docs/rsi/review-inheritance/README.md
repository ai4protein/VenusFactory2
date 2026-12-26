# Does a later generation learn a better way to review an upgrade?

[Development](PROTOCOL.md) · [Transfer criteria](TRANSFER.md) · [Findings](results.md) · [Checks and scope](validation.md)

Scientist proposes numerical review rules for literature ranking. Each rule determines whether to continue a provisional change after a second observation. An outer selector decides which proposed review rule survives. The selector uses a fixed criterion. This separation lets us study learned withdrawal decisions while holding trial admission fixed. No deployed route, permission, model default or manuscript changes.

## Reproduce the archived comparisons

Use a clean checkout and Python 3.12, starting in the repository root. The following commands use the standard library. They neither contact a model nor retrieve articles.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_review_inheritance
python -E -X utf8 -B -S -m scripts.evidence_lab.review_headroom
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p 'test_review_a*.py'
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p 'test_review_headroom.py'
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p 'test_review_panel.py'
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p 'test_review_transfer.py'
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p 'test_*review*inheritance.py'
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p 'test_check_review_transfer.py'
```

The first command reconstructs the ordered batches and prompts, verifies response hashes, checks token arithmetic and replays the policy lineage. A second implementation reconstructs every development decision and its error summaries. Two independent implementations then evaluate every checkpoint by supplier fold and document group. The second command computes descriptive bounds using terminal outcomes. These bounds were never available to a deployed rule or to the calibration procedure.

## Evidence trail

| File | Contents |
| --- | --- |
| [dispatch.json](dispatch.json), [calls](calls/), [locked.json](locked.json) | Development inputs, prompt and response records and receipt hashes |
| [decisions.json](decisions.json) | Usage by physical request, failures, logical links, proposals, applied rules and retained generators |
| [development.json](development.json) | Post-selection C outcomes, actions, decision errors, matched exposures and usage |
| [plan.json](plan.json), [methods.json](methods.json) | Local transfer specification lock and later code and acquisition lock |
| [archive.jsonl](archive.jsonl), [titles.jsonl](titles.jsonl), [index09.jsonl](index09.jsonl) | Acquisition attempts including failures, projected response hashes and timing |
| [panel.json](panel.json) | Source and exclusion fingerprints, counts and numerical title-ranking credits |
| [fits.json](fits.json) | Thresholds, calibration scores and selected rules before transfer |
| [results.json](results.json) | Every loss by endpoint, method, path, generation and group, action changes, support and contrasts |
| [evaluation.json](evaluation.json), [headroom.json](headroom.json) | Numerical replay receipt and descriptive analysis of opportunity and calibration regret |

## Source reconstruction

The [GREEKC archive](https://doi.org/10.5281/zenodo.2562939) is *Hackathon – TF-TG literature triage Gold Standard corpus* (GREEKC, 2019, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The transformation uses document IDs and expert judgments from the training file. It omits text and aggregates relevance within disjoint candidate groups. Titles and indexing fields come from [PubMed](https://pubmed.ncbi.nlm.nih.gov/) using [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25501/). The original text, title caches and raw XML are absent from Git. The requests retain bibliographic projections and hashes. Local caches are needed for a source-level replay.

Set `CACHE` to the review cache, a sibling of the earlier `expert-validation` and `passage-validation` caches. The following command verifies the recorded cache without network access.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_review_inheritance --verify-source "$CACHE"
```

For a new acquisition use the commands below in a separate empty cache. Live records, request dates and logged bytes can change. A fresh acquisition is not expected to match an archived request log byte for byte. Preserve the original cache and check projected hashes separately. No rerun of the model is necessary.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.review_archive "$CACHE" --fetch
python -E -X utf8 -B -S -m scripts.evidence_lab.review_archive "$CACHE" --titles
python -E -X utf8 -B -S -m scripts.evidence_lab.fetch_review_index "$CACHE/index09"
```

Queries for the expert endpoint use only six positives in the reserved reference block. The title rankers calculate document frequencies and lengths inside each unlabelled candidate pool. The transfer protocol's statement about vocabulary concerns query construction. Candidate labels never enter those statistics. Each group has six rankings against the same documents. Inference uses the groups, with a second marginal variance across paths. Shared queries, related historical sources, a fixed proposal bank and common calibration constrain generalization.
