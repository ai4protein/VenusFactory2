# Reviewing repeated names in an abstract

A curator reaches a sixth marked name in a paper. Does it refer to
an identifier already indexed in the same paper? A repeated string
can be a useful clue. The same identifier can also have more than
one spelling.

This protocol tests whether a correction rule and a review policy
written to [forecast preprint revisions](../revision-transfer/README.md)
can help with that decision. The starting forecast is common to all
drafts. The reviewer sees four earlier observations in the same article
and may advise keeping a forecast, installing an alternative or returning
to an earlier choice. The receiving task cannot alter a draft.

| Question | Protocol |
| --- | --- |
| Which named mentions qualify? | [Corpora, annotation rules and exclusions](SAMPLE.md) |
| How can a rule transfer to a new prediction problem? | [Common forecasts and decision criteria](ANALYSIS.md) |
| Which histories produced the rules? | [Writing protocol](../revision-alerts/WRITING.md) and [source calendar](../revision-transfer/SAMPLING.md) |
| Can a change after the third draft establish faster learning? | [Early and late gains](../revision-transfer/PACE.md) |

The two annotation schemes differ in which concepts they identify.
The experiment assumes known mention boundaries and evaluates
agreement with database assignments. It provides no test of laboratory
outcomes or protein function. All choices remain offline.

## Offline checks

From the repository root with Python 3.11 or later, run

```sh
python -I -B -S -X utf8 tests/rsi/test_mention_review.py
```

The [test entry point](../../../tests/rsi/test_mention_review.py)
creates a temporary directory, passes no model configuration to the child
interpreter and blocks network requests. It uses invented articles and
expressions, including invalid drafts. It exercises interruption and
retry handling, exclusion by identity, the stopping rules and the
separation of the final answer. The two readers must agree on every
counterfactual probability, choice and credit value, including when
unused parts of a transferred draft change.

The [collector](acquire.py) requires a separate admission record from
the writing study and explicit network opt-in. In the
[identity check](mention_intake.py), the full index of both sources is
projected before interpreting any label. A separate reader must supply
the [intersections](linkage.py) with every previous inventory. Some
inventories depend on private copies of historical responses. An empty
set of invented matches is only suitable for testing. Recomputing an
empirical exclusion decision requires those archives.

The [split](mention_split.py) and [second calculation](review_inputs.py)
share the parsers and independently compute the features and support
flags. The [strategy reader](policies.py) follows the source study's
independent replay back through the five delivery records to the original
writing budget. Passing these checks does not establish transfer.
