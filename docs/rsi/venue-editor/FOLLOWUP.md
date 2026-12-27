# Where did the late gains go?

These checks were specified after the two assessment panels were scored. They explain observed decisions and motivate another experiment. They do not add confirmatory tests.

## Opportunity to learn from a vote

The incumbent judges a submitted rule before the rule is installed. An error in generation g can first appear in the prompt at g+1. Its recipient can submit a revised gate immediately, but that new gate cannot vote on itself. Only if it is installed can it judge the next proposal at g+2. The [exposure audit](posthoc_exposure.py) follows the aligned line through those steps.

| Previous terminal error | Observed | Reached next prompt | Two more rounds available | Revised gate installed and used two rounds later | Different vote on the same six inputs |
|---|---:|---:|---:|---:|---:|
| Refusal | 11 | 9 | 7 | 5 | 3 |
| Acceptance | 7 | 5 | 4 | 1 | 0 |
| Withdrawal | 3 | 2 | 1 | 0 | 0 |

The three changed votes after a mistaken refusal reduced opportunity loss once and increased it twice. The comparison fixes the later proposal and its six observations. Other aspects of history could also have affected the submitted rule. The absence of a revised vote after a withdrawal error precludes a claim that these paths learned to correct withdrawal mistakes.

Giving the initial fixed gate the same 47 valid inputs would have changed eight votes. In the observed direction of change, two improved and six worsened. Despite one fewer terminal error, the evolving gate incurred 1.29537 additional basis points of cumulative two-period opportunity loss. This replay holds offers fixed. It cannot reconstruct what would have been proposed under a different sequence of adoptions.

## The third generation

The third round is the first in which a proposal can reflect an earlier upgrade error. Newly submitted policy returns fell from the second round in both panels, by 0.144 and 0.327 basis points. Retained policies improved by 0.166 and 0.004. Several paths had different development and transfer outcomes. The following examples were selected for illustration after assessment.

* In [path four](calls/g3-p04-real.json), the candidate increased shrinkage when the two feedback halves disagreed and widened trial admission. The incumbent required `a + 0.2s` to exceed zero. A gains were +1.39947 and −4.48394. The score was −0.953894 and the incumbent refused. Mean B and C differences were subsequently +3.049 and +3.806. On the independent journal groups this submission would have improved the prior policy by 5.932 and 1.497.
* In [path six](calls/g3-p06-real.json), the incumbent withdrew after the trial. Its mean development C difference was +2.124, a terminal withdrawal error by definition. On the two assessments the proposed replacement would have reduced returns by 1.453 and 0.225. An adverse terminal label in a development vote need not predict transfer harm from that decision.
* In [path nine](calls/g3-p09-fixed.json), the retained offer improved upon the incumbent by 0.998 and 0.816 on the two assessments. The receipt name identifies the first condition in the randomized dispatch order. The same delivery also supplied the aligned line.

## Two accounts of policy value

Let B and C be the forced edit gains at trial and final use. Let R and W indicate refusal and withdrawal. The realized return equals (B+C)/2 − R(B+C)/2 − WC/2. Increases in the last two signed terms can reflect avoidance of harmful trials. The [decomposition](posthoc_gates.py) pairs generations on the same blocks and checks the identity before pooling journals.

| G5 minus G3 | All edits used in both periods | Refusal contribution | Withdrawal contribution | Realized change |
|---|---:|---:|---:|---:|
| Panel one | +1.0507 | −0.5843 | −0.0120 | +0.4544 |
| Panel two | +0.4176 | −0.3788 | −0.1538 | −0.1151 |

A different calculation swaps the G3 and G5 edit expressions and voting rules. Average each component's effect over the two possible orders of replacement. In the first panel, changing the editor contributed +0.3217 and changing the judge +0.1327. In the second panel these contributions were +0.0425 and −0.1576. This allocation of joint effects is descriptive. The two accounts partition the same change and cannot be added together.

## Consequences for another study

A new study should give every revision repeated opportunities to judge independent candidate upgrades before interpreting error-specific learning. Keep matched control offers and the incumbent vote visible even after a rejection. Record a separate experimental branch when two supervisors disagree, follow the resulting descendants on fresh material, and evaluate the decision to change rules against an equally informed fixed learner. Randomize access to the numerical terminal outcomes separately from access to a written error label. Use fresh sources for confirmation. These panels have been examined and cannot serve as a new prospective test.
