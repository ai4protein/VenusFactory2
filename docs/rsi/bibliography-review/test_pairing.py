"""Fixed-offer perturbation tests with synthetic histories and reading blocks."""
from collections import Counter
from fractions import Fraction
from random import Random
import sys
from types import SimpleNamespace
from unittest import TestCase, mock

import numpy as np

from agent.scientist.evidence_lab.sequential_review import Comparison, Ledger, Policy
import episodes as e
import learning as l


ARMS = ("linked", "concealed", "reassigned", "fresh")
# No archive, exporter or writer is needed to exercise the numerical analysis.
with mock.patch.dict(sys.modules, audit_tables=SimpleNamespace(), evidence=SimpleNamespace(),
                     writing=SimpleNamespace(ARMS=ARMS, LINES=range(6))):
    import pairing as p


SIMPLE = Policy(((1,), (0, 1), (0, 0, 1)), penalty=(0, 0, 0))
PRICE = 3024000


def units(values, slots):
    return tuple(x*(PRICE//slots) for x in values)


def judged(prior, history, offer):
    ledger = Ledger(prior=prior)
    for i, (a, b, c, d) in enumerate((*history, offer)):
        key = Comparison(f"{i:064x}", "a"*64, "b"*64)
        ledger = ledger.start(key, a).observe(key, "trial", b)
        ledger = ledger.observe(key, "monitor", c).observe(key, "follow_up", d)
    return ledger.completed[-1]


def reassigned(history, boundary, shift):
    return tuple(tuple(history[i if j < boundary else (i+shift) % len(history)][j]
                       for j in range(4)) for i in range(len(history)))


class Pairing(TestCase):
    def test_exact_rotation_and_marginals(self):
        history = tuple(tuple(10*i+j for j in range(4)) for i in range(7))
        for cut in (1, 2, 3):
            for shift in range(7):
                result = p.rotate(history, cut, shift)
                self.assertEqual(result, reassigned(history, cut, shift))
                for section in (slice(cut), slice(cut, None)):
                    self.assertEqual(Counter(x[section] for x in result),
                                     Counter(x[section] for x in history))
                self.assertEqual(p.rotate(result, cut, (-shift) % 7), history)
        self.assertEqual(p.rotate((), 2, 0), ())

    def test_six_directed_cost_effects(self):
        # A threshold of zero is correct under historical matching. Reversing
        # the suffix makes refusing both signs optimal at this boundary.
        for cut in (1, 2, 3):
            fixed = [1]*(cut-1)
            tail = [0]*(3-cut)
            history = tuple(units(fixed+[v, v]+tail, 25) for v in (1, -1))
            for gain in (-2, 2):
                offer = units(fixed+[1, gain]+tail, 25)
                result = p.probe(SIMPLE, history, offer, 25, cut)
                costs = [0.0]*6
                costs[2*(cut-1)+int(gain < 0)] = float(gain)
                self.assertEqual(result, dict(eligible=True, altered=True, rematched=True, cuts=True,
                                 actions=True, payoffs=True, realized=cut-1+gain,
                                 gain=float(gain), offsets=1, costs=costs))

    def test_no_opportunity_and_repetition(self):
        a, b = (units((i, i, 0, 0), 5) for i in (1, -1))
        for history in ((), (a,), (a, a), (a,)*7):
            result = p.probe(SIMPLE, history, a, 5, 1)
            self.assertEqual(result, dict(eligible=len(history) >= 2, altered=False, rematched=False,
                             cuts=False, actions=False, payoffs=False, realized=1,
                             gain=0.0, offsets=max(len(history)-1, 0), costs=[0.0]*6))
        # Offset two is unchanged, but still carries one third of the weight.
        result = p.probe(SIMPLE, (a, b, a, b), a, 5, 1)
        self.assertEqual(result["offsets"], 3)
        self.assertEqual(result["gain"], 2/3)
        self.assertEqual(result["costs"], [2/3]+[0.0]*5)

    def test_threshold_action_and_return_are_separate(self):
        history = tuple(units((i, i, 0, 0), 5) for i in (1, -1))
        for first, second, changed in ((-1, 1, False), (1, 0, True)):
            result = p.probe(SIMPLE, history, units((first, second, 0, 0), 5), 5, 1)
            self.assertTrue(result["cuts"])
            self.assertIs(result["actions"], changed)
            self.assertFalse(result["payoffs"])
            self.assertEqual(result["gain"], 0)
        # Only the order changes when both preserved prefixes are identical.
        equal = (units((1, 1, 0, 0), 5), units((1, -1, 0, 0), 5))
        result = p.probe(SIMPLE, equal, equal[0], 5, 1)
        self.assertTrue(result["altered"])
        self.assertFalse(result["rematched"])
        self.assertFalse(result["cuts"])

    def test_against_ledger_with_mixed_old_resolutions(self):
        rng = Random(71442)
        for prior in (Policy(), SIMPLE, Policy(((-3,), (1, -2), (0, 3, 2)),
                                               cuts=(300, -20, 200), penalty=(1, 0, 2))):
            for n in range(2, 8):
                history = tuple(units([rng.randint(-4, 4) for _ in range(4)], slots)
                                for slots in (80, 60, 100, 180, 200, 120, 160)[:n])
                offer = units([rng.randint(-3, 3) for _ in range(4)], 20)
                actual = judged(prior, history, offer)
                for cut in range(1, 4):
                    variants = [reassigned(history, cut, i) for i in range(1, n)]
                    others = [judged(prior, old, offer) for old in variants]
                    result = p.probe(prior, history, offer, 20, cut)
                    self.assertIs(result["eligible"], True)
                    self.assertIs(result["altered"], any(h != history for h in variants))
                    for key, read in (("cuts", lambda r: r.review.policy.cuts),
                                      ("actions", lambda r: r.review.action),
                                      ("payoffs", lambda r: r.realized)):
                        self.assertIs(result[key], any(read(actual) != read(r) for r in others))
                    self.assertEqual(result["offsets"], n-1)
                    self.assertIs(type(result["realized"]), int)
                    self.assertEqual(result["realized"]*(PRICE//20), actual.realized)
                    divisor = (n-1)*(PRICE//20)
                    gain = Fraction(sum(actual.realized-r.realized for r in others), divisor)
                    costs = [Fraction(sum(r.losses[k]-actual.losses[k] for r in others), divisor)
                             for k in e.LOSSES]
                    self.assertEqual(gain, sum(costs))
                    self.assertIs(type(result["gain"]), float)
                    self.assertEqual(result["gain"], float(gain))
                    self.assertEqual(result["costs"], list(map(float, costs)))

    def test_invalid_inputs(self):
        row = units((1, -1, 0, 0), 5)
        for args in (((), 1, 1), ((row,), 1, 1), ((row,), 0, 0), ((row,), 4, 0),
                     ((row,), True, 0), ((row,), 2, -1), ((row,), 2, False),
                     ([row], 2, 0), ((list(row),), 2, 0), ((row[:-1],), 1, 0),
                     (((True, 1, 0, 0),), 1, 0)):
            with self.assertRaises(ValueError):
                p.rotate(*args)
        for offer, budget in ((row, 11), (row, 0), (row, True), (row, 5.0),
                              ((1, 0, 0, 0), 5), ((2*PRICE, 0, 0, 0), 5),
                              ((True, 0, 0, 0), 5), (row[:-1], 5)):
            with self.assertRaises(ValueError):
                p.probe(SIMPLE, (), offer, budget, 2)


def panel(parent, proposed, signs, width):
    blocks = []
    for sign in signs:
        for j in range(4):
            solo = [0]*12
            solo[parent] = 1
            solo[proposed] = 1+sign if j == 1 else 1
            x = np.zeros((10, 12), dtype=np.int16)
            for k, correct in enumerate(solo):
                x[:correct, k] = 1000
                x[5:10-correct, k] = 1000
            blocks.append([e.Query(x, np.arange(10) < 5, 0, tuple(solo))]*width)
    return blocks


class Aggregation(TestCase):
    def test_shared_start_gaps_and_scheduled_denominators(self):
        first = dict(l.START, base=[0, 100]+[0]*10, review=[[1], [0, 1], [0, 0, 1]],
                     penalty=[0]*3)
        other = dict(l.START, base=[0, 0, 100]+[0]*9)
        plans = [(first, panel(0, 1, (1, 1, 0, 0), 2)),
                 (other, panel(1, 2, (-1, -1, 0, 0), 1)),
                 (other, panel(1, 2, (1, 1, 0, 0), 1))]
        states = e.new_states(ARMS)
        records = []
        for g, (tree, groups) in enumerate(plans, 1):
            submitted = {a: [tree]*6 for a in ARMS}
            if g == 2:
                submitted["fresh"][1] = None
            states, rows, paths = e.step(states, submitted, g, panel=groups)
            records.append(dict(generation=g, panel=str(2010+2*g), paths=paths, decisions=rows,
                                blocks=[dict(questions=len(b)) for b in groups]))
        results = p.run(records)
        summary = {(s["g"], s["arm"], s["level"], s["boundary"]): s
                   for s in p.summaries(results)}
        self.assertEqual({r["arm"] for r in results if r["g"] == 1}, {"shared"})
        self.assertEqual(summary[1, "shared", "upper", 1]["slots"], 6*4*40)
        self.assertEqual(summary[1, "shared", "lower", 1]["offered"], 6*4)
        self.assertEqual(summary[2, "fresh", "upper", 1]["offered"], 5)
        self.assertEqual(summary[2, "fresh", "lower", 1]["offered"], 5*4)
        self.assertEqual(summary[3, "fresh", "upper", 1]["eligible"], 5)
        for arm in ARMS[:-1]:
            item = summary[3, arm, "upper", 1]
            self.assertEqual(item["slots"], 6*4*20)
            self.assertEqual((item["positive"], item["neutral"], item["negative"]), (6, 0, 0))
            self.assertEqual((item["gain"], item["missed_trial"], item["per100"]), (6, 6, 1.25))
        for result in results:
            if result["level"] == "lower":
                self.assertEqual(result["offsets"], max(result["episode"]-2, 0))
