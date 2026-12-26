# Bibliographic feasibility audit

The six single-species files in the [GO Consortium archive](https://release.geneontology.org/2026-08-05/annotations/gaf/index.html) belong to the [2026-08-05 release](https://doi.org/10.5281/zenodo.21844811). All six returned HTTP 200 with GAF 2.2 headers dated 2026-07-28. See [protocol and attribution](PROTOCOL.md) and the [request ledger](requests.jsonl).

The 2,017,223 previously encountered PMIDs were excluded before checking for repeated citations across sources. The pooled row counts each PMID once. A shared publication can contribute to several source rows. The exclusive column eliminates every such publication. No title matching or model evaluation was performed.

Source | Cited PMIDs | Previously seen | Remaining | Shared | Exclusive | Exclusive with multiple codes
---|---:|---:|---:|---:|---:|---:
MOUSE | 38,424 | 18,830 | 19,594 | 3,320 | 16,274 | 5,445
HUMAN | 55,929 | 34,349 | 21,580 | 3,593 | 17,987 | 5,001
YEAST | 13,611 | 8,187 | 5,424 | 126 | 5,298 | 1,626
ARATH | 14,314 | 8,477 | 5,837 | 21 | 5,816 | 2,633
DROME | 13,559 | 5,345 | 8,214 | 262 | 7,952 | 3,414
CAEEL | 4,721 | 2,397 | 2,324 | 108 | 2,216 | 994
pooled | 130,440 | 71,212 | 59,228 | 3,685 | 55,543 | 19,113

## After historical exclusion

Distinct PMIDs with each recorded evidence code. An article may appear in several rows.

Code | MOUSE | HUMAN | YEAST | ARATH | DROME | CAEEL | pooled
---|---:|---:|---:|---:|---:|---:|---:
EXP | 1,217 | 3,056 | 326 | 388 | 390 | 312 | 5,480
IDA | 9,146 | 11,408 | 2,914 | 3,224 | 4,071 | 1,379 | 30,831
IPI | 2,782 | 6,750 | 734 | 1,356 | 779 | 296 | 11,824
IMP | 11,880 | 4,660 | 2,687 | 3,007 | 5,565 | 1,282 | 28,410
IGI | 1,592 | 379 | 620 | 561 | 1,095 | 369 | 4,551
IEP | 230 | 196 | 6 | 680 | 154 | 22 | 1,275
HTP | 0 | 0 | 0 | 0 | 0 | 0 | 0
HDA | 5 | 25 | 7 | 11 | 5 | 3 | 54
HMP | 0 | 2 | 1 | 0 | 6 | 0 | 9
HGI | 0 | 0 | 1 | 0 | 1 | 0 | 2
HEP | 0 | 0 | 0 | 0 | 2 | 1 | 3
IBA | 0 | 0 | 0 | 0 | 0 | 0 | 0
IBD | 0 | 0 | 0 | 0 | 0 | 0 | 0
IKR | 1 | 3 | 0 | 0 | 38 | 0 | 40
IRD | 0 | 0 | 0 | 0 | 0 | 0 | 0
ISS | 121 | 377 | 35 | 75 | 223 | 146 | 959
ISO | 562 | 2 | 0 | 0 | 1 | 1 | 566
ISA | 23 | 0 | 10 | 1 | 5 | 0 | 39
ISM | 0 | 0 | 4 | 1 | 118 | 1 | 124
IGC | 0 | 0 | 0 | 0 | 3 | 0 | 3
RCA | 1 | 9 | 0 | 2 | 0 | 1 | 13
TAS | 438 | 1,561 | 41 | 213 | 329 | 27 | 2,561
NAS | 288 | 1,326 | 141 | 19 | 237 | 61 | 1,909
IC | 127 | 297 | 50 | 6 | 112 | 32 | 615
ND | 0 | 0 | 0 | 0 | 0 | 0 | 0
IEA | 0 | 0 | 0 | 0 | 0 | 0 | 0

## After cross-source exclusion

Distinct PMIDs with each recorded evidence code. An article may appear in several rows.

Code | MOUSE | HUMAN | YEAST | ARATH | DROME | CAEEL | pooled
---|---:|---:|---:|---:|---:|---:|---:
EXP | 905 | 2,655 | 306 | 382 | 349 | 288 | 4,885
IDA | 7,622 | 9,397 | 2,850 | 3,212 | 3,916 | 1,321 | 28,318
IPI | 1,824 | 5,593 | 687 | 1,352 | 727 | 264 | 10,447
IMP | 10,500 | 3,743 | 2,651 | 3,004 | 5,422 | 1,221 | 26,541
IGI | 1,396 | 231 | 610 | 560 | 1,055 | 354 | 4,206
IEP | 196 | 168 | 6 | 680 | 153 | 22 | 1,225
HTP | 0 | 0 | 0 | 0 | 0 | 0 | 0
HDA | 3 | 22 | 7 | 11 | 5 | 3 | 51
HMP | 0 | 2 | 1 | 0 | 6 | 0 | 9
HGI | 0 | 0 | 1 | 0 | 1 | 0 | 2
HEP | 0 | 0 | 0 | 0 | 2 | 1 | 3
IBA | 0 | 0 | 0 | 0 | 0 | 0 | 0
IBD | 0 | 0 | 0 | 0 | 0 | 0 | 0
IKR | 0 | 1 | 0 | 0 | 37 | 0 | 38
IRD | 0 | 0 | 0 | 0 | 0 | 0 | 0
ISS | 59 | 82 | 33 | 72 | 200 | 137 | 583
ISO | 205 | 0 | 0 | 0 | 1 | 1 | 207
ISA | 17 | 0 | 9 | 1 | 5 | 0 | 32
ISM | 0 | 0 | 4 | 1 | 118 | 1 | 124
IGC | 0 | 0 | 0 | 0 | 3 | 0 | 3
RCA | 1 | 9 | 0 | 2 | 0 | 1 | 13
TAS | 368 | 1,405 | 39 | 213 | 325 | 26 | 2,376
NAS | 115 | 1,097 | 137 | 18 | 227 | 55 | 1,649
IC | 105 | 252 | 50 | 6 | 107 | 31 | 551
ND | 0 | 0 | 0 | 0 | 0 | 0 | 0
IEA | 0 | 0 | 0 | 0 | 0 | 0 | 0

## Interpretation

In this archive the recorded positives support a bibliographic multilabel task. A code reports the evidence behind an annotation for which the work was cited. Codes omitted by curators are unknown. Neither the type nor the completeness of a paper can be inferred from an absence. Source-specific curation practice and uneven code prevalence may confound cross-source comparisons. PMID-level deduplication does not guarantee independent underlying studies.

## Completeness and checks

There were 1,009,366 rows with usable pairs and 1,318,769 without a PMID. No row had a malformed or ambiguous PMID, and no row with a PMID had an unknown evidence code. No archive retrieval failed. The two metadata lookup limitations and an initial local parsing failure are documented in [the development record](development.json).

Use the private projections and original history caches for offline checks.

~~~sh
python -E -S -B -X utf8 -m unittest test_bibliography
python -E -S -B -X utf8 bibliography.py verify
python -E -S -B -X utf8 report.py
~~~

The last command recomputes counts from a separate index of PMIDs for each code and compares both the counts and this table with the archived versions. It verifies the projections, without independent retrieval of the discarded source streams.
