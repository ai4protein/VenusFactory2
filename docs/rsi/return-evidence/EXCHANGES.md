# Which choices account for the decline after G3?

This is a descriptive analysis of a completed study. The [primary results](results.lock) and the five average precision values were known before we posed this question. In each assessment the largest mean precision of the second draft and the terminal ranking occurred with the third-generation selector. We also examined the results with a fixed reviewer and the number of writers with lower precision. The analysis below describes those observations. It does not select a best generation for future use, revise a primary test or test a turning point.

A generation refers to the procedure used to select examples for a writer. Each such procedure started from the same code and had two chances to edit it. A difference between G3 and G4 does not describe a fourth edit of the G3 program.

## Separate the offers and the assignment of review

For all ten earlier and later pairs of the five generations, compare the first and second submitted rankings, the second reviewer on common alternatives and the terminal ranking. Repeat the terminal comparison using the existing control that always leaves the original reviewer in charge. The control receives both of the corresponding proposals in their assigned places. It may accept or decline a proposal and it may reinstate a predecessor. Its own menus can change as a result.

Let N denote final precision and F the precision in that control. The change in N is the change in F plus the change in N − F. The first term measures the difference that persists when review never changes hands. The second measures the difference in the contribution of changing review authority across the two offer sequences. This accounting identity does not separate the effects of individual edits. As a separate reference, compare the second draft and terminal ranking for each generation with the same full quadratic ridge fit.

On the full assessment, give the sign of each change within each writer. Split the twelve writers by whether the two **first** requests were identical. Use the same split to describe the subsequent outcomes. Second requests were never identical. Report the original means and the restriction on shared authors. The smaller groups of writers are comparisons of specific requests. The selection of different examples depends on the history, and identical requests can still produce different output. No comparison of these groups identifies the effect of an individual example.

## What entered and left the lists?

Every ranking covers 16 of 80 possible positions. Compare the sets chosen on each article within each writer. Partition positions by two indicators derived from the [existing features](../curation-adaptation/STUDY.md).

* A repeated word has a positive value of feature i. The normalized form occurred at least twice in the abstract.
* A word containing any digit, or an uppercase character after its first character, has a positive value for d or g. An initial capital alone does not qualify.

Cross these indicators to give four groups. They describe spelling and frequency. They make no claim about the identity, subject or importance of a term. Record positions only in the earlier list, only in the later list and in both. Count matches in each set. For each group, the added hits minus the lost hits divided by 16 is its contribution to the change in precision. A group can lose hits through fewer selected words, different words within the same group, or both. These counts cannot identify the causal effect of changing the coefficient of a feature.

Use both drafts, the active terminal ranking and the terminal ranking with the initial reviewer fixed. In the quadratic comparisons the second draft or terminal selection is the first list and the fixed fit is the second list. A positive change favors that control. Average with the [original weights](../common-edit/OUTCOMES.md). Each journal receives 60 integer units per writer, split equally among its retained pairs. Use one comparison of bit sets and a second count by position, and both reconstructions of the selected lists. Verify all margins against the public means and the equal count of added and lost positions. Publish only aggregates. No new model calls, decisions, targets or article requests enter this analysis.
