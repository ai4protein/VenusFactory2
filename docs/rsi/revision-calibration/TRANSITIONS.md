# Additional descriptive audits before calibration

The [decision protocol](PROTOCOL.md) and [amendment](AMENDMENT.md)
are fixed. This additional analysis was conceived after requesting
development revisions, before examining author programs or calibration
outcomes. It changes no author input, selection rule, contrast, threshold
or allocation. All revisions are retained. Do not use this analysis for
promotion, selection of journals or a new significance test.

## Decompose each transition

For each adjacent program pair, cross the old and new mixture rules with
the old and new gate on the same episodes. Let H(i,j) be the journal
average hits when the mixture comes from version i and the decision gate
from version j. Old and new are 0 and 1. Report the two averages of
paired differences

    mixture = ((H(1,0) - H(0,0)) + (H(1,1) - H(0,1))) / 2
    gate    = ((H(0,1) - H(0,0)) + (H(1,1) - H(1,0))) / 2

Check that these sum exactly to the observed change. Also retain the
interaction H(1,1) - H(1,0) - H(0,1) + H(0,0). Neither contribution
identifies the effect of the feedback received by the author. Evaluate
all arms and generations. Report how often the selected pair changed,
which action transitions helped or hurt and how gains and losses were
distributed across journals. In particular, examine G2 to G3 even if
it does not show deterioration here.

## Connect delayed feedback to later outcomes

For every choice with a later development wave, compare the next-wave
feedback on that program choice with its value on calibration journals.
Distinguish a decision to install, a decision to refuse the program and
a decision to restore a displaced program. Distinguish missing feedback
and indeterminate differences from zero mistakes. G4 has no later
development wave. An uninformed author does not receive the numerical
feedback. Opportunities, attribution and sign agreement are descriptive.
No estimate of learning from a particular mistake follows from agreement
or disagreement on these small numbers of correlated decisions.
