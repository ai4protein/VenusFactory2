"""Full second implementation versus a simulated trial, with deliberate data corruption."""

from copy import deepcopy
from random import Random
from unittest import TestCase

import crosscheck
import recheck_stack
from contrasts import panel
from decisions import World
from experience import ARMS
from findings import materials, arrange
from readout import surface
from recheck_rank import read4
from retrieval import SCORES, outcomes, panel as ranks
from test_readout import ideas, spec
from trial import Program, Question


def numerical():
    rng = Random(4405)
    features = {}
    keys = {}
    for j in range(11):
        features[j] = []
        labels = []
        for n in (13, 15):
            labels.append(tuple(rng.sample(range(n), 8)))
            features[j].append(
                [
                    [[rng.choice((0, 0, 3000, 1000000)) for c in range(12)] for k in range(n)]
                    for i in range(8)
                ]
            )
        keys[j] = tuple(labels)
    return features, keys, tuple(rng.randint(-876500, 965500) for _ in range(12))


class Independent(TestCase):
    @classmethod
    def setUpClass(cls):
        x, keys, beta = numerical()
        cls.raw = x, keys, beta
        earlier = {j: (a, b[:4] if j >= 8 else b) for j, (a, b) in keys.items()}
        world = World(surface(x, earlier, beta, spec()), spec())
        histories = ideas()
        histories[0]["algorithm"]["approve"] = ["sub", "d", ["mul", 0.2, "s"]]
        histories[1]["algorithm"]["approve"] = ["ifpos", "r", "w", "d"]
        histories[1]["aim"] = "approval"
        histories[1]["lever"] = "approve"
        histories[2]["aim"] = "restore"
        cls.response = world.trajectory(histories)
        cls.offers = {(b, a): histories for a in ARMS for b in range(8)}
        cls.base = world.base()
        cls.actual, _, cls.reference = materials(
            outcomes(x, keys, beta), spec(), cls.base, cls.offers, lambda b, a: cls.response
        )

    def test_alternate(self):
        data = crosscheck.audit(
            *self.raw, self.base, self.offers, lambda b, a: self.response, self.actual, self.reference
        )
        combined = arrange(self.actual, self.base["order"])
        for b, seq in enumerate(combined):
            for key, sums in data["block_sums"].items():
                self.assertEqual(sums[b], sum(panel(t)[key] for t in seq))
        row = dict(
            n=3,
            denominator=3 * 8 * 2304000000,
            contrasts={k: dict(blocks=s, total=sum(s)) for k, s in data["block_sums"].items()},
        )
        crosscheck.reconcile(data, row)
        row["contrasts"]["learn/benefit"]["total"] += 1
        with self.assertRaises(ValueError):
            crosscheck.reconcile(data, row)

    def test_corruption(self):
        for attempt in (1, 2):
            altered = deepcopy(self.response)
            if attempt == 1:
                path = altered["paths"]["active"][0]
                path[0] = [4, 1, "restore", 1, (0, -1, 2)]
            else:
                choices = altered["checkpoints"][0]["approval"]
                choices[0] = (
                    str(1 - int(choices[0][0]) if choices[0][0] in "01" else 0) + choices[0][1:]
                )
            with self.assertRaises(ValueError):
                crosscheck.audit(
                    *self.raw,
                    self.base,
                    self.offers,
                    lambda b, a: altered,
                    self.actual,
                    self.reference,
                )

    def test_rank(self):
        x, keys, beta = self.raw
        for j, papers in x.items():
            rows = papers[1][:4]
            seen = keys[j][1][:4]
            truth = read4(rows, seen, beta)
            compare = ranks(rows, seen, beta)
            for i, name in enumerate(SCORES):
                self.assertEqual(list(map(list, compare[i])), truth[name])

    def test_approval_numerics(self):
        rng = Random(6661)
        for i in range(200):
            n = 2 + i % 2

            def view():
                return tuple(tuple(rng.randrange(1000001) for _ in range(4)) for _ in range(n))

            a, b = view(), view()
            q = Question(6, 1, tuple(range(n)), a, b)
            rows = recheck_stack.signals(a, b)
            self.assertEqual(rows, tuple(q.view(k) for k in range(1, n)))
            form = ["div", ["mul", "r", ["max", "d", ["sub", "b", "f"]]], ["min", "o", ["abs", "s"]]]
            expected = Program(dict(recheck_stack.START, approve=form)).approve(q)
            observed = (0, *(recheck_stack.predict(recheck_stack.expression(form), v) for v in rows))
            self.assertEqual(expected, observed)
