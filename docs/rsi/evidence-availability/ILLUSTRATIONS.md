# Inspecting one review

The [review procedure](PROGRAMS.md) assigns a score to installing a draft
and, if possible, restoring the previous version. Keeping scores zero.
This guide explains how to read a decision without mistaking its score
at the time for its later cost.

## Which example to show

During the second writing round we specified an ordering for illustrated
errors. Use the paired condition at G5 in the active sequence. For each
of the two original tasks find the first occurrence of each
[error type](ERRORS.md) at the original 0.001 threshold. Search ascending
journal position, writing block and review step. Here all four decisions
can contribute, including the last one, which has no subsequent review.
Show the position or explicitly note that no such event occurred. The same
case can illustrate two missed alternatives. The order does not select
the largest loss or assume these cases are representative.

The first journal and block also provide a fixed starting point for
comparing G1, G3 and G5 on the common menus. That comparison does not
condition on a mistake. For aggregate estimates use the
[primary comparisons](COMPARISONS.md).

## What the evidence means

The [reader](access_trace.py) uses the published numerical observations
and programs. It recomputes all paths for one journal and requires a match
with the stored digest. It also checks the entire selected row of costs.
The top line identifies the group and checkpoint. Earlier versions can
still govern later decisions. A reference label in place of G1 indicates
the fallback for a missing first draft.

* **Before the decision**, the known flags are the completed lookups.
  The stack runs from the oldest retained version to the current one.
  Credit for installations and returns is recalculated under the current
  reviewer. Each option has a predicted probability for the next citation
  or, in the fourth step, four probabilities. The highest score wins. An
  asterisk marks the selected action. If the common menus are used, the
  earlier support losses determine how the next menu is constructed,
  independently of the displayed recommendation.
* **After the decision**, the observed flags determine the next loss.
  Gain is the loss from keeping minus that from the chosen option. Regret
  compares the chosen loss with the smallest realized loss on that menu.
  On the active G5 path, the final-loss column intervenes at that step
  alone, then lets the resulting reviewer finish the sequence. A better
  immediate decision can have a worse consequence on the final articles.
* **In the numerical output**, probabilities, signals and credit are in
  thousandths. Each polynomial contribution and score is in millionths.
  The scale for the cost of one action is 4,000,000. Summary losses use
  16,000,000. Each signal is defined in the [writer specification](writer.md).
  The previous error flag is separate from the gain and its sign.

The trace explains how the submitted formula selected an option. It cannot
establish why the writer submitted that particular formula.
