# Transfer from assessment of passages to decisions on new topics

[Results](results.md) · [Analysis plan](PROTOCOL.md) · [Source checks](validation.md) · [Paired outcomes](results.json)

This evaluation asks whether a decision rule inherited from an earlier literature study can make better choices when the test topics and outcome labels change. The [2006 calibration](https://dmice.ohsu.edu/trec-gen/2006data.html) and [2007 evaluation](https://dmice.ohsu.edu/trec-gen/2007data.html) use passage judgments from TREC Genomics. The task ranks titles among judged documents. A hit denotes a paper with at least one judged passage relevant to its topic. The study has no intervention or clinical outcome.

## Reproduce without network access

Run these commands with Python 3.12 in the repository root. No language model, browser, service credentials or third-party package is needed.

```sh
python -E -X utf8 -B -S -m unittest discover -s tests/rsi -p "test_*passage*.py"
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_passage_transfer
python -E -X utf8 -B -S -m scripts.evidence_lab.check_passage_transfer
```

The evaluator checks the [locked analysis](plan.json), historical receipts and the [topic inventory](inventory.json). It reconstructs the paths from archived calls and replays the experiment from the [numerical panel](panel.json). Each topic contains nine pools with 16 scores each. Rows in `results.panels[arm][method]` are indexed by learning path, generation and assessment topic in inventory order. Paths start at 1 and generations at 0. The arrays use zero-based positions. Each cell is the mean two-period opportunity loss in percentage points over 78 proposals.

The primary method is `xy`. It reuses the initial gate selected by the inherited procedure and fits a terminal cutoff on the sum of the first two signals. The alternatives are the first signal alone (`x`), unconditional continuation after the gate (`continue`), the inherited review (`mm`), permission learned for that review (`permit`) and unconditional use (`all`). The permission analysis is descriptive. Only the [eight named contrasts](PROTOCOL.md) enter the adjustment.

## Source reconstruction

For an audit of the underlying metadata, the original layout places the repository next to `expert-validation` and `passage-validation`. The former holds the historical [indexing snapshots](../index-transfer/README.md). The latter holds the following four files under their local names.

| Source | Local name |
|---|---|
| [2006 raw judgments](https://dmice.ohsu.edu/trec-gen/data/2006/trec2006.raw.relevance.tsv.txt) | `data_2006_trec2006.raw.relevance.tsv.txt` |
| [2006 official topics](https://dmice.ohsu.edu/trec-gen/data/2006/topics/2006topics.txt) | `data_2006_topics_2006topics.txt` |
| [2007 raw judgments](https://dmice.ohsu.edu/trec-gen/data/2007/trecgen2007.all.judgments.tsv.txt) | `data_2007_trecgen2007.all.judgments.tsv.txt` |
| [2007 official topics](https://dmice.ohsu.edu/trec-gen/data/2007/2007topics.txt) | `data_2007_2007topics.txt` |

The [request log](requests.jsonl) records the file identifiers and hashes. The [title request log](metadata.jsonl) includes the request and response digests for PubMed EFetch. Only titles and IDs were retained from the returned XML. With the four source files and the prior historical snapshot available, the first command below obtains missing title pages over the network. Skip that command if the original cache is present. Newly retrieved pages may differ. The second command checks the numerical results against the pinned input snapshot. An updated corpus must be evaluated separately.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.fetch_passage_titles ../passage-validation
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_passage_transfer --verify-source ../passage-validation
python -E -X utf8 -B -S -m scripts.evidence_lab.check_passage_source
```

The repository omits the source text, raw labels, and title caches. This limits source reconstruction without the historical snapshots. The complete numerical replay is independent of those files.
