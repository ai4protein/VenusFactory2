# Can an agent learn when to reject or undo a program revision?

## Choices and evidence

Use the [archived program submissions](../decision-updaters/programs.json)
from the preceding study. Each of nine earlier paths has three
complete menus. At G2, G3 and G4 the incumbent is the installed
program before that revision, the proposal is the actual submission,
and the alternative is the most recently displaced version. Include
the declined G4 proposal. Check every stack against the archive.
The proposals are fixed, so we isolate the ability to review them.
We cannot infer a causal effect of proposal ownership by comparing
with the earlier simultaneous writing and approval experiment.

Separate previous author lines as well as [journals](sampling.md).
Use all 18 menus from earlier lines zero and one for development
and the nine menus of line two for subsequent evaluation. Each set
has all three earlier feedback arms and all three revision stages.
Programs can share ancestors, formulas, or equivalent decisions.
The original G0 and the fitting procedure are shared. The new judge
cannot see program identities, author identities, stages or old
decisions. A judge is an expression for each of two alternatives.
Keeping scores zero. Maximize score with ties in order keep, install,
restore. The arms have the same menus and evidence at decision time.

Fit each program once on the first 16 papers of each support journal
using the previous [updater protocol](../decision-updaters/design.md).
In each new journal keep the first 12 articles for the earlier three
steps. Run all programs twice with this same context, for articles
13 to 16 (observed audit) and 17 to 20 (unscored forecast). Only
probabilities on the latter four can be used. On each set of four,
the programs make their internal choices separately for two flags,
two starting methods and three parent rules. Each paper contributes
the mean Brier loss over these twelve predictions. A whole-program
decision covers all 48 predictions on the last four papers.

For each challenger compute five features. Use the mean paired audit
gain relative to keeping, its sample standard error among the four
articles, and the fraction of those articles with a positive gain.
On the unscored articles use the root mean square shift relative to
keeping and the mean signed shift, over all 48 predictions. Features
are rounded to millionths. Terminal losses use the original rational
probabilities. Average menus within journal before comparing journals.
Equal weighting of journals is primary. Candidate cases, authors and
individual predictions cannot be counted as independent journals.

## Feasibility before model requests

Require at least 20 support journals, 16 in each writing wave and
64 in the test partition. Look only at development outcomes. For
each action require at least eight distinct journals where some menu
makes it uniquely best by at least 0.0001 mean Brier and eight where
choosing it has regret at least 0.0001. Require at least eight
journals with an executable baseline choosing each action at a
cost of at least 0.0001. Count a harmful keep by the missed best
gain, and a harmful switch by its cost over keeping. Use the audit
winner as that executable rule. To test reassignment, rotate both
four-article terminal label vectors jointly to the next journal
within a wave, and recompute all terminal losses on the recipient's
predictions. Keep all original audit and forecast features. Require
at least 16 journals where the set of optimal actions changes on
some menu, and distinct matched and reassigned reports at the
initial policy on all waves. Require at least 0.0001 mean Brier
between the hindsight menu optimum and the best of constant keep,
always install, always restore, and the audit winner.

These are study eligibility checks. No experiments are commissioned
on a failed screen and no sealed test cases are released. In that
case report the development results for all controls, including
observations with no possible effect of a change in decision.

## Four rounds of writing

Use a shared initial policy that selects the audit winner. The
matched authors receive feedback on choices made by the current
policy on a new development wave. The reassigned authors receive
the report calculated after rotating outcomes. Unaided authors see
no examples or results. No one receives outcomes from the subsequent
test. All receive the same specification and their active policy.
The numerical summary includes the action taken, audit evidence,
harmful decisions and the counterfactual costs of every alternative.
Each revision can replace both score expressions. Apply a valid
submission as written. Failed requests keep the preceding policy.
Adoption of the judge itself is automatic. Autonomous decisions
concern the three earlier program versions.

Use local Codex requesting gpt-6.3-astra at ultra effort, 720 seconds
per slot, three independent calls per arm and generation with no
replacements. Repeat four times for 36 reserved opportunities. Track
individual reservations, service failures, reconnects and counters.
Rotate arm order across lines. Equal opportunities do not imply equal
tokens. Lock all decisions, programs and logs before scoring the
later journals. An integrity failure, an invalid submission or a
missing input or output total prevents opening the test set.

## Evaluation and interpretation

Every judge G0 through G4 faces exactly the same held journals and
menus. Report Brier reduction versus always keeping and mean regret
within menu. These are transformations of the same loss. Report
harmful installs and restores, missed benefits, action frequency,
strict wins and opportunities. Include always install, restore,
keep, audit selection, paired gain minus one standard error, a
regularized linear prediction of switch gains fitted on development
journals, and the best constant role on those journals. Also report
the fixed equal mixture of the three underlying forecasts as a
reference outside the choice set.

Require G4 matched gain of at least 0.0001 over both keeping and
the audit winner, matched G4 better than each other fixed reviewer,
and greater gain from G1 to G4 than either authoring control. To
claim sustained gains in review quality require all successive
matched gains and the G4 minus G1 difference in gains against both
controls to have positive simultaneous lower limits. Use 20,000
paired journal resamples within the four test groups and a one-sided
Bonferroni 5 percent family across the four successive and two
between-arm contrasts. Also show each author and require both
control contrasts to be positive when omitting any single line.
This quantifies sensitivity to journals, conditional on support,
menus and authored policies. Three lines cannot establish general
repeatability of authoring. Do not infer autonomous restoration
without observed restorations and lower loss from them. Do not
infer improved proposal generation, recursive improvement of the
judge replacement mechanism, or a biological outcome.
