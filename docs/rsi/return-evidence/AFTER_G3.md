# What changed after the third generation?

Among the five learned procedures for choosing examples, G3 gave the highest mean precision for the second draft and for the final ranking on both tasks. The largest subsequent fall came between G3 and G4. This pattern appeared in the [completed study](RESULTS.md). We examined the [changes in selected positions](EXCHANGES.md) after seeing the scores. These comparisons describe where the losses occurred. They cannot establish a turning point or justify deploying G3.

## The loss persisted under the original reviewer

The table compares each selector with its predecessor. All entries are changes in precision in percentage points. F keeps the original reviewer throughout the five turns. N allows control of review to change. Both receive the same sequence of proposals within a condition.

| Change | Keywords, second draft | Keywords, F | Keywords, N | Titles, second draft | Titles, F | Titles, N |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 to G2 | −0.0602 | +0.0405 | +0.0299 | −0.2754 | −0.0758 | −0.0976 |
| G2 to G3 | +0.3397 | +0.1901 | +0.2294 | +0.3561 | +0.2771 | +0.3207 |
| G3 to G4 | −0.4067 | −0.2736 | −0.3068 | −0.4483 | −0.3252 | −0.3360 |
| G4 to G5 | −0.0870 | −0.0435 | −0.0388 | −0.1389 | −0.0819 | −0.0767 |
| G3 to G5 | −0.4938 | −0.3171 | −0.3456 | −0.5872 | −0.4070 | −0.4127 |

From G3 to G5 the first draft had already lost 0.3773 points on keywords and 0.3749 on titles. The second draft and the final active ranking each lost precision in 10 of 12 writing blocks on each task. Removing pairs with [shared author keys](SAMPLE.md) left changes of −0.5208 and −0.4271 points for the second draft and −0.4058 and −0.3417 for the final ranking.

The change in the contribution of allowing a different reviewer, measured as the change in N − F, was −0.0285 points on keywords and −0.0056 on titles. The second reviewer on fixed alternatives changed precision by +0.0040 and −0.0228 points. Most of the decline in final precision therefore persisted when the original reviewer stayed in charge. Its later choices could still change when presented with different rankings.

## Which words left the lists?

The two second drafts differed in an average of 2.1625 of 16 positions for keywords and 2.1390 for titles. For keywords the positions selected only by G3 supplied 0.1914 matches per list, compared with 0.1124 for those selected only by G5. For titles these means were 0.2226 and 0.1286. The difference divided by 16 gives the change in precision.

The [counts](list_exchanges.csv) group words by occurrences of the normalized form in the full abstract. A marked spelling contains a digit or an uppercase character after the first character. Each cell below gives the contribution in percentage points of matches gained minus matches lost. Opposing contributions can partially cancel. The columns sum to the corresponding change before rounding.

| Occurrences and spelling | Keywords, second draft | Titles, second draft | Keywords, final | Titles, final |
| --- | ---: | ---: | ---: | ---: |
| Once, unmarked | −0.4164 | −0.4253 | −0.3555 | −0.3242 |
| Once, marked | −0.0056 | +0.0012 | +0.0099 | +0.0061 |
| Repeated, unmarked | −0.0934 | −0.1734 | −0.0296 | −0.1110 |
| Repeated, marked | +0.0216 | +0.0103 | +0.0296 | +0.0164 |
| All words | −0.4938 | −0.5872 | −0.3456 | −0.4127 |

The largest loss came from words occurring once with unmarked spelling. On keywords the second draft removed 0.8680 such words per list and added 0.3216. On titles the corresponding means were 0.9203 and 0.3518. In both assessments the later draft added more repeated words with unmarked spelling than it removed, yet obtained fewer matches even in this group. Counting words of each type alone would miss this change in which words the draft selected.

The full quadratic ridge fit also found more matches on words occurring once with unmarked spelling. This group contributed +1.9090 and +1.9097 points to the fit's advantage over the final G5 ranking. Its total advantages were +1.6095 and +2.0066 points. These groups describe observable properties of the words. Their contribution cannot identify the effect of changing a particular term in an expression.

## What can be attributed to the examples?

The [writer comparisons](between_edits.csv) include two blocks where G3 and G5 received identical first requests. Across these two blocks final precision fell by 1.2463 and 1.2233 points on keywords and titles. Across the other ten it fell by 0.1654 and 0.2506. Second requests could diverge after any difference in the first responses. All second requests differed. A decline can therefore occur even when the two selectors initially supplied the same evidence. Two blocks cannot quantify how much of the overall change arose from variation between calls.

## Reproduction

Run this command in the study directory. The [reader](read_exchanges.py) verifies the source and table fingerprints, reconstructs the 120 descriptive rows from the released writer means and checks the margins of all 800 rows of word counts. These 120 rows are separate from the [prespecified tests](contrasts.csv). Reconstructing individual positions requires the retained numerical data.

```sh
python -B -S read_exchanges.py 9e499ee18798fb563aac76c2c2cb90a9edf66c4fe9dad6b0e642ab6a23439f41
```
