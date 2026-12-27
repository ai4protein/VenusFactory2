# Editing the rule that learns from mistakes

The [offline gate revision](../../../src/agent/scientist/evidence_lab/gate_revision.py) lets a writer supply a method for fitting three cutoffs from historical errors. The [original five panels](DEVELOPMENT.md) used the original fixed calibration algorithm throughout. The new expression language was implemented during G5 and is not part of that protocol or its evidence.

## Interface

Each value in a completed comparison is an integer hit difference on ten reading slots. Do not feed the scaled values from another experiment directly into this interface. A caller must verify matching, case order, phase separation, paired measurements after rejection and consistent denominators. The learner takes an immutable tuple of up to 64 distinct completed results. Its initial policy when history is empty is always the library default. A nonempty history is transformed into three integer thresholds. The initial evidence alone determines whether to try the proposed method. Add trial evidence before deciding to install it. Add monitoring evidence before deciding to keep the installation. Advance only when the corresponding cumulative difference exceeds the cutoff. Follow-up is held until all votes are frozen.

Use a separate review object with learning disabled to exercise each fitted rule. Add the result to the appropriate history only after all four observations are available. The following example uses invented values.

```python
from agent.scientist.evidence_lab.gate_revision import Revision
from agent.scientist.evidence_lab.sequential_review import Comparison, Ledger

def observe(key, policy, a, b, c, d):
    book = Ledger(prior=policy, learn=False).start(key, a)
    for stage, value in zip(("trial", "monitor", "follow_up"), (b, c, d)):
        book = book.observe(key, stage, value)
    return book.completed[0]

program = Revision.from_json('[["sub","harm","miss"],0,0]')
first = Comparison("1"*64, "2"*64, "3"*64)
past = observe(first, program.fit(()), 0, 1, 1, 1)
assert past.review.action == "refuse" and past.losses["missed_trial"] == 3
changed = program.fit((past,))
assert changed.cuts == (-3, 0, 0)
second = Comparison("4"*64, "2"*64, "3"*64)
later = observe(second, changed, 0, -1, 0, 0)
assert later.review.action == "withdraw" and later.realized == -1
```

This example shows both the missed opportunity and a cost of reacting to it. Learning a different cutoff is insufficient evidence of improved future judgment.

## Expression language

Send one JSON array of three trees in trial, installation and retention order. A node is an integer, a named statistic or an array beginning with an operator. Each tree contains at most 63 nodes in eight levels. The whole text is limited to 8,000 characters. No evaluation of Python source, file lookup, service call or system change occurs. Integer constants, statistics and operation outputs are bounded to the range from -100 to 100. The operations are abs, neg, add, sub, mul, div, min, max and pos. Division truncates toward zero and yields zero for a zero divisor. The expression ["pos",x,y,z] yields y when x is positive and z otherwise.

At stage j, let X be the cumulative observed hit difference up to the vote and V the advantage of advancing under optimal future choices. The next three advantages in order are b+max(0,c+max(0,d)), c+max(0,d) and d. The action and reached error costs are those of the policy actually recorded on each earlier comparison.

| Statistic | Definition |
|---|---|
| n, seen | Number of completed offers and number that reached this vote |
| miss, harm | Total value missed by declining a useful action and total loss from advancing a harmful action, over reached votes |
| misses, harms | Counts of those nonzero costs |
| up, down | Sums of positive V and of the magnitudes of negative V, including observed shadow outcomes |
| avg, signal | Truncated means of V and X over all complete offers |
| cross | Sum of sign(X) times V over complete offers, with sign(0) equal to zero |
| fit | Cutoff produced by the existing default calibration on the same history |

At the last vote miss is the cost of an unnecessary rollback and harm is the cost of omitting a useful rollback. A comparison against the calibrated default is essential because a submitted expression can simply request fit. Repeated rows from one question do not create independent evidence. Test generalization with new paired offers.

Run `python -B -W error -m unittest discover -s tests/rsi -p test_gate_revision.py` with the [documented environment](README.md).
