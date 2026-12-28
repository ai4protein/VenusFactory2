# Authorship, transfer and falsification protocol

This document fixes the analysis before the development flag checks.
The [primary design](design.md) is binding. All outcomes concern
retrospective literature indexing. Both stages of a decision use the
same chronological article groups for every arm.

## Operator and falsification

Let U be a program that turns completed decisions into a numerical
credit and predicts a new action score using a fitted regression.
The parent supplies unrounded scores, including the exact tie policy
of the implementation. Expression inputs and outputs are rounded to
six decimals. The switch-type mean is the ordinary unweighted mean
among examples of that type. Only the regression divides each
journal's weight across its eligible switches.

For a target group with loss L define

* A(U) = L(unchanged parent) - L(U fitted on a fresh audit).
* F(U) = L(U fitted on a reassigned fresh audit) - L(U fitted on
  the correctly linked version of the same audit).
* C(U) = L(U with no fresh audit) - L(U fitted on a fresh audit).

Each difference holds fixed all target data, parent, program and
forecasting alternatives. Only the history for fitting changes. In F,
keep all the same evidence and terminal four-label vectors. Rotate
the vectors among the support journals as in the design. Never rotate
the terminal labels used to **measure** a test difference. This is
distinct from reassigning evidence during authorship, which replaces
the delayed results in both halves before computing author summaries.

C alone is insufficient. The fixed program credit=1, score=m switches
on the presence of an audit but ignores its content. In a synthetic
case it improves Brier loss by 0.36 over masking while F is zero.
Keep it as a negative control. Include the direct ridge updater, G0,
the unchanged parent, W, J, H, their equal probability mixture and
the best fixed forecast selected on the preceding writing waves.
All controls can use the same forecasting evidence. Mean outcomes
give equal weight to writers, endpoints, starts and parent policies,
then journals. Paired uncertainty calculations must keep all rows
of a journal together. Programs from different generations share
a lineage. Journal uncertainty does not establish repeatability
across independent samples of authors.

## Writing four generations

Proceed only if all preflight checks pass. Request gpt-6.3-astra with
ultra effort via the local Codex CLI. Three lines, three arms and
four generations give 36 single-use requests of at most 720 seconds
each. Within a generation rotate arm order across lines. Each request
has the same schema, expression limits, revision opportunity, timeout
and tool restrictions. Actual token counts and elapsed time can vary.
Retain all reservations, failures, status codes, retries inside a
request, usage counters and numerical submissions. A failure keeps
the parent, with no replacement request. A delivery-integrity failure
stops the experiment. A request setting does not prove which model
a service ran. Record returned telemetry separately.

Start each path at the same U0. At step g show the installed updater
and last displaced updater. Matched authors get a new wave report.
Reassigned authors get the report computed after rotating results.
Unaided authors get no observations. Never label the arms in
the author message. Each informed author also sees the performance
of the preceding keep, install and available restore choices on the
current wave, including the rejected proposal. Informed summaries
use the same treatment for this whole-program feedback as for
the action-level observations. No side channel supplies the correct
target on reassigned or absent paths.

Author a new credit and score, predict a numerical direction of benefit
by naming one of loss, refusal, adoption, reversal or regret, and
separately decide whether to keep, install or restore the entire
updater. Keep rejected submissions for evaluation. An unchanged
program cannot be installed as a new one. Restoration pops the stack.
The recurrent lineage includes the effects of earlier choices, so
this is a contrast between training regimes. It does not isolate
just the last message. The decision to adopt an updater and a fitted
updater's decision to switch forecasters are reported separately.

## A test before opening later journals

For g=1,2,3, score versions U0 through Ug on wave g+1, whose article
outcomes have not reached these versions. Use the same first-half
support to fit each one and the same second half for evaluation.
Evaluate each submitted alternative on that wave as well. Report
the outcomes of harmful installations, missed gains and erroneous
restores separately, including exposure counts. Perform these
comparisons only after authoring is locked. There is no fifth
development wave. No score for G4 on the development sample can
be called prospective.

On wave four evaluate the late-minus-early differences in A, F and C
for G3 versus G1. Require positive A and F at G3, a positive G3-G1
change in both A and F, and positive matched minus control contrasts
in both changes against each training control. Require matched G3
loss below the direct ridge baseline and below the best fixed
forecaster selected from waves one to three. The static comparator
is selected separately per endpoint by mean Brier loss on the final
pools of those waves. Ties resolve in order W, J, H, mixture. Require
all 36 responses valid and all token totals observed. Any failure
leaves later journals unopened. These are filters for spending on
an independent experiment, not tests of statistical significance.

## Requirements for independent transfer

A pass permits a separately locked retrieval of journal residues
five to seven from first publication year 2010 under the filtered
search, with explicit cross-frame duplicate checks before scoring.
The 2009 title models must be frozen. Retain all linked outcomes
including the previously withheld reference flag. A new split must
hold out whole journals. Use the fixed G1 and G4 updaters on identical
fresh starts for each test. Measure the difference in the change of
F and A between matched and each training control, action harms,
sensitivity to omitting lines, and comparison with fixed, ridge and
static selectors. A positive late effect without that differential
gain does not establish improving ability. Fix sample requirements,
effect sizes, multiplicity and analysis code before transfer access.
Even successful transfer of an indexing decision cannot establish
experimental protein engineering performance.
