"""Use invented documents to challenge the two review implementations."""
from __future__ import annotations

from dataclasses import replace
from itertools import product
from fractions import Fraction
import unittest

from acquire import encoded
from test_records import corpus, synthetic
import mention_split as split
import records
import policies as m

p, q, routing = m.p, m.q, m.routing


def slots(missing=(), **changes):
    items = []
    for g in routing.ROUNDS:
        for batch in routing.groups(g):
            for label in batch:
                spec = dict(p.START, **changes)
                if "update" not in changes:
                    spec["update"] = f"{40*g}m {35-g}y 17ye"
                if "restore" not in changes:
                    spec["restore"] = f"{11*g}g 3 {g}m"
                if "probe" not in changes:
                    spec["probe"] = f"{3*g}t 2x -3vw 4h 1d 5u 2z 1i 2r 3c"
                rule = None if label in missing else p.Rule.parse(spec).export()
                items.append(dict(case=label, rule=rule, status="valid" if rule else "invalid_expression"))
    return items


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        items = corpus()
        query, _ = records.queries(items)
        plan, fitting, trials, _ = split.plan(items, query, {})
        assert plan["admitted"]
        cls.model = m.reference(fitting)
        cls.row = next(iter(trials["med"].values()))
        cls.left, cls.right = m.histories(slots())

    def test_entire_trace_independent(self):
        for i in range(4):
            row = dict(self.row, y=[(i+1) % 2, i//2, 0, 1])
            one = m.project(i, self.model, row, self.left)
            two = m.project(i, self.model, row, self.right, alternate=True)
            self.assertEqual(encoded(one), encoded(two))
            self.assertEqual(len(one["decisions"]), 153)
            self.assertEqual(len(one["reference"]), 9)
            self.assertEqual(one["reference"]["spelling"], 990)
            self.assertEqual(len(one["comparisons"]), 4)
            for key, view in one["decisions"].items():
                _, arm, gen = routing.decode(key)
                self.assertEqual(len(view), 7 if gen == 1 or (arm == "matched" and gen == 5) else 4)
                for token, forecast in view[-3:]:
                    self.assertEqual(forecast, one["options"][token])

    def test_zero_correction_is_identity(self):
        ref = m.trial(3, self.model, self.row)
        base = ref.cases[-1].base
        first, second = m.histories(slots(probe="0"))
        for side, alternate in ((first, False), (second, True)):
            response = m.replay(3, ref, side, alternate=alternate)
            for points, choices in response.values():
                self.assertTrue(all(x == [base, base, [base]*(2**i)]
                                    for i, x in zip(range(1, 5) if len(points) == 4 else (4,),
                                                    points, strict=True)))
                self.assertEqual(set(choices), {"J", "H", "M"})

    def test_an_unused_expression_cannot_change_any_decision(self):
        different, _ = m.histories(slots(rank="-899bb 777c", select="-100ee -100jj"))
        self.assertEqual(m.project(2, self.model, self.row, self.left),
                         m.project(2, self.model, self.row, different))

    def test_missing_rules_are_never_removed(self):
        bad = {"alert36-04-shared-1", "alert36-04-displaced-2", "alert36-03-matched-3"}
        a, b = m.histories(slots(bad))
        self.assertEqual(a["alert36-03-matched-3"], a["alert36-03-matched-2"])
        for key in sorted(bad):
            self.assertEqual(a[key][0].export(), b[key][0])
        for key in ("alert36-04-shared-1", "alert36-04-displaced-2"):
            self.assertEqual(a[key][0].export(), m.alg.ZERO)
            self.assertEqual(b[key][0], b[key][1])
        self.assertEqual(encoded(m.project(0, self.model, self.row, a)),
                         encoded(m.project(0, self.model, self.row, b, alternate=True)))
        with self.assertRaises(ValueError):
            m.histories(slots(bad)[1:])
        with self.assertRaises(ValueError):
            m.histories(list(reversed(slots())))

    def test_exact_weights_and_original_forecaster(self):
        ep = m.trial(0, self.model, self.row)
        active = self.left["alert36-02-matched-5"][0]
        # A zero feature in position l suppresses the source-specific rank.
        neutral = replace(active, rank=p.Polynomial.parse("rank", "1l"))
        empty = tuple(replace(x, features=(0,)*8) for x in ep.cases)
        for n in range(1, 5):
            true, blind, choices = m.writer_view(ep, active.probe, n)
            other = m.alternate_view(ep, active.export(), n)
            self.assertEqual([true, blind, choices], other)
            weighted = Fraction(0)
            for i, marks in enumerate(product((0, 1), repeat=n)):
                probability = Fraction(1)
                for case, value in zip(ep.cases[:n], marks, strict=True):
                    probability *= Fraction(case.grouped if value else 1000-case.grouped, 1000)
                prefix = tuple(zip(empty[:n], marks, strict=True))
                self.assertEqual(choices[i], q.forecast(neutral, prefix, empty[-1]))
                weighted += probability*choices[i]
                if marks == ep.known[:n]:
                    self.assertEqual(choices[i], true)
            self.assertEqual(blind, int(weighted+Fraction(1, 2)))

    def test_wrong_role_inputs_rejected(self):
        for row in (dict(self.row, split="train"), dict(self.row, y=[1, 0, 0, 0, 1]), dict(self.row, target=1),
                    dict(self.row, x=[*self.row["x"][:4], [1]*9])):
            with self.assertRaises(ValueError):
                m.trial(0, self.model, row)
        d = synthetic("921", "test", 7, False)
        spans, _ = records.retained(d)
        six = [*spans[:5], spans[-1]]
        x = dict(split.episode(six, d.order, False)[0], split="test")
        self.assertEqual(m.fixed(0, m.trial(0, self.model, x))[0]["spelling"], 10)


if __name__ == "__main__":
    unittest.main()
