# Evaluation and interpretation

## Common opportunities

Every journal in each period receives the same nine held menus and
all locked revisions. The fixed components and roles are specified
in [the design](design.md). Use the first 20 retained papers of each
reserved journal in the order and roles defined by [the earlier
assignment](../reviewer-transfer/assignment.md). Confirm the complete
role digest and use the same training articles as before. Make every
decision from the first 16 labels per flag and title forecasts.
Seal all action sequences and verify their digests before releasing
the last four labels per flag. Invert those labels in a separate
replay to check invariance. The 112 earlier and 82 later journals
receive equal weight per journal. Report periods separately as well.

For block b evaluate each draft gate G0 to G4 on the 84 slots outside
b (seven other blocks, three arms, four revisions). The current
reviewer is raw audit and its predecessor is conservative audit.
Use both reviewers' actual menu selections. For an unavailable offer
or a reviewer equal to either reference, use the current reviewer
and record that the challenge lacks three distinct reviews. Do not
discard that slot. Use the same convention for every gate. Other
scores are compared with zero, with ties resolved in order keep,
install, restore. A reviewer differing only in expression is eligible
even if all its decisions coincide on that journal.

The main loss for a given gate is the mean terminal Brier loss of
the selected reviewers across these slots. Every menu's loss is a
mean of 48 squared errors. Compare gates on these identical slots.
Compare drafts separately by applying their review component directly
on all menus. To measure interaction, separately cross each block's
three G4 gates with only the seven other blocks' G4 offers per arm,
preserving unavailable slots. These comparisons are descriptive.
Use original units for features and multiply loss reductions by
10,000 for presentation.

## Native decisions

In each journal run the four offers for every writer independently
starting from G0. For the fixed gate comparators keep the actual
offered pairs and stack equality checks. Substitute only the rule
that selects the action, leaving the identities of the offered and
installed versions intact. For the install comparator push any new
version and otherwise keep. Retain the full G0 to G4 terminal loss
paths and actions, legally available alternatives, opportunity counts
and error costs. For follow-up after G4, present each of the same 84
external slots to a fresh copy of the final stack. Use the actual
offered pair, including repeat handling and legal restorations. These
follow-ups are independent copies of a state, not independent journals.

## Directional tests

The primary family consists of twelve contrasts, all paired within
author block and journal. Positive favors improvement. A control
contrast on change subtracts its improvement from matched improvement.

1. Four consecutive matched gate improvements, G0 to G1 through G3 to G4.
2. Total G0 to G4 improvement of the matched gate.
3. Two contrasts in gate change from G1 to G4, against reassigned
   and absent feedback.
4. G0 to G4 improvement in directly applied matched reviewers.
5. G0 to G4 improvement on the native matched stack.
6. Three matched native G4 comparisons against always installing,
   raw audit gating and conservative audit gating.

Use 20,000 resamples with Python Random seed 65073. In each draw
first sample eight block indices with replacement and then sample
112 and 82 journal indices with replacement within the periods.
Use a shared draw for all contrasts. Compute three distributions,
varying journals alone, blocks alone, and both. Report the lower
quantile at 0.05 / 12, linearly interpolating sorted values at
19999 times that probability. Use exact paired sums through the
decision on the sign. Results condition on the shared slate of
proposals and training materials. Block draws do not recreate a new
candidate library or quantify all variation in retraining.

Require positive lower bounds in all three analyses for every test,
at least one unit each of matched total gate and native gain, and
positive total gate and native gain in both periods. Both gate
change contrasts must remain positive after omitting any one writer
block. Require an advantage for the matched G4 gate over each other
G4 gate arm. For a claim about learning a particular action require
at least eight journals showing material error of that type at G0
on the common challenges and reduced mean error cost per challenge
at G4, with the same denominator. Require all three for a general
claim. Report missed gains, harmful installs and harmful restorations
even if another component offsets them. A native rollback claim
also requires eight journals with a real restoration decision and
a positive mean contribution of chosen restorations over keeping.
Neither absent opportunities nor a failed improvement test indicates
equivalence.

Publish all outcomes regardless of direction. This is a bounded
experiment on bibliographic annotations with repeated author
prompts, retrospective covariates and limited independent units.
It cannot demonstrate universal self-improvement or replace evidence
on scientific tasks with independent truth labels.

## Exposure and version attribution

Record each new wave separately, with the arm, block, writing
generation and digest of the cumulative input. For each gate action
count distinct development journals with a material error under
the most recent draft on the common probes. Separately count errors
in the latest decision by the active incumbent on that wave and the
version making it. The summary enters the prompt before generation
g is written. The first possible native restoration feedback is at
G3. A G4 gate can act only on follow-up offers. Exposure in the absent
arm is zero. Old waves repeated in a prompt add no new journals.
A reassigned label indicates a control error, not an observed matched
outcome. Report whether the submission was valid and changed the gate.

For each error type require a corresponding matched exposure on at
least eight distinct development journals per block before a valid
gate rewrite, as well as greater reduction in that action's mean
error cost from G1 to G4 than both other arms, for an interpretation
in terms of feedback use. Count each new exposure once at its first
presentation. Otherwise describe only changes in error costs. These
are additional necessary checks. Aggregate feedback without targeted
removal cannot identify the causal contribution of an individual
error or isolate one class of feedback. Report native decisions and
common probe decisions separately throughout.
