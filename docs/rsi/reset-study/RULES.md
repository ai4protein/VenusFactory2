# Revising a decision rule from earlier mistakes

[The offline procedure](../../../src/agent/scientist/evidence_lab/revision_rule.py) separates the algorithm that chooses relevant feedback from the decisions it makes after a reset. The caller supplies the algorithm as data. No model-generated Python runs. The module does not install policies, modify model weights or update the website. There is no provider call in this module.

## Running a matched comparison

Each offer has a unique key, a source lineage, a proposal identifier, six ordered journal identifiers and two pairs of signed gains. On release the caller supplies the previously retained rule. Its replay must match the recorded vote. Within a batch, proposals retain their source and journals retain their group and position. An admission rule observes the first pair, A. Only admitted offers enter the continuation rule, which also observes B. A separate result map supplies C after voting. All gains in the Python interface are integer billionths. This synthetic example shows the information boundary. The numbers are arbitrary.

~~~python
from agent.scientist.evidence_lab import matched_votes as mv, revision_rule as rr

prior = rr.Offer("prior", "path1", "v1", tuple("abcdef"), (1, 2), (-3, -2))
initial = rr.fit(rr.CONDITIONAL, None)
earlier = rr.ballots([prior], {"initial": initial})
observed = rr.feedback([prior], earlier, {"prior": (12, 14)}, "initial", expected=initial)

fresh = rr.Offer("fresh", "path2", "v2", tuple("ghijkl"), (2, 1), (-4, -1))
judges = {"unchanged": initial, "revised": rr.fit(rr.CONDITIONAL, observed)}
votes = rr.ballots([fresh], judges)
print(votes[0].votes)
print(mv.release(votes, {"fresh": (4, 2)}))
~~~

The earlier rule withdraws from the first trial. Its positive final outcome is available only in retrospect. On the second trial the unchanged rule withdraws and the revised rule accepts. Both decisions are recorded before the last line supplies the two final observations. The example demonstrates a possible response to feedback, without estimating its frequency or predictive value.

## What can be revised?

The JSON object contains exactly four arithmetic expressions. Each can use the bounded arithmetic and conditional operators of the [earlier interpreter](../../../src/agent/scientist/evidence_lab/salience.py). Tree size is limited to 47 nodes and depth to 10, including leaves. Finite numeric literals must be between −1,000 and 1,000. Inputs longer than 8,000 characters, unknown variables, duplicate keys and nonnumerical expressions are rejected.

* `trial_weight` scores the relevance of each earlier offer using current A and historical A. It can choose a continuous similarity, a threshold or a constant.
* `keep_weight` can additionally compare current B with historical B.
* `trial` uses current A and statistics from the completed history weighted by `trial_weight`.
* `keep` uses current A, current B and the statistics based on `keep_weight`.

The weights are clipped to the unit interval. Each final score rounds to the nearest multiple of 10⁻⁹, with ties to even. A strictly positive score admits or retains. A nonpositive score refuses or withdraws. An observation pair gives a mean and half an absolute difference in Brier basis points. A uses `a,s` and B uses `b,t`. Variables ending in `0` give the corresponding earlier values and appear only in weight expressions. The indicators `same_a` and `same_b` compare signs and agreement of the halves as in the [historical controls](PRECISION.md).

Only score expressions can use the following summaries of earlier cases. Each outcome field is weighted by the relevant stage's weights.

| Field | Definition |
|---|---|
| `observed` | One for a supplied history and zero for a reset without evidence |
| `n`, `ess` | Weight sum and squared weight sum divided by sum of squared weights, with zero for no support |
| `b_sum`, `c_sum` | Sums of trial and terminal gains |
| `trial_sum` | Sum of B plus C for earlier offers with positive A+B, and B alone otherwise |
| `miss_reject`, `miss_withdraw` | Positive C missed by the indicated earlier action |
| `bad_accept` | Magnitude of negative C under earlier acceptance |

Weights are rescaled by their maximum for the effective sample size calculation only, so extremely small positive weights retain their relative support. The caller can withhold the entire history with `None`. An empty tuple is invalid. An observed zero differs from a missing history. Mistake fields use the earlier judge's actual action. The trial summary uses a reference continuation decision to include historical proposals that were never admitted. Such counterfactuals require offline evaluation, including C for rejected proposals. Ordinary logs containing outcomes only on accepted trials cannot support this calculation.

The [integration replay](test_updater_replay.py) compares the two fixed example procedures with all 42 historical point summaries, including positive and negative transfer of terminal losses. The [component tests](../../../tests/rsi/test_revision_rule.py) use synthetic inputs. The tests exercise changes to the decision rule and to its weighting algorithm. No test shows that an agent autonomously found a better procedure. Lineage and journal identifiers must be backed by an independently verified allocation. The API cannot detect falsely assigned identities or unrecorded shared ancestry.
