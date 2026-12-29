# Capacity of the subject-heading linkage task

The approval rule made erroneous restorations in **4 of 80** assessment
journal components. The [screen](../citation-feedback/CAPACITY.md)
required at least eight. This was the only failed requirement.
The independent [recount](recount.json) reproduces all 2,624 early
openings, the twelve fitted weights, the ranking table, every paired
difference, the counts by wave and both pooled summaries.

| Level | Decisions | Restoration available | Restored | Errors after restoring | Components with errors after restoring | Waves with such errors |
|---|---:|---:|---:|---:|---:|---:|
| Retrieval method | 1,920 | 561 | 104 | 42 | 27 | 4 |
| Policy approval | 1,920 | 364 | 31 | 16 | 4 | 4 |

An error denotes a loss of at least 0.005 mean reciprocal rank
relative to the best legal choice. Fifteen of the 16 erroneous policy
restorations also lost at least that much relative to retaining the
current policy. The counts were 5, 3, 3 and 5 in waves one to four,
each confined to one journal component. Only seven components saw
a policy restoration at all. Even if every restoration had been
wrong, the required eight components could not have been reached.

## Descriptive analysis after the screen

At the second approval anchor, 220 of 364 eligible restorations tied
the current policy, 89 did worse and 55 did better. In 199 of the 220
ties, all eight retrieval methods had equal reciprocal ranks to the
recorded precision. Twelve further ties had equal totals within each
stratum. For nine, differences cancelled across strata. Among the
55 improvements over retention, the new candidate performed better
in 17 and tied in seven. The fixed tie order favored the candidate.
The other 31 led to restoration. The [decomposition](ties.json)
uses the observed approval features and does not redefine any test.

## Consequence

Stop before authoring. The author count, requests and author tokens
for this experiment are all zero. No teacher, support, fifth-anchor
or test answer was released. The unused fifth anchors stay sealed.
An earlier integrity check of the encoding authenticated the positions
and recomputed the covariates before this early screen. That check
did not score any later decision. The [acquisition](baseline.json),
[request ledger](baseline_requests.jsonl), [calendar and checksum
history](CHECKSUM.md), [allocation](panels.json), [design](design.json),
[reconstruction](reconstruction.json) and [failed screen](capacity.json)
remain separate from every subsequent sample. These observations give
no estimate of a history effect, a generational change or transfer.

Run `python -B -E -S heading_stop.py` from this directory with the
full Git history of this branch. The independent implementation uses
the public early inputs at commit `0c416b552a40205c7f3f836ddcdf945ee84652f0`
and only the early prefix of the mixed shard. It does not need the
raw bibliographic frame or private openings.

Courtesy of the U.S. National Library of Medicine. This is a historical
sample. More recent or more accurate information may be available.
No endorsement is implied.
