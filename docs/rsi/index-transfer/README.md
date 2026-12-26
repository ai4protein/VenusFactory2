# Transfer to manual literature indexing

This test reuses the [inherited generators](../generator-inheritance/README.md) and the [independent supplier bank](../trial-learning/README.md). It evaluates two levels of calibration on records with a different outcome definition. The queries are titles. The target is overlap of structured indexing terms. Neither a subject assignment nor its absence is a judgment of clinical relevance.

Read the [protocol](PROTOCOL.md), [results](results.md) and [verification record](validation.md). No new agent call or new generation of policies is part of this test.

## Offline evaluation

The archived [panel](panel.json) contains numeric scores only. Use Python 3.12 or later in the repository root. No credentials or network access are needed.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_index_transfer
python -E -X utf8 -B -S -m scripts.evidence_lab.check_index_calibration
```

The first command verifies the archive inputs, replays both development histories and recalculates the two sets of outcomes. The second computes the paired loss panels and simultaneous contrasts with an independent implementation. The calibration unit is one pair of groups. A path's score on the pair is the mean over both document directions and both supplier directions. Losing a trial can incur a cost even when the proposal is later withdrawn.

## Source reconstruction

The source is [PubMed](https://pubmed.ncbi.nlm.nih.gov/) from the US National Library of Medicine. The data used for this evaluation are a derived sample, prepared in December 2026. The authors' derived labels and analyses carry no NLM endorsement. See [NLM data terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html) and the [E-utilities service](https://www.ncbi.nlm.nih.gov/books/NBK25501/).

The [NLM indexing FAQ](https://www.nlm.nih.gov/bsd/indexfaq.html) describes how the methods of indexing changed over time. We check the indexing method on each record in addition to its completion year. The [NLM description of the indexing field](https://www.nlm.nih.gov/pubs/techbull/ja18/ja18_indexing_method.html) explains the XML attribute. No selection uses a physician's assessment of a patient or an experimental result.

The [acquisition module](../../../scripts/evidence_lab/fetch_mesh_records.py) uses the publication-date field with four quarterly PubMed searches and an annual count. Its annual expression is

```
("protein"[Title] OR "proteins"[Title]) AND english[la] AND 2008[dp] AND medline[sb]
```

The request log identifies responses by digest. Descriptors and titles stay in the local source cache. The broader label credits a shared parent descriptor even when only its qualifier has the major flag. The strict label requires the flag on the descriptor itself in each article. Both use the same queries, candidates, order and title ranks. A generic shared descriptor can give credit for a broad relationship. The exercise does not identify a relevant clinical recommendation, biological function or experimental discovery.

For an independent source check the original sibling cache `../expert-validation` must contain the manifest, projected page files and prior-document exclusion sets. With these files present use

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.check_mesh_panel ../expert-validation
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_index_transfer --verify-source ../expert-validation
```

For a new snapshot, use a separate sibling directory. The first command in the next block contacts NCBI. The second requires both earlier citation caches and their historical exclusions. PubMed is updated over time. An independent retrieval may differ from the archived snapshot and cannot replace it silently.

```sh
python -B -S -m scripts.evidence_lab.fetch_mesh_records --fetch ../new-index-snapshot
python -B -S -m scripts.evidence_lab.fetch_mesh_records --exclusions ../new-index-snapshot
```
