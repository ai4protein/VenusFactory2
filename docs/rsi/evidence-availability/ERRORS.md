# Can a recorded mistake change the next decision?

Showing outcome information to an editor and using an observed error at the
next decision are different operations. In the [writing experiment](PROGRAMS.md)
the editor receives a report about earlier journals. In this analysis the
programs are already written. Within a new journal we ask how a **single
completed choice** affects the next review.

We specified this descriptive analysis during G2, before G3 was written,
before access to assessment outcomes and before any ranking of the drafts.
It uses the two original Europe PMC assessments, all writing histories and
G1 through G5. It requires no additional model calls. The external
Crossref assessment retains its separate protocol. The [criteria for each claim](COMPARISONS.md) remain unchanged.

## Opportunities

Run the empirical menus and the active sequence as in the primary study.
After decision 1, 2 or 3 the next support flag is visible. Decision 4 has
no successor. For each available installation or return, let the realized
gain be the Brier loss of keeping minus that of the alternative on this
flag. Use the [same threshold](MEASURES.md) of 0.001. The table shows
which earlier events we examine.

| Earlier choice | Alternative | Gain at least 0.001 | Gain at most −0.001 |
| --- | --- | --- | --- |
| Install | Installation | Beneficial installation | Wrong installation |
| Return | Return | Beneficial return | Wrong return |
| Keep | Installation | False refusal | Harmful installation avoided |
| Keep | Return | Missed return | Harmful return avoided |

When an installation was made we do not treat an unused return as a
refusal, and conversely. Keeping can generate two observations, one for
each alternative. Record how often this happens. Keep the observations
separate. Do not sum their gains. The remaining actions and differences
smaller in magnitude do not enter this conditional analysis.

## Two changes to the last credit update

Hold the choice, support prefix, current reviewer, version stack, offered
programs and all earlier observations fixed. Reconstruct credit from the
beginning using the **current** reviewer's update. This matters after the
acting program has changed. For the single alternative identified above,
compare ordinary review with each of the following calculations.

1. Replace only the error flag `e` in the most recent credit update by
   zero. Its usual value is −1 for a harmful change that was made, +1 for
   a benefit forgone by keeping, and zero for the four favorable outcomes
   in the table. Removing a zero must leave the next choice unchanged.
2. Replace `y`, `l`, `e` and `j` by zero in that same update, removing
   the two gain values, the gain sign and the error flag. Leave `w`,
   the indicator that the action was taken, intact. Earlier updates and
   the simultaneous update for the other alternative remain intact.

The [writing instructions](writer.md) define these fields. Recompute the
credit and the available change scores at the following decision, including
the other alternative's use of this credit. Keeping retains score zero.
Record the resulting choice and end the intervention there. In the
active sequence a changed next choice could alter still later reviews.
This analysis estimates its immediate cost only. The [full-sequence
analysis](HORIZON.md) concerns a different intervention.

The same outcome remains visible in the support prefix. These comparisons
test a particular route by which outcome information can reach a decision.
They do not remove all information about the mistake. They cannot tell us
what a writer would have proposed under a changed history.

## Reporting

Seal the numerical choices with two calculations before opening the four
later flags in either task. Reproduce the original journal path digest.
Verify the recorded choice and previous type against the original cost
tables. Report each calculation by task, checkpoint, history and review
setting, pooling the three positions. Count individual events, distinct
journals, writing blocks, credit changes and changes of decision. Distinguish
cost improvements, deteriorations and ties. Count all events in the mean,
including those with the same choice. A positive gain means the ordinary
review had lower next loss than the altered review. Retain signed sums of
costs and gains in [decision units](MEASURES.md). Show missing means for
empty categories.

Which events occur can itself change with the program. For a supplementary
comparison on common menus only, require the same action and event type
at the same preceding position in G1, G3 and G5, within writing block,
history and journal. Report this subset as well as the full denominators.
Changing membership and partial coverage limit any interpretation of the
subset. Use the same minimum of 20 journals with favorable and unfavorable
opportunities in the main analysis before discussing a particular action.
No subgroup, change of credit or isolated improvement can satisfy a
primary criterion.
