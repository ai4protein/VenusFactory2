# Can an editor learn from its own shortlist errors?

## Decision before the training index is opened

This development screen follows the [sampling audit](SAMPLING.md).
The only sample information used to design the windows was the
[coverage](coverage.json) and the frequency of fallback journal keys.
No article-level outcomes or rankings were inspected. The purpose is to
decide whether to spend a new model budget on the task. All training rows
will remain development material regardless of the result.

The 568 documents through 2000 form a common feature fitting sample. Make
five subsequent windows with the following end years and sizes before
forming pools.

| Window | Years | Articles | Use |
|---|---|---:|---|
| 1 | 2001-04 | 452 | First feedback |
| 2 | 2005-06 | 362 | First assessment |
| 3 | 2007-11 | 378 | Second assessment |
| 4 | 2012 | 608 | Third assessment |
| 5 | 2013-15 | 1130 | Fourth assessment |

Balance the later journals over eight streams using counts alone. Process
journals in decreasing total size with ties broken by ascending opaque
number. Minimize the increase in the sum of squared window counts for
the receiving stream across all five windows. Break ties by lowest stream
number. This retrospective assignment uses eventual volumes. No journal
key can enter two streams. These keys may split or merge journals, as
3,311 of 3,498 dates used a title fallback. The initial feature fit is
shared and could include journals in the later windows.

Within a stream and window sort by year then SHA-256 of the ASCII string
`vf-read-v1/` followed by the article number. Form consecutive groups of
eight, discard any incomplete tail, and order the eight within each group
by the hash alone. All feedback comes from completed earlier windows of
the same stream. Keep groups with no relevant articles or no possible
improvement. Do not treat the number of writers, parents, assignments or
groups as an independent sample size.

## Inputs and reference procedures

The [projection](projection.py) freezes six text rankings fitted once on
the initial sample. They use title words, abstract words, title character
trigrams, consecutive abstract word pairs, document structure and
a combined linear text classifier. The first five sum smoothed log document
frequency ratios for distinct features seen at least three times, divided
by the square root of the number used (one if empty). Add one to each
class-specific document count and two to its denominator. The sixth uses
a logistic fit on the normalized combined features. See the code for
bins and fitting steps. Discard text and the feature weights. Keep only
rank permutations and binary outcomes. Ties always favor lower row number.

A rule assigns 120 integer weight units to these six rankings. Its score
is the weighted sum of the six ranks (7 best, 0 worst). Read the top two.
Test seven frozen parents on exactly the same pools, each single ranking
in order and then equal weights. Count documents with an entry, not entries.
Test every revision on the subsequent document window from the original
parent. This comparison holds the target of each edit fixed. There is no
model training on future outcomes or generational inheritance in this pilot.

## Which historical mistakes matter?

Recompute the actual decision of each parent on the earlier windows. For a
pool with at least one overlooked positive and at least one admitted negative,
compute the following vector of six rank contrasts:

    mean(overlooked positives) - mean(all unread)
        - mean(admitted negatives) + mean(all read)

All other pools contribute zero. Centering removes the mean contrast
expected from uniformly reassigning the same labels within the two sets.
The two errors can describe the two ends of one swap. Sum across earlier
pools and retain the positive parts. Blend half the parent with half this
normalized support, using largest remainders and lower column first for
ties. With no positive support, retain the parent. This fixed editor
constructs new rank combinations. It does not restrict the output to
the seven starting rules.

Contrast the editor with the following references.

* The original parent. Also report each fixed rule and the best one over
  the entire evaluation, identified retrospectively.
* The same editor with outcomes reassigned independently within selected
  and unselected sets, preserving exact yield, frequencies and opportunity
  in every pool. Use 32 seeds starting at 510000, resetting the generator
  at the start of each stream, parent and assessment. Shuffle in original
  index order, selected before unselected, pools in chronology order.
* The same update applied to the next parent's error vector cyclically.
  Both use the same earlier articles. This changes decisions as well as
  error incidence and is a sensitivity comparison.
* A selector taking the highest total earlier yield among seven parents,
  breaking ties by parent order.
* A fixed supervised rank combiner using all earlier labels independent
  of the parent. For each column sum (2 * rank - 7) over positives.
  Normalize positive parts to 120 by the same apportionment, using
  equal weights if none. This comparator can recompute any parent's
  decisions from the full pool. The experiment tests a specified use of
  error assignment and cannot prove that full supervision lacks the signal.

## Advance criteria

Average equally over assessment pools within stream and window, then
streams, windows and parents. First average over seeds for the permutation
control. Recompute differences after omitting each stream in turn.
Report raw switches, hits gained and hits lost as separate counts. Lost
and gained hits refer to the net difference per pool. Keep the article
replacement count even if the hit count stayed the same.

This screen advances only if all of the following conditions hold.

1. All 40 stream windows contain at least three complete pools. There
   are at least 160 assessment pools and all eight streams are present.
2. In at least 30% of assessment pools the parents disagree on the
   two-paper set. Retrospectively taking the best parent per pool would
   gain at least 0.10 hits per pool over the strongest single parent.
   At least three feedback windows (1 to 4) contain eight distinct
   correctable pools each under the equal parent.
3. At least 24 of the 32 assignments move one or more labels in at least
   20% of correctable parent-pools across windows 1 to 4. Count a pool
   once per parent using the final history. The paired editor and the
   shuffled editor differ in their two choices on at least 10% of
   evaluations on average.
4. The paired editor beats the unchanged parents and shuffled feedback
   on average and after deleting any one stream. Its mean advantage over
   the peer editor is positive. At least three of four windows show a
   positive advantage over shuffled feedback.
5. At least one of the three procedures using earlier labels (paired,
   historical selector, supervised combiner) exceeds the best single
   fixed parent by at least 0.02 hits per pool, or one additional
   annotated paper per 100 reading positions. The paired editor from
   equal weights must also improve on equal weights.

These are internal feasibility thresholds, not statistical tests of
sustained learning. A failure stops model calls and held evaluation on this
design. A pass still requires a separate precision analysis, untouched
external samples and comparisons of executable editors across generations
under common targets and feedback. Changes across publication windows
alone cannot establish that the editor improved.
