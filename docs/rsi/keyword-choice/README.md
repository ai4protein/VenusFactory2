# Sampling for an evaluation of author word recommendations

This directory reports a blinded sample assessment for three topics in protein-related literature. The proposed task is to suggest two title words that recur in the publisher-supplied author keywords. The task concerns bibliographic descriptions and cannot measure experimental success. The [field documentation](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/el-KeywordList.html) identifies the publisher-supplied keywords. The scope and limitations of this metadata are described in the [NLM notice](https://www.nlm.nih.gov/pubs/techbull/jf13/jf13_pm_keywords.html).

## Sample construction

We fixed the [queries](COUNT.md), [identity exclusions](IDENTIFIERS.md), [assignment](ASSIGNMENT.md) and [leakage checks](MASKING.md) in stages before accessing the corresponding data. The search covered 2017, 2018, 2019 and 2021. The three four-year unions returned 17,251 antibody, 12,599 enzyme and 16,669 peptide records. Across the twelve individual topic and year searches, 45,784 distinct publication numbers remained before exclusions. We removed 4,071 that appeared in multiple cells and 6,204 additional historical matches. The resulting 35,509 publications entered the metadata check. We checked the translated field expressions against all 27 retrieval responses. The first local parsing error and its resolution are in [the preparation record](PREPARATION.md).

The [inventory](inventory.json) records each cell and the count after each exclusion. We checked [historical fingerprints](earlier_commitments.json) over five identifier sets, 2,859,635 normalized title signatures, 662,674 DOI signatures and 62 probe signatures. Overlap beyond these recorded identities remains possible. Name variants and missing identifiers can hide repeat authors. Common names can remove unrelated authors. Grouping by journal cannot guarantee publisher independence.

The metadata collector kept numerical candidate features separate from a sealed vector for each article. The sampling checks cover response identity, ordered batch membership, evidence file hashes, the existence of the separate payloads and the recorded commitment to each payload. They do not read the payload contents or verify their bytes. An authorized future analysis would first have to reconcile all commitments. No candidate identities, journal keys, article numbers, author keys or keyword vectors are published.

## Two of three topics fell short before scoring

The [request log](eligibility_requests.json) contains 245 attempts for 243 batches. Batches 6 and 53 each returned HTTP 400 once. Both succeeded on the second attempt with the original query and identifier set. We retained both failures. No publication was substituted. The first HTTP error is known only from its receipt. For the second a small response fragment was classified in memory as a structured error. The causes remain unknown.

The [flow table](capacity.json) counts papers first, followed by the number of journals in parentheses. A journal could contribute to several topics before assignment. Every journal was then assigned to at most one topic. We observed 46,684 author keys across multiple journals among the screened papers, including 28,407 after topic assignment and before author separation.

| Topic | Submitted | Screened | After journal assignment | After author separation | Retained without DOI |
|---|---:|---:|---:|---:|---:|
| Antibody | 13,240 (2,119) | 12,371 (2,035) | 8,852 (1,172) | 4,860 (1,026) | 50 |
| Enzyme | 9,711 (1,822) | 9,264 (1,764) | 5,803 (1,047) | 3,857 (926) | 27 |
| Peptide | 12,558 (1,978) | 12,039 (1,913) | 8,345 (1,044) | 4,301 (847) | 19 |

Of 33,674 papers passing the article checks, 10,674 were lost when journals were assigned to a single topic and 9,982 when observed author keys were restricted to one journal. The design took at most 250 papers per fitting journal. Each later group needed 30 papers. Journals could be bundled but never split between groups. Surplus papers from a contributing journal were set aside.

| Topic | Fit papers (journals) | Papers in other journals | Surplus across all journals | Incomplete last group | Complete groups | Required |
|---|---:|---:|---:|---:|---:|---:|
| Antibody | 1,000 (15) | 3,856 | 393 | 17 | 115 | 100 |
| Enzyme | 1,000 (23) | 2,844 | 241 | 6 | 87 | 100 |
| Peptide | 1,000 (14) | 3,292 | 384 | 7 | 97 | 100 |

The enzyme topic had fewer than 4,000 papers even before the fitting split. The peptide topic exceeded that count. Retiring journals left 384 unused papers, including nine from fitting journals, and seven in the final incomplete group. The antibody surplus cannot cover either shortfall. A second identity check on fitting articles and up to 100 provisional groups per topic covered 11,520 papers in 2,634 journals with 140,919 observed author keys. No author key spanned retained journals and no journal spanned groups. These are checks on the provisional allocation only.

The rule required all three topics to pass. No schedule was released, no keyword outcome file was read for selection or scoring, and there were no model calls or model tokens in this task. The restrictions were retained without adding years, pooling topics or changing candidate definitions. The result concerns sample feasibility alone. It provides no estimate of word reuse, model performance or improvement across generations.
## Reproducibility and limitations

In this directory with Python 3.12 or newer and LF line endings, run the following offline checks.

```
python -B -S -W error -m unittest discover
python -B -S -W error verify.py
```

The [public checks](VALIDATION.md) reconstruct the requested fields, the 15 count translations, ledger fingerprints, chronological receipt order, removal totals, retained groups and decision on capacity. The translations in the 12 annual identifier responses were checked in the private replay. The tests exercise synthetic records, altered fields and adversarial attempts to reuse an identity. They require neither an external service nor a model. They cannot reconstruct a list of individual papers from aggregate digests. Changes to an external archive could also affect any future repeat of the same query.

The original local verification additionally uses the private inventory and earlier review projections. In that layout a working copy of these scripts has sibling directories named word_private and review_catalogue. The count ledger frame_attempts.jsonl consists of the [15 entries](count_log.json), each serialized by frame_counts.wire. The command `python -B -S -W error grouping.py --verify` replays the private inventory and history before recomputing journal ownership, author exclusions and allocation. It rejects changes to the set of files or to metadata hashes, repeated requests, unaccounted failures, an unexpected allocation or a change in a historical set even when its size is unchanged. The [aggregate verifier](verify.py) is deliberately separate from that local identity check.

All code in this study is offline or concerns the original sampling process. No production decision rule, default provider or deployment setting was modified. A [separate historical replay](../sequential-review/README.md) used the original published scores. It supplies no new observations for this study.
