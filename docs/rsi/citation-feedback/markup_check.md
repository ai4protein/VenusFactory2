# Format and identity checks before the study

The metadata search returned 100,197 rows. All 10 annual totals reconciled
with the 153 terminal intervals after 33 divisions. There were 186 successful
requests and 29 transient HTTP 503 errors, none discarded. The [screen](screening.json)
removed 136 incomplete entries, 119 duplicate owners, 24,851 records outside
the restricted period and 37,001 prior matches, in that order. The remaining
38,090 articles came from 2,004 journal components, of which 1,283 had at
least two articles. The identity check was run before the XML pilot. None
of these counts measures independent model evaluations.

| Format check | Europe PMC | PMC Open Data |
|---|---:|---:|
| Articles requested | 64 | 32 |
| Attempts | 73 | 32 |
| Retrieved | 64 | 32 |
| No overlapping valid serial found | 25 | 0 |
| Permission check failed | 6 | 1 |
| Wrong type | 3 | 3 |
| Reference list too short | 1 | 0 |
| DOI mismatch | 1 | 0 |
| Publication year excluded | 1 | 0 |
| Passed the header and reference checks | 27 | 28 |
| At least eight distinct citation contexts | 10 | 16 |
| Of these, early / late | 4 / 6 | 8 / 8 |

Five HTTP 500 errors, three timeouts and one incomplete read in the first
pilot resolved on retry. The second source passed every prespecified
availability condition. These samples contained different articles in
overlapping groups of journals. The difference in yields does not estimate
a causal effect of the source. No retrieval method was scored in either
pilot. Keep both [first pilot](format.jsonl) and [second pilot](cloud.jsonl)
ledgers, including all failures. All 64 components remain excluded.

The [locked schedule](series.lock) assigns 484 early and 630 late groups
with at most 2,241 and 3,252 article slots. Resolve a journal after its
first valid two-paper pair. Each accepted paper supplies four disjoint
citation contexts for each of two panels. This is a fixed panel size and
excludes otherwise eligible articles with insufficient citations.
