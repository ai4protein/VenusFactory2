# Too few harmful returns for the planned editing comparison

The common-start editing study stopped at the [training screen](training.json). Across 24 teaching pairs from 16 journal groups, the original reviewer made a harmful return on one pair in one group. The [minimum](EDITS.md) was six pairs from at least three journal groups. The 216 planned editing opportunities were left unused. No assessment matches were opened. This study gives no estimate of the benefit of a later editor.

## Which errors were represented?

The fixed reviewer faced five offers on the first article of each teaching pair. The second article allowed a retrospective comparison of the 16 positions selected by each eligible action. We used 12 fixed orderings. Each pair contributed at most once to a given row, regardless of order or turn.

| Comparison on the second article | Pairs out of 24 | Journal groups out of 16 |
| --- | ---: | ---: |
| Offer better than keeping | 22 | 14 |
| Offer worse than keeping | 19 | 13 |
| Return better than keeping | 13 | 11 |
| Return worse than keeping | 17 | 13 |
| Kept the current ranking despite a better choice | 22 | 14 |
| Installed a worse ranking | 13 | 11 |
| Returned to a worse ranking | 1 | 1 |

The [sample](COHORT.md) met all article and journal requirements. The five alternatives passed the fitting checks. The unmet condition concerned actions taken by the initial reviewer. An available mistake is informative about the consequences of a choice. It does not supply a past experience of having made that mistake.

## Why the initial reviewer rarely returned

After the screen, we [recounted](return_counts.py) the same teaching histories to distinguish lack of an available predecessor from a decision to decline it. This description uses the original reviewer, article pairs, five offers, orderings and scores. No new comparison entered the screen.

A predecessor was available on 1,061 of 1,440 turns. Its immediate hit count equaled that of the active ranker on 954 of those turns. Return scored below keeping on 1,031 turns. Among the 30 cases with a positive return score, installation scored higher on 19. The reviewer therefore returned 11 times across five pairs and five journal groups. Compared with keeping, four returns improved the later short list, five made no difference and two reduced the number of hits. The two losses came from the same pair.

On 447 turns a return would have reduced hits on the second article. The reviewer assigned a negative return score on 436 of those turns and preferred a higher-scoring installation on nine. The same set of menus also contained 165 opportunities for a beneficial return, only four of which were taken. These [turn counts](return_counts.json) describe repeated use of 24 pairs. They cannot be interpreted as independent target articles, and they do not establish an optimal degree of caution.

## What this means for the study

The first teaching wave contained errors of acceptance and refusal across multiple journals. It offered too few distinct experiences of a harmful reversal to support the three-part learning comparison. Reordering the same pairs again would increase the number of decisions without adding independent documents. A later study would need a separate intake and a larger pool of decision histories. Error frequency among trials with unknown answers may differ from its frequency here.

The [histories](teaching.lock), [teaching matches](demonstrations.lock) and [simulation](SIMULATION.md) remain distinct from actual editor responses. No programs from the preceding writing study were selected for this experiment. The earlier three failed deliveries belong to that writing study alone. This screen used zero new model tokens. Numerical analysis and article retrieval are separate costs.

The checks below use the authorized numerical training inputs. The first command reconstructs journal and calendar counts. The next two reproduce the training decision and the descriptive count of returns. None requests an edit.

```sh
python -B -W error verify_cohort.py
python -B -W error prepare_training.py --recount 0c0343c0aba7bdfed57c97ad6f193572ebb169322825c7a87cc8502b4a6dacbf
python -B -W error return_counts.py --check
```
