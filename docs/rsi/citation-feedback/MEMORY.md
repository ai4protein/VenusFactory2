# Decision learning and succession

The new [offline module](../../../src/agent/scientist/evidence_lab/paired_memory.py)
works on anonymous numerical comparisons. It has no connection to the
production strategy, tool registry or a running agent. The [unit tests](../../../tests/rsi/test_paired_memory.py)
use synthetic examples. Their purpose is to check information flow and
numerical behaviour. They contain no empirical performance claim.

## What can change

A submitted program contains five arithmetic expressions. It can redefine
which experiences belong together, the credit assigned to a completed
comparison, how strongly an error should update memory, the rule for
deciding on a retrieval method and the rule for accepting a revision of
the program itself. A proposal is data. There is no execution of arbitrary
source code. The vocabulary, upper limits on expression size, two ways of
pooling histories and numerical precision stay fixed. Experiments on this
family cannot demonstrate unrestricted modification of a framework.

## Decision and delayed feedback

A question contains a keeper, a new alternative and optionally a displaced
predecessor. For each, the module takes four origin and four audit utilities
in integer millionths. The caller determines the evidence schedule and must
verify disjoint records when an audit is described as fresh. All comparisons
are alternative minus keeper. The available variables are

| Code | Timing | Meaning |
|---|---|---|
| a | Before choice | Mean difference at origin |
| d | Before choice | Mean difference on the audit |
| s | Before choice | Standard error of four paired audit differences |
| w, f | Before choice | Fractions strictly positive and strictly negative on the audit |
| r | Before choice | One for restoration, zero for installing a new alternative |
| o, q | Before choice | Mean audit gain of the other alternative, zero if missing, and an indicator for its availability |
| b | Before choice | Keeper's mean audit utility |
| m, n | From prior completed units | Average credit and normalized mass for this ordered pair of methods |
| h, k | From prior completed units | Average credit and normalized mass for the same action role and learned bin |
| y | After choice | Observed alternative advantage over keeping |
| z | After choice | Score assigned to the option before outcome release |
| u, v | After choice | Indicator for selection and indicator for maximum later utility including ties |
| j, t | After choice | Regret of the choice and gain over keeping |

The partition expression uses only before-choice evidence. Its clipped
output times four rounds to a bin from -4 through 4. The choice expression
can use prior memory but no after-choice field. Both these preconditions and
the earlier scores are rechecked when a whole wave closes. Each journal
can contribute at most once to a lineage. Duplicate journal-slot pairs in a
wave fail validation. Identifiers are lookup or audit keys, never numeric
inputs to the program.

For each legal alternative, evaluate credit C in [-1,1] and weight W in
[0,1] with the newly available outcome. For each journal and cell average
WC and W separately over applicable comparisons. Add these two quantities
to the accumulated totals V and M for the cell. Return V/M and M/(M+4) to
the next wave, using zeros without support. A repeated identical panel
therefore cannot increase its journal's total influence. Use exact rational
arithmetic after the initial rounding to millionths. Ties are resolved
by keeping, then installing, then restoring.

## Who decides the next revision

The incumbent's approval expression scores a proposed program on
before-choice evidence. An accepted proposal changes both the rule for
learning from delayed errors and the rule that judges the next proposal.
A rollback reinstates the actual previous pair. A failure, repeat or
refusal consumes a turn. No active entry can be reinstalled. A return
to the immediately preceding program is allowed even when a proposal
identical to that predecessor is ineligible for installation. The two
copies must have identical numerical evidence. This comparison is bound
to one path. The caller remains responsible for logging which observations
each step used, proving which releases occurred when, and pricing the
choices on unseen data.
