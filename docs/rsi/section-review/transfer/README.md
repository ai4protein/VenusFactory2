# A tie-breaking revision lost 11 answers on later journals

On 576 scored abstracts from 96 journals, the third revision with linked feedback was correct 477 times. The preceding revision scored 488, the unrevised rule 487 and the third revision with reassigned feedback 480. The endpoint failed both comparisons in the [protocol](PROTOCOL.md). The largest connected set included 21 of the 96 journals (21.9%), above the 20% limit. **All estimates here are descriptive.**

## Sample and comparison

The [earlier study](../revision/README.md) used a single writer lineage. We applied its seven fixed policies without language model calls or further training. The task is to select an occurrence of the word protein or proteins within a Results section, or to abstain correctly. A point measures document navigation. It says nothing about scientific validity, protein properties or experimental success.

We reconstructed the earlier 115 journals and 920 sampled reports. The March to June sample matched its recorded input and score checksums. The July to November 2026 search returned 17,292 records. The search months refer to PubMed creation dates. After exclusions, 4,308 reports remained in 1,294 journals. Of these journals, 1,181 had too few reports and 17 failed the window date boundaries. In each remaining journal the first two reports provided observations and six further reports in three windows contributed to the score. There were 768 distinct sampled reports. The procedure conditions on sufficient later reports in the same journal. The seven policies were already fixed when these reports were retrieved.

We excluded development journals and detected overlaps in articles and authors. Full names, ORCID and collective names are imperfect identity keys. Ten earlier and eleven later sampled records had incomplete author coverage. Two earlier records lacked usable keys. Name variation can conceal overlap and common names can create false links. The 96 journals formed 58 connected components. The analysis gives equal weight to each journal and resamples components as whole units. The 95% percentile intervals use 20,000 draws with seed 88261 and are conditional on the fixed policies.

| Pairing of prior feedback | G0 | G1 | G2 | G3 |
|---|---:|---:|---:|---:|
| Linked | 487 | 470 | 488 | 477 |
| Reassigned | 487 | 470 | 476 | 480 |

The initial rule still sees earlier windows. The latest correct count selector scored 487 and the latest Brier selector 475. Always using the position 65 or position 75 locator scored 489 or 468, respectively. Scores average the two starting orientations. The maximum is 576. The best observed checkpoint does not replace the designated endpoint.

| G3 linked minus | Difference per 100 reports | 95% interval | Journals better / worse / tied | Difference in W2 and W3 per 100 |
|---|---:|---:|---:|---:|
| G0 | -1.74 | -3.88 to 0.00 | 8 / 17 / 71 | -2.60 |
| G3 reassigned | -0.52 | -4.83 to 2.88 | 29 / 34 / 33 | -1.04 |
| G2 linked | -1.91 | -5.70 to 0.93 | 25 / 33 / 38 | -2.86 |

## Which decisions changed

The signed coefficient multiplying the loss direction on a tie in previous correct counts changed from -80 to +80. The resulting G3 selected the lower Brier loss in these ties. G2 selected the higher loss. At 181 of 288 journal transitions the preceding correct counts tied and losses differed. The policies chose opposite physical methods in both starting orientations at all 181. Of those transitions, 25 improved, 34 worsened and 122 had identical next-window scores. A two-report window can change the score by two. The net loss was 11 after averaging the orientations. The 88 transitions with unequal prior counts and 19 with both summaries tied contributed zero. The difference was 0, -9 and -2 in W1, W2 and W3, respectively. Lower Brier loss on earlier reports did not reliably select the locator that would answer more of the next two reports correctly.

In development this revision changed the three feedback batch totals by -4, -4 and +9. Looking only at the final batch or pooling all three would have promoted it. Requiring a majority or unanimity across batches would have kept G2. Keeping G2 would have recovered 11 points here. These four retrospective policies make just two choices about one proposal. They cannot establish that a learning system can predict which proposals to accept.

The G3 linked rule made 99 rollbacks on reached paths across both orientations. Of these, 17 benefited the next window, 22 harmed it and 60 were ties. A separate forced installation before W1 led to 96 rollback decisions for W2, with 13 beneficial, 19 harmful and 64 tied. These are dependent decision counts. They are neither distinct papers nor independent trials.

## Sensitivity to exclusions

| Subset | Journals | Components | Scored reports | G0 | G3 reassigned | G2 linked | G3 linked |
|---|---:|---:|---:|---:|---:|---:|---:|
| No detected link to another sampled journal | 44 | 44 | 264 | 222 | 225 | 230 | 212 |
| Complete keys and stricter author exclusion | 5 | 5 | 30 | 25 | 23 | 24 | 23 |
| Windows aligned with the two calendar halves | 16 | 14 | 96 | 86 | 87 | 86 | 85 |

The magnitude changes with the eligibility rule. Only five journals met the stricter author criterion. These overlapping subsets cannot repair the concentration of the primary sample or supply independent replications.

## Offline verification

Use a clean checkout with original LF endings, including the parent directory and its revision subdirectory. From the directory containing this file, run with Python 3.12 and the standard library.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error compare.py 290a810b3a80cf5c2f058fe50cf2e0f05d7c2fcc74d4808b5344ab10ab264234
```

The last line must be `5ca1230cd7bd47d8fd9827e62b30a86686cdfad1f0a930d48bbdbcb8b39a0e56`. [Sample counts](sampling-1977071ed12d.json), [anonymous window sums](external-290a810b3a80.json) and [comparisons](comparison-5ca1230cd7bd.json) contain no article text or identity fields. The numerical replay checks inputs and reproduces each decision with a second implementation indexed by physical method. The [acquisition script](acquire.py) documents a separate live step, which is unnecessary for offline replay. A current index can change. The archived checksums do not permit independent auditing of identity resolution from anonymous sums alone.
