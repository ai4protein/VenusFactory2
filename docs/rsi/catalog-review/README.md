# When can a journal coverage study support a test of learning?

Both study frames failed the prespecified sample gate before any writer request. All six development and approval blocks in the second frame were complete, but only 43 final scoring journals in 38 observed components qualified. The minimum was 80 in 60 components. No held-out outcomes were opened. No inference about better or worse learning follows from either sample screen.

| Block | Role | Scoring journals | Components | Largest component |
|---|---|---:|---:|---:|
| 2011 | G1 training | 24 | 22 | 2 |
| 2015 | G1 approval | 24 | 23 | 2 |
| 2016 | G2 training | 24 | 23 | 2 |
| 2017 | G2 approval | 24 | 22 | 2 |
| 2022 | G3 training | 24 | 22 | 2 |
| 2023 | G3 approval | 24 | 20 | 3 |
| 2024 | Evaluation | 43 | 38 | 4 |

Each block also had 12 calibration journals. Among 787 final-year outlets with at least 12 otherwise eligible records before outlet-level exclusions, 184 had an outlet key already in use, 159 could not supply the required distinct dates and teams, and 389 shared at least one pair of author signatures with earlier selections or current calibration. That left 55 journals including calibration. These exclusions are sequential. They do not determine how many journals would qualify under a different order. Name collisions may contribute to the loss of coverage.

Across 72 training journals the four trial-by-audit sign counts were 20, 18, 9 and 25 in row order, with the fixed estimate winning first on each axis. Reassignment changed 58 of 72 future pairs, 32 trial signs and 36 audit signs. All directional and reassignment gates passed. No additional subgroup was selected, no program was requested and no model tokens were consumed by these two screens.

## What is being forecast

The unit is a journal within one analysis block. The target is coverage of a protein literature search by a literal title filter, conditional on retrieval from the [Europe PMC index](https://europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf). Within a journal each count is the number of titles matching the standalone word protein or proteins among three articles. The four windows are in strict date order. The first count k gives a local probability (k + 1)/5. The next window is observed at admission. The final two windows are scored.

A decision to enter switches a fixed probability of 0.25 to the local probability. Retention continues that substitution for the last window. A reversal restores 0.25. The score is the mean squared probability error per article, averaged over both scored windows. Candidate programs may learn from four earlier, fully scored journals. Each evaluation starts from that calibrated state or an empty state. Every test journal is scored independently of all other test outcomes.

A second decision concerns the program itself. A fixed reviewer can accept either expression, both or neither on a later approval block. It can also restore all or part of the preceding program. Each combination replays its own earlier actions. A retention change must also improve the common comparison after a forced trial. A forced vote on a rejected trial never counts as a realized reversal. [DIAGNOSIS.md](DIAGNOSIS.md) separates both levels of error. The separate learning reviewer in [CORRECTION.md](CORRECTION.md) uses follow-up evidence to predict the value of overruling a fixed decision.

## Sampling record

1. The [pilot](PILOT.md) stopped at a repeated identifier on its second pass. A separate run required agreement on every field used and complete membership. Both passes then gave identical study fields on 25,360 records. There were 191 eligible journals in 129 observed coauthor components. The four combinations of early trial and later audit direction had counts 48, 44, 43 and 56. The screen established opportunities for discordant decisions.
2. The [first design](DESIGN.md) is preserved with its original dates. Among 271,792 indexed records, the first two score blocks yielded 19 and 23 journals instead of 24. The final block yielded 63 journals in 58 components, below the minima of 80 and 60. No writer call or test scoring followed. See [sampling flow](open_flow.json) and [acquisition failures and repetitions](open_access.json). The sampling code is preserved at commit 266b87e457718384db688db8b46e98e3ebbc7120. The digest in [PARTITION.md](PARTITION.md) identifies the closed split.
3. [PARTITION.md](PARTITION.md) replaces the dates and access flag for the separate index cohort. The years are disjoint from the pilot and first study. All sample and evidence thresholds remain fixed. The annual count probes and the quarterly study queries differ in their date filters. The latter determine the sampling frame. [The new sampling flow](flow.json) and [access summary](index_access.json) include denominators, exclusions, grouping and recovered retries.

Cursor retries and program failures are logged separately. No full text is collected. The release retains numerical evidence and hashes. Replaying the numerical decisions is distinct from repeating a live query. A later index may change. Without bibliographic identifiers, the numerical release alone cannot independently verify article identity or the author matches. Name signatures may join unrelated people or miss an overlap. The publication dates are retrospective and do not establish what information was available at the time of publication. There is no exclusion guarantee against language model pretraining or unrelated earlier studies.

## Collection and evaluation limits

The first attempt on the second frame stopped at 5,279 returned records for a query reporting 5,280. [The incomplete collection](incomplete.json) records one separate recovered timeout. [The recovery protocol](RECOVERY.md) retained the original date boundaries and required equality between aggregate and subdivided queries. A fresh collection reconciled all 28 quarters. It required four subdivisions across three quarterly queries. Of 354,337 records summed across the 28 reconciled quarterly queries, 14 collided with pilot identifiers or normalized keys. A further 668 had duplicate keys, 7,691 lacked required fields and 11,048 failed the author criterion. The remaining 334,916 records preceded the outlet restrictions.

The [fixed design](DESIGN.md) scheduled up to 30 local requests. None were made. Both the baseline and the delayed reviewer are implementations tested on generated examples. A three-batch replay could at most describe changes on a small set of related decisions. A claim of learning would require an independent sample, multiple review batches and evidence that a changed decision improves later outcomes. No test or approval outcomes from either failed frame are included here.

## Reproduction

In this directory run the following commands with Python 3.12 or later from a checkout of the study revision or its portable archive. They require only the standard library. No model, network, third-party packages or credentials are needed.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error verify.py
```

The method files use LF line endings and are hashed byte for byte. Use the archive or disable Git line-ending conversion for a fresh checkout. The archived source includes the offline Scientist modules under src and their unit tests under tests/rsi. It excludes live desktop execution helpers.

The study is confined to bibliographic retrieval. A title filter cannot assess the truth of a scientific claim, discovery of a protein property or validation of an experimental intervention. Neither the reviewer nor the policies are installed in the web service.

The offline verifier recomputes pilot support and checks the two frame inventories, exclusion totals, membership arithmetic, collection and selection checksums, and stopping decisions. The public checksums cannot show who accessed a file. The decision to leave both sets of outcomes closed is a procedural safeguard. The source for deferred analyses is included for inspection. Synthetic tests cover simulated valid and failed writer deliveries, approval timing, correction from delayed feedback, rollback, interval calculation and a second implementation of the decision language.
