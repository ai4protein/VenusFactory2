# Why did the installed reviewer never return to its predecessor?

This is a post hoc diagnosis of the [archived upgrade experiment](../reviewer-upgrades/README.md).
The analysis uses no new citation outcome. The native decision compares an installed
reviewer with its own predecessor. A comparison against a fixed reference in the
separate common-offer experiment is a different decision.

## What the reviewer knew

Let L(P) be the mean of the four audit-fold losses of reviewer P at one journal.
The evidence for installing Q over P is L(P) - L(Q). After installation, the
evidence for restoring P is L(Q) - L(P) **on the same four folds**. The mean
therefore reverses sign exactly, the dispersion and disagreement rate do not
change, and the number of improved folds becomes the earlier number of worsened
folds. Both equalities and ties matter. The incumbent's gate may still change its
decision because it can depend on the other offer, uncertainty and switching.
A positive installation estimate is sufficient to make the reused mean negative.
It does not logically preclude a return by a more general rule.

| History available to the writer | Legal returns | Journals | Negative, zero, positive audit estimate | Return score below, equal to, above keep | Actual returns |
|---|---:|---:|---:|---:|---:|
| Matched | 576 | 34 | 576, 0, 0 | 282, 294, 0 | 0 |
| Reassigned | 856 | 39 | 834, 14, 8 | 390, 466, 0 | 0 |
| Absent | 508 | 37 | 508, 0, 0 | 421, 87, 0 | 0 |

These estimates use the integer precision available to the gate. Before rounding,
the reassigned arm had 22 positive estimates, of which 14 rounded to zero. The
matched arm contained 220 distinct directed comparisons of predecessor and
incumbent reviewer within journal. Some pairs recurred at different offers or
with different gate programs. The 576 decisions are neither 576 independent
experiments nor 576 separate journals. Except for offers and decision rules,
these comparisons had no new information about whether installation had helped.

## Terminal check

Among the 576 matched decisions, replacing the incumbent with its predecessor
would have lowered terminal loss in 231 cases at 13 journals, tied in 154 and
raised it in 191. The predecessor was uniquely best among the available actions
in 190. Among the 220 distinct reviewer comparisons the corresponding counts
against keeping were 87, 62 and 71.

Of 294 zero return scores in the matched arm, 5 lost to a positive score for
the new offer. The other 289 tied for first place and the incumbent won by
priority. A single decision in favour of the predecessor in those tied states
would have lowered loss in 122 cases, tied in 71 and raised it in 96. Among
the 28 journals containing these ties, 12 had a positive sum, seven had zero
and nine had a negative sum. The slot-weighted gain was 1.89342 in units of
10,000 times the Brier score over these ties. Deleting one journal at a time
allows the sign to reverse. There were 46 first-place ties in the early period
and 243 in the later period. All 96 harmful changes occurred in the latter.

These prices compare outcomes at the observed state. They do not follow the
different path that an earlier return would have induced. They provide no
estimate of the effect of deploying a tie-breaking change. Nor do they explain
the G2 to G3 decline on common offers. That analysis compares proposed rules
against a fixed reference. The diagnosis motivates a new experiment with
separate evidence after installation.

## Reproduction

From this directory in the released repository, run each in a fresh process.

```
python -B -E -S retrospective.py --check
python -B -E -S check_reuse.py --check
```

[The first calculation](retrospective.py) checks the old input and program
commitments, inverts terminal labels to verify unchanged features, reconstructs
native actions and checks the comparison identities for every legal return.
[The second](check_reuse.py) works directly from the archived actions. It
reconstructs fold profiles, uncertainty, scores, legal options and terminal
prices separately. It shares the previous archive reader, projections and
expression interpreter. This is an implementation cross-check. It does not constitute an
external replication. [Reused evidence](reused.json) gives counts and exact
numerators. [Tie analysis](ties.json) reports counts and deletion bounds.
Multiply a gain numerator by 10,000 and divide by the common denominator and
number of slots for a mean in scaled Brier units. A remaining positive
denominator cannot change the sign of a deletion result.
