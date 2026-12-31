# What could improve before the matches were known?

The fifth-generation and first-generation selectors produced different programs. Most of their changes to the initial decisions nevertheless coincided. Even the most favorable assignment of target words cannot meet the prespecified 0.5 percentage point gain for judgment or for the value of history in either assessment. This limits the conclusions about a better editing procedure. It leaves open how the proposed rankings and the choices actually performed.

## Decisions on the same alternatives

We reconstructed the choices for all [1,048 article pairs](SAMPLE.md) in twelve writing blocks. The two [implementations](paired_edits.py) agreed on all 12,576 combinations of a pair and a block. Repeating the entire calculation reproduced the [decision record](decisions.lock) and its [confirmation](confirmed.lock). Observations from the first article were available. The 80 positions on the second carried no match labels.

Each second edit contains a reviewer that may keep a ranking, install the offered one or restore an earlier ranking. On the five common menus per pair and block, each reviewer had 31,440 decisions per assessment. The original reviewer determined the alternatives on these menus. G1 and G5 denote the shared first-generation and paired fifth-generation selectors used to obtain examples for the edits. Both conditions began editing the same original program.

| At the second edit | Keywords | Titles |
| --- | ---: | ---: |
| G1 differed from the original vote | 7,655 | 7,654 |
| G5 differed from the original vote | 7,479 | 7,500 |
| G1 and G5 chose different actions | 749 | 883 |
| G1 and G5 chose different lists | 749 | 883 |
| Minimum number of identical departures from the original vote | 6,906 | 6,771 |
| G5 differed from its own first edit | 701 | 857 |
| G5 changed its vote when history was removed | 899 | 971 |

The lower bound follows directly from the [vote counts](opportunities.json). Of the 7,655 keyword decisions on which G1 differed from the original, at most 749 can differ from G5. At least 6,906 must therefore have changed in the same way under G5. The analogous bound for titles is 7,654 minus 883. Thus at least 92.33% and 90.28% of G5 departures from the original choice, respectively, already occurred under G1. Agreement with an earlier edit does not indicate whether the choice was right.

## Which gains were attainable?

For each article and comparison, add the signed weights of each position across all lists, turns and writing blocks. The same unknown binary label at a position applies to every list that selects it. Each contrast sums to zero across the 80 positions. Assigning a hit to every position with positive weight and none to the rest gives the largest possible gain. Reversing the assignment gives the negative of this gain. Average those bounds within journal and then across journals. Each contrast has its own maximizing assignment. No fixed number of target hits is assumed.

The calculation used [list weights and single hits](SCORING.md) independently. The table reports upper limits in percentage points. For each comparison the number of pairs with a nonzero weight after averaging over writers is in parentheses. Each assessment includes 524 pairs.

| G5 minus G1 at the second edit | Keywords | Titles | Minimum gain |
| --- | ---: | ---: | ---: |
| Submitted ranking D | 7.0611 (524) | 6.8555 (524) | 0.5000 |
| Review choices J | 0.4874 (245) | 0.4990 (272) | 0.5000 |
| Contribution of history L | 0.3757 (204) | 0.4259 (234) | 0.5000 |
| Final ranking in use N | 5.5974 (521) | 5.4345 (524) | 0.5000 |

The [joint test](../common-edit/OUTCOMES.md) requires both judgment comparisons with G1 to pass, in addition to other criteria. Their upper limits already preclude this conclusion. The same restriction holds for the two history comparisons. Neither the direction of any of these differences nor the value of a different set of alternatives follows from the bounds.

## Authority to review the next offer

In the active sequence, new proposals enter at turns two and four. Only review assignments following turns one through four can affect another ranking decision. With G5 the original reviewer made the last ranking decision in 5,844 of the 6,288 cases in each assessment. On these four actionable turns, a reviewer could return to its predecessor 340 times for keywords and 306 for titles. No such return occurred before the last ranking decision for keywords. One occurred for titles.

Disabling a return to an earlier **reviewer** left the terminal ranking comparison identically zero for keywords. Only one title pair could make a difference. It did not survive the author restriction, so that comparison cannot meet the sensitivity requirement either. Disabling a return to an earlier **ranking** instead left nonzero weights on 141 keyword and 154 title pairs. Reinstating a ranker and restoring review authority are distinct decisions.

The [history counts](histories.json) show that the comparison with reviewer returns disabled had no opportunity for gain in any keyword history. In the title assessment only one history had such an opportunity. Of the original 50,000 writer draws, 17,673 omitted it. Removing that writer also precludes a positive effect. In contrast, all twelve histories had opportunities for gains in D, J, L and N against G1, despite the small upper limits for J and L. For a reduction in harmful rank returns relative to G1, eight keyword histories and ten title histories had at least one [necessary opportunity](HISTORIES.md).

## How often could explicit delayed information affect a vote?

The [independent check](information_verified.lock) reproduced all 6,791,040 choices in the [six replays](INFORMATION.md). The full and empty histories reproduced the original votes. Across both assessments, all nine selectors and both edits, each setting had 1,131,840 votes, including the common first turn. Compare each setting with M, in which the count is preserved and memory can change but all delayed differences are set to zero.

| Setting compared with M | Votes changed |
| --- | ---: |
| No history or update (Z) | 2,351 |
| Number of checks retained, no update (C) | 5 |
| Observed differences on earlier checks only (P) | 36,057 |
| Observed differences in the memory update only (U) | 6,204 |
| Both sources of delayed differences (J) | 39,823 |

The 39,823 changes amount to 3.52% of all votes, or 4.40% of the 905,472 votes after the first turn. The two information routes can affect the same vote. Their change counts cannot be added to infer the combined effect. These differences concern the same submitted reviewer with altered information. They do not compare G1 and G5.

## Which mistakes were visible in the examples?

In the [two rounds](assignments.json) each selector supplied 72 examples per round, six per writing block. The entries count disclosed comparisons. They do not count all mistakes in the teaching pool. After the first edit, the programs and the examples available to them can differ. Both rounds had 108 valid submissions.

| Selector and edit | Missed improvement | Harmful installation | Harmful return | Other | Blocks with a harmful return |
| --- | ---: | ---: | ---: | ---: | ---: |
| G1, first | 26 | 26 | 10 | 10 | 8 |
| G1, second | 41 | 6 | 11 | 14 | 5 |
| G5, first | 23 | 25 | 17 | 7 | 9 |
| G5, second | 35 | 13 | 7 | 17 | 2 |

Across all selectors, 66 of 108 first requests included a harmful return, compared with 33 of 108 second requests. Increasing the [number of teaching pairs](QUESTION.md) secured examples in the pool. It did not ensure that every new edit saw a mistake of each type.
