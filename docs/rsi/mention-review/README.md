# Reviewing repeated names in an abstract

**[Study status](stop.json)** · The [source experiment](https://github.com/ai4protein/VenusFactory2/blob/8d3d2e7339c93c718eca61ef0be35a6e19571885/docs/rsi/revision-transfer/interruption.json)
stopped before its first model turn. No five-generation history was
available for independent replay. We did not acquire the two article
archives, transfer any rules, request further drafts or score any
articles for this study. The numerical examples below use invented
records. They cannot answer the transfer question.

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

The [collector](acquire.py) was designed to require an admission record from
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

## A control with no difference between histories

With NumPy installed, run these commands from the repository root.

```sh
python -I -B -X utf8 docs/rsi/mention-review/check_inference.py
python -I -B -X utf8 docs/rsi/mention-review/check_transfer.py
```

The [numerical checks](check_inference.py) compare the weighted bootstrap
with direct indexing, including the joint bands and decisions at the
specified margins. The [negative control](check_transfer.py) gives
matched and latest-only histories identical rules at every checkpoint.
It constructs 120 fitting records and two groups of 50 and 120 test
records. Five expressions are missing, one at the shared start and four
in a third history. Both readers must agree on 26,010 decisions before
scoring. In all 50,000 paired draws the difference between the two
identical histories must remain zero. Any claim of an advantage over
all controls or of acceleration fails this check.

These exercises use generated records and hand-written expressions.
They require no API key, corpus download or model call. The control
tests projection, scoring and inference. It does not recreate a writer's
response or the historical exclusion procedure.

## Planned order of analysis

1. Check the [source delivery records](policies.py) and the identity
   and eligibility records for both corpora. A prediction run needs
   the complete source replay even if the source study finds no gain.
2. The [forecast script](mention_forecast.py) reads the fitting set,
   support flags and covariates. A second invocation with the first
   forecast digest checks every prediction using a separate evaluator.
   Keep the forecast and verification records in separate files.
3. After both passes agree, the [scoring script](mention_scores.py)
   can recover the final flag. It accounts for the cost of each
   action and compares the first and third checkpoints with the last.
   The [analysis script](mention_inference.py) computes intervals
   separately for the two corpora. A shared set of block draws keeps
   their dependence on the same writing histories intact.

Recalculating the intervals needs the paired decisions by article and
writing block. Means by generation alone cannot recover them.
