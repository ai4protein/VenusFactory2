# Journal sample and independence checks

We collected 77,209 MED records from 108 date intervals. Four intervals needed a second page. The [collection record](collection.json) covers 112 saved pages. Each page was obtained on its first attempt. The calendar totals agreed with the three [annual probes](capacity.json) and all 77,209 record numbers were distinct. We replayed the same saved responses, without issuing a second search.

## Article exclusions

Each row uses the first applicable reason in the [specified order](ENROLLMENT.md). Overlapping reasons and contacts with earlier sources are in the [inventory](inventory.json). A unique MED number does not establish a unique article.

| Reason | Records |
| --- | ---: |
| Identifier inconsistency | 0 |
| Date outside the required format or interval | 4 |
| Article type | 30 |
| Notice words | 541 |
| Missing the required title word after cleaning | 57 |
| Missing byline | 105 |
| Missing journal information | 7 |
| Invalid coverage codes | 0 |
| Repeated article identity | 51 |
| Reserved probes | 3 |
| Prior MED calendar | 4,066 |
| Preprint intake | 177 |
| Other earlier inventories | 36,936 |
| **Eligible** | **35,232** |

## Allocation

Of 3,509 journal groups, 2,713 lacked articles on eight distinct publication dates. Among the remaining 796 groups, 199 were reserved for the full-text task before testing the full-text flag. The other 597 groups contributed 21,598 records, of which 6,504 had indexed full text. In 394 of these groups, fewer than eight dates remained. This left 203 groups for the supplementary-material task. The two approaches to journal linkage agreed, and a second run reproduced the roster byte for byte.

| Task | Use | Groups | Articles | Minimum groups |
| --- | --- | ---: | ---: | ---: |
| Supplements | Fit | 40 | 320 | 32 |
| Supplements | Feedback 1 | 20 | 160 | 16 |
| Supplements | Feedback 2 | 21 | 168 | 16 |
| Supplements | Feedback 3 | 20 | 160 | 16 |
| Supplements | Feedback 4 | 20 | 160 | 16 |
| Supplements | Assessment | 82 | 656 | 64 |
| Text | Fit | 66 | 528 | 32 |
| Text | Assessment | 133 | 1,064 | 64 |
| **Total** | | **402** | **3,216** | |

The 215 assessment journals supply 860 support articles and 860 subsequent articles. The number of distinct assessment journals matters for sampling uncertainty. Repeated attempts by the same writing procedure do not increase this number.

## Byline comparison

| Assessment | Any support to later match | Any development match | Neither |
| --- | ---: | ---: | ---: |
| Supplements | 27 | 81 | 0 |
| Text | 42 | 132 | 1 |

The first two columns can overlap. The comparison uses name strings, which can merge unrelated authors or miss variants. Groups remain in their original assignments. A sensitivity analysis omits both kinds of matches. No held-out score informed the assignment or the [check for learning opportunities](FORECASTS.md).

The joint exclusion leaves zero supplement journals and one text journal. It cannot support an inference about transfer to unrelated authors. We will retain this diagnostic. Before examining outcomes we add a separate descriptive comparison restricted only to journals with no byline match between support and later articles within the same group. This leaves 55 and 91 groups respectively. It tests sensitivity to repeated byline strings within a journal and does not address cross-journal matches. Neither analysis changes the primary sample or the [success criteria](COMPARISONS.md).
