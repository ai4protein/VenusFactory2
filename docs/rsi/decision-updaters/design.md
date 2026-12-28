# Can a revision improve the next learning step?

## Question and comparison

An earlier [failure](../program-audits/README.md) showed that better
choice among three screening programs could not repair many losses.
Adding new programs brought the final result up to that of a single
fixed alternative. We now ask if a later **procedure for changing an
approval policy** makes better use of a new audit than an early one.
The output of each author is a pair of expressions. Applied to a
parent policy and feedback, the expressions produce a fitted decision
policy. No score on the writing data establishes transfer.

One task estimates the presence of a link flag on articles found in a
protein literature search. We use [the first two flags](sampling.md)
in separate tasks. They share journals and articles. Use equal weights
for the two tasks, then for journals. Publication order here defines
a split and does not establish historical availability of information.
Use four consecutive pools of four publications in each eligible
journal. Keep all same-day boundaries. Use one episode per journal and
flag, with both of two possible starting methods as paired sensitivity
conditions. Each journal has weight one in the analysis. The two starts
share the forecasts and the final articles. Count distinct journals
rather than multiple runs of a policy as independent sample units.

## A real displacement, a proposed correction and an audit

Use the [fixed normalized logistic model](../revision-calibration/title_models.py)
on words of all eligible fitting titles for each flag. Round probabilities
and the training fraction positive to the nearest millionth. No fitting
journal can contribute an episode. A word model W predicts p for a title.
A local model J uses the first four responses, giving each future
article probability (sum of responses + 2 times the training fraction)
divided by six. A third method H adds to each word forecast one sixth
of the sum of observed minus word-predicted outcomes on those same
first four articles, then clips to the unit interval. All use information
available before testing W and J. Do not refit the models.

Start with W or J. The uninstalled competitor takes over only for lower
mean Brier loss on the second group. A tie keeps the initial method.
The third group is an additional audit. Now choose keep, install H, or
restore the predecessor if displaced. Restoration is not available
otherwise. This first displacement is rule-based. The ensuing program,
not a human, makes the three-way decision. We do not describe the first
displacement as an autonomous upgrade by the author. Score the final
four articles using mean squared error of probabilities. Report
unscaled loss or its reduction in units of 0.0001. Expected target
is the same probability across all arms for a given method and title.

Define b and c as current minus option loss on the second and third
pools. For the fourth pool d is the mean squared difference between
option and current forecasts and h the mean signed difference, option
minus current. Other fields mark current W, a previous displacement,
and a restoration option. Target outcomes never enter these features.
Keep has score zero. Choose the largest strictly positive score,
preferring install on ties. A harmful keep misses a strictly better
alternative. A harmful install or restoration loses to keeping.
Regret also includes switches that beat keeping but lose to the other
choice. All options are evaluated after a decision regardless of which
was selected.

## Updating the decision policy

Start with three parents scoring b/2+c/2, c, and (b+3c-d)/4.
A credit expression maps each completed audit into a numerical teaching
target for each available switch. It can use the realized Brier gain,
the score and chosen action of the parent, and the size and type of
past mistake. A regularized linear fit predicts the credit conditional
on the seven features. A second expression can use the fitted prediction,
mean credit for that switch type, parent score and current evidence to
rank its actions. With a masked audit, both fitted and average credit
are zero and the second expression still runs. A constant replacement
rule therefore receives no automatic credit for responding to history.

Use an intercept and b,c,d,h multiplied by 4,4,8,2 respectively, with
the three binary indicators unscaled. Each journal gets total weight
one per flag and start. Divide it equally across its eligible switches.
Minimize the weighted sum of squared residuals with squared coefficient
penalties 0.5 for the intercept and 2 otherwise. Fit each flag, start
and parent separately. Clip teaching values and approval scores to
[-1,1]. Decision inputs to each expression and final outputs have six
decimal places. Use the [existing expression interpreter](../../../src/agent/scientist/evidence_lab/offline_replay.py).
The initial updater regresses the difference between actual gain and
parent score and adds half of the predicted residual. Retain a direct
one-shot ridge fit of the true switch gains and an unchanged parent
control, both given the same articles.

## Information screen before author requests

Order complete development ISSNs by SHA-256 of adapt-wave/ and their
journal digest. Deal in round robin order to four waves. For each
wave use the first half (round down) to fit the updater and the second
half to measure its decisions. Reassign all four terminal label pairs
of a journal together to the next journal in circular order within
each half of the wave. Recompute all realized losses at the receiving
forecasts. Leave initial forecasts, audited evidence and parent rules
unchanged. No one sees the true fourth-pool labels in a reassigned
report. Reports with no observations contain only structural information.

Require at least 160 journals and 20 per half in each wave. Pooling
over both starts, require for each endpoint separately at least
12 distinct journals with each action uniquely best by at least
0.002 Brier and 12 with each action harmful by at least 0.002.
For each action require exercised harm of that size on at least eight
journals per endpoint under at least one of the three unmodified
parents. Require at least 20 journals per endpoint where reassignment
changes the set of optimal actions and at least 20 where an unmodified
parent's positive-regret indicator changes. Check that the actual
displays differ between matched and reassigned reports in all four
waves. Require on each endpoint at least 0.002 Brier room for the
within-choice oracle relative to the best constant W, J, H or equal
mixture of these three methods. The average weights starts equally
within journal. Each fixed alternative may always be chosen as a
comparator, even if not available to the actor. The hindsight optimum
cannot serve as an implementable comparator.

These are minimal coverage and manipulation checks for an experiment,
not thresholds of efficacy. If they pass, conduct a model development
study. All reservations, token accounting and the rule for proceeding
to a separate transfer must be fixed before authoring. Do not request
a model on this sample if the information checks fail. Do not compute
a test on earlier protected panels. Only a locked comparison on unseen
journals can support a transfer claim.
