# Learning when to keep a revision

[Results](results.md) · [Scope of the claims](INTERPRETATION.md) · [Reproduction and checks](VALIDATION.md)

A trial of a new ranking procedure earns the credit it achieves while being tested. If a supervisor withdraws the procedure, its predecessor returns for the final period. A mistaken refusal can miss both gains. A mistaken acceptance can lose credit during both periods. The learning problem is to change the rule for making those choices.

## What evolves

An offline Scientist process requests a numerical program from a local Codex client. A program has six weights for entry and seven for continued use. Observations include the historical difference between the proposed and current procedure, two initial comparisons and, for continuation, two trial comparisons. The model supplies the coefficients and a hypothesis about their consequences. Its written explanation receives no score.

The same executable rule judges two kinds of proposal. It first evaluates changes to a literature ranking procedure. It then judges a proposed replacement for itself, observing how that change affects a collection of ranking decisions. Only the incumbent can authorize replacement. The rule in force generates the next error table. A changed table can lead to a different descendant. The model weights, request template and allowed arithmetic stay fixed.

## What the comparisons identify

| Comparison | Shared inputs | Question |
|---|---|---|
| Accurate versus reassigned feedback carried forward | Initial rule and sequence of development comparisons | Does preserving the link between contexts and terminal results produce better descendants? |
| Two submissions to the same parent | Current rule, previous actions, error totals by action and development observations up to the end of trial | Does the link help the very next proposal before selection? |
| Different judges assessing the same proposed revisions | Offered revision, target rule, first six development packets and transfer opportunities | Does a later judge choose the better revision more often or obtain more credit? |
| Without withdrawal | Same admissions and trial results | How much does withdrawal contribute over continuing every trial? |

The control reassigns outcomes within a packet and action. It preserves the number of terminal errors within each action. Changes in the displayed means, expected benefit of trying a refused option and contextual attribution remain possible. These are jointly manipulated. Sampling variation between nonidentical requests is another source of differences.

Twelve paths each supply five checkpoints. Each comparison uses the full denominator of assigned opportunities. Paths share an archive of earlier submissions. Reusing a prompt does not create a second independent draw. The four transfer panels use earlier literature records. Two concern recovery of cited papers and two concern recovery of publication categories. These are proxies for literature search, with no assessment of scientific conclusions or subsequent experiments.

## Inspect or reproduce

From a clean checkout with Python and NumPy, run this one offline command from the repository root.

~~~sh
python -B -m scripts.evidence_lab.reproduce_sibling
~~~

It rebuilds the earlier offers, checks the correspondence of the [requests](calls/) with the [decision ledger](ledger.json) and reproduces the comparisons. It requires no API key and leaves the evidence intact. Matching the recorded outputs is distinct from regenerating stochastic model responses.

| Question | Files |
|---|---|
| Which choices were set in advance? | [Study plan](PROTOCOL.md), [acquisition lock](plan.json), [transfer calculation](ASSESSMENT.md), [analysis lock](analysis.json), [common-target test](TARGETS.md), [supplementary lock](targets_plan.json) |
| Which parent, request and feedback reached each path? | [Lineage and responses](ledger.json), [prompt reconstruction](binding.json), [receipt digests](sealed.json), [development effects](inheritance.json) |
| Where are the individual signed contrasts? | [2021](2021.json), [2020](2020.json), [UPCLASS](topics.json), [GO codes](codes.json) |
| Which comparisons passed? | [Intervals, usage and criteria](summary.json), [result digests](assessment.json) |
| Where are the choices on common proposals and the changes between generations? | [Common judgments](targets.json), [action transitions](transitions.json), [revision effects](edits.json) |
| Which earlier approaches provided the comparisons? | [Lineage study](../lineage-study/README.md), [direction diagnostic](../decision-signal/README.md), [simple fitting controls](../editor-support/README.md) |

The transfer calculations are conditional on the earlier numerical panels, fixed ranking proposals and observed development groups. Further testing on new independent review questions remains necessary.
