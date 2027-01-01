# Did one mistake affect the next review?

The explicit error code rarely changed what the reviewer did next.
Removing the gain and its sign as well changed more decisions. Whether
this information helped depended on both the previous mistake and the
task. Even when the *same* error occurred at three checkpoints, the
next review did not consistently improve.

## What information can reach a reviewer?

During writing, a program ranks cases to show to the next writer.
In a new journal it also updates credit for installations and returns
after each of the first three reviews. Every one of the 156 programs
included the explicit error code in its case selection formula, but
only seven used it in a credit update. A further route is the realized
gain. In total 150 credit functions included at least one of four
outcome signals. The [program counts](USAGE.md) describe which terms
were present.

To measure what those terms did we [replayed each choice](ERRORS.md)
twice. One replay removed the error indicator from the last update for
one alternative. The other removed all four outcome fields from that
update. The current reviewer, earlier decisions, observations and any
update for the other alternative remained fixed. The next step could
still use earlier observations in other ways. These interventions do
not estimate the value of showing a case to the writer.

## A single change to memory during active review

Both tables use the G5 sequence with correctly paired feedback.
The acting reviewer can be an earlier program. We counted errors of
at least 0.001 at steps 1 to 3. Step 4 has no next choice. An event
concerns one alternative. For example, 56 of 762 refused benefits on
supplements occurred at decisions where keeping also supplied a second
event. That second event could be either avoiding a harmful return
or missing a helpful return. Events cannot be added as independent
decisions.

Help and harm compare **ordinary credit** with the stated intervention
at the next step, using any strict difference in realized loss. Positive
gain favors ordinary credit. The mean includes unchanged choices. Empty
categories have no estimated mean.

### Removing the error code only

| Outcome | Preceding error | Events | Journals | Credit changed | Action changed | Help | Harm | Tie | Gain per event |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | Wrong installation | 279 | 54 | 5 | 0 | 0 | 0 | 0 | 0.000000 |
| Supplements | Benefit refused | 762 | 76 | 22 | 1 | 1 | 0 | 0 | +0.000007 |
| Supplements | Wrong return | 160 | 44 | 10 | 0 | 0 | 0 | 0 | 0.000000 |
| Supplements | Return missed | 70 | 28 | 2 | 0 | 0 | 0 | 0 | 0.000000 |
| Full text | Wrong installation | 415 | 90 | 4 | 0 | 0 | 0 | 0 | 0.000000 |
| Full text | Benefit refused | 1239 | 94 | 47 | 0 | 0 | 0 | 0 | 0.000000 |
| Full text | Wrong return | 258 | 77 | 18 | 0 | 0 | 0 | 0 | 0.000000 |
| Full text | Return missed | 160 | 74 | 7 | 0 | 0 | 0 | 0 | 0.000000 |

On supplements, the single change after a refusal was favorable to
ordinary credit. On full text, credit sometimes changed numerically
without altering any of these next decisions.

### Removing all four outcome fields

| Outcome | Preceding error | Events | Journals | Credit changed | Action changed | Help | Harm | Tie | Gain per event |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | Wrong installation | 279 | 54 | 279 | 15 | 6 | 9 | 0 | −0.000330 |
| Supplements | Benefit refused | 762 | 76 | 715 | 23 | 13 | 10 | 0 | −0.000081 |
| Supplements | Wrong return | 160 | 44 | 146 | 1 | 1 | 0 | 0 | +0.000069 |
| Supplements | Return missed | 70 | 28 | 70 | 2 | 1 | 1 | 0 | +0.000089 |
| Full text | Wrong installation | 415 | 90 | 415 | 20 | 13 | 7 | 0 | +0.000177 |
| Full text | Benefit refused | 1239 | 94 | 1070 | 34 | 29 | 5 | 0 | +0.000203 |
| Full text | Wrong return | 258 | 77 | 243 | 1 | 1 | 0 | 0 | +0.000016 |
| Full text | Return missed | 160 | 74 | 160 | 2 | 1 | 1 | 0 | −0.000206 |

On full text, after a refused improvement, the four fields changed 34
of 1,239 subsequent actions. Ordinary review performed better in 29
of those comparisons. On supplements, the corresponding numbers were
23 of 762 actions and 13 favorable comparisons. The ten unfavorable
ones cost enough to outweigh the thirteen gains. After a harmful return,
only one subsequent choice changed in each task.

## Comparing generations after the same mistake

On [identical options](DECISIONS.md) we can match a preceding action
and mistake within the same block, journal and step at G1, G3 and G5.
The two tables show the gain per matched event from retaining the named
information in the last credit update. The groups are selected by agreement
at three checkpoints. An event on which a later reviewer avoided the
earlier mistake cannot enter this comparison.

**Error code alone**

| Outcome | Same earlier event | Events | Journals | G1 | G3 | G5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Supplements | Wrong installation | 388 | 25 | 0.000000 | 0.000000 | 0.000000 |
| Supplements | Benefit refused | 214 | 20 | 0.000000 | 0.000000 | −0.000211 |
| Supplements | Wrong return | 19 | 3 | 0.000000 | 0.000000 | 0.000000 |
| Supplements | Return missed | 116 | 10 | 0.000000 | 0.000000 | 0.000000 |
| Full text | Wrong installation | 309 | 25 | −0.000016 | 0.000000 | 0.000000 |
| Full text | Benefit refused | 377 | 53 | +0.000049 | 0.000000 | 0.000000 |
| Full text | Wrong return | 60 | 9 | 0.000000 | 0.000000 | 0.000000 |
| Full text | Return missed | 87 | 9 | 0.000000 | 0.000000 | 0.000000 |

**All four outcome fields**

| Flag | Same earlier event | Events | Journals | G1 | G3 | G5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Supplements | Wrong installation | 388 | 25 | −0.000293 | −0.002633 | −0.002186 |
| Supplements | Benefit refused | 214 | 20 | −0.000859 | −0.003045 | −0.002790 |
| Supplements | Wrong return | 19 | 3 | 0.000000 | 0.000000 | 0.000000 |
| Supplements | Return missed | 116 | 10 | −0.000582 | −0.000022 | +0.000050 |
| Full text | Wrong installation | 309 | 25 | −0.000096 | −0.000694 | −0.001875 |
| Full text | Benefit refused | 377 | 53 | −0.000382 | +0.002215 | +0.003160 |
| Full text | Wrong return | 60 | 9 | 0.000000 | 0.000000 | 0.000000 |
| Full text | Return missed | 87 | 9 | +0.003128 | +0.001090 | 0.000000 |

On full text, after the same 377 refusals in 53 journals, the average
benefit from retaining all four fields rose from −0.000382 at G1 to
+0.003160 at G5. After the same 309 wrong installations, the corresponding
change was from −0.000096 to −0.001875. On supplements, retaining the
fields after a refusal raised mean cost at all three checkpoints.
The matched return categories each cover ten or fewer journals.

These are descriptive contrasts among already written programs.
The [1,248 rows](credit_costs.csv) cover all histories, both review settings,
favorable and unfavorable events, and matched and unrestricted comparisons.
For whole sequences with credit disabled at every decision, see the
[review comparisons](DECISIONS.md). The [primary tests](RESULTS.md)
assess improvement across all decisions.
