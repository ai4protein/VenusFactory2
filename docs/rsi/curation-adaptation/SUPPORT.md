# How often can a decision change the list?

This descriptive analysis was added during writing after the two [delivery incidents](TOOL_EVENTS.md), before opening either assessment. All [planned comparisons](ANALYSIS.md), rules, assignments and criteria remain fixed. Neither a changed decision nor an attainable improvement establishes a gain on human annotations.

## A common label for each position

Several writers may select the same words in the same target article. A position can enter one list and leave another. The overlap calculation in the original plan bounds each pair of lists separately. Adding those bounds can count mutually exclusive gains.

For one article and one comparison, let \(c_{wi}\) be the signed coefficient of position \(i\) for writer \(w\), in units of 1/384. A list in an average of \(m\) top-16 lists contributes \(24/m\) for each selected position, with the sign of its term. Sum these contributions over menus and turns. The coefficients sum to zero for each writer. Write \(y_i\) for the unknown indicator of an indexed position. The mean effect for this article is

\[
\frac{1}{12 \times 384} \sum_{i=1}^{80} y_i \sum_{w=1}^{12} c_{wi}.
\]

For any assignment of binary labels the absolute effect is at most

\[
\frac{1}{12 \times 384} \sum_{i=1}^{80} \max\left(0,\sum_{w=1}^{12} c_{wi}\right).
\]

This upper bound is attained for that comparison by assigning one to positions with positive summed coefficients and zero elsewhere. The negative limit has the same magnitude. Averaging these bounds over pairs within journal, then over journals, preserves attainability because each target occurs in one pair. This treats the 80 indicators as unrestricted binary labels. Real annotation conventions can impose additional constraints. A separate maximizing vector for each contrast does not establish simultaneous attainability, statistical power or probable effect size.

[The calculation](article_bounds.py) writes one row per panel, sample and comparison. The three columns of limits in `article_bounds.csv` are the original pairwise bound, the bound with common indicators across turns within each writer, and the bound with common indicators across all writers. Each must be no larger than the previous one. Report how many pairs have any nonzero coefficient after summation. A limit below 0.005 rules out the four minimum changes in the full sample. For other comparisons, including all author sensitivities, the relevant exclusion is an exactly zero limit. A large limit leaves the question open.

## Where the changed decisions lead

[The list comparison](list_changes.py) uses five fields to identify each row in `list_changes.csv` and `hit_changes.csv`.

| Comparison | Candidate | Reference |
| --- | --- | --- |
| installed_step | Ranker in control at this turn | Ranker in control at the preceding turn |
| draft_step | Most recent valid draft | Most recent valid draft at the preceding turn |
| installed_vs_draft | Ranker in control at this turn | Most recent valid draft at this turn |
| with_vs_no_review_return | Final installed ranking | Final ranking when returns of review authority are suppressed |
| with_vs_no_rank_return | Final installed ranking | Final ranking when returns of the ranker are suppressed |
| succession_vs_G1 | Restart with this revision's succession rule | Restart with the G1 succession rule |
| history | Fixed reviewer with delayed observations | Same reviewer with those observations withheld |

The first five comparisons use one list per writer and article pair. G0 is the reference at turn one. The last two use turns two through five. Separate the rule's own proposal menu from the two other menus combined. At each succession comparison, count the differences in the immediately preceding transfer action and reviewer index. Also count rankings for which the reviewer index has differed at least once since the start of that episode. Different ranker indices can refer to identical functions, which can select the same list on a particular article.

The first table contains counts of opportunities, ranker changes, changed lists and positions replaced. The latter count is half the size of the symmetric difference. The mean replaced fraction uses equal journal weights. The second table splits changed lists into those gaining hits, losing hits or maintaining the same hit count. Columns for extra hits and lost hits use raw counts. Weighted positive and negative magnitudes on the precision scale subtract to give the paired mean. For a revision of the history rule, the gain from past observations at that generation is L. Its change is L at the later generation minus L at the earlier one. A large change in submitted rankers can coexist with an unchanged succession rule.

Counts reuse articles, writer histories and proposal menus. Comparing evolving trajectories can change later opportunities. These descriptive decompositions locate losses and cancellations within this task and do not evaluate revisions of the model weights.

## Sequence

Create both label-free tables after independent verification of the trajectories. Check them again before releasing targets and preserve their hashes in the decision commit. Derive the signed table only from a locked final outcome record. Repeat the checks with the same hashes. The private input directory is required for these commands. Public tables contain no article identifiers, positions, text or per-article labels.

```sh
python article_bounds.py --check REVIEW
python list_changes.py --check-scope REVIEW
python list_changes.py --check RESULTS
```
