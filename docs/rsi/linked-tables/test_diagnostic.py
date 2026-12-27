"""Synthetic rotations and an independent accounting of retrospective losses."""
from copy import deepcopy
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from diagnostic import (case, ceiling, diagnostic, fit, rotate, score,
                        Observation)
from agent.scientist.evidence_lab.offline_replay import Rule


def packet():
    choices = [(0, 0), (0, 1), (1, 0), (1, 1)]
    groups = [[dict(scores=[[a, 1, a], [b, 1, b]]) for a, b in trio]
              for trio in product(choices, repeat=3)]
    return dict(component=[i//2 for i in range(len(groups))], groups=groups)


class Decisions(TestCase):
    def test_encoding_and_ceiling(self):
        data = packet()
        rows = [case(i, g) for i, g in enumerate(data["groups"])]
        self.assertEqual(len(rows), 64)
        bounds = ceiling(rows)
        self.assertEqual(bounds["perfect"], 16)
        self.assertEqual([bounds[x]["cells"] for x in ("legacy","separated","signed")], [10,12,9])
        self.assertFalse(any(bounds[x]["gain"] for x in ("legacy","separated","signed")))
        changed = [Observation("a", (Q(1), Q(0)), Q(-1), Q(1)),
                   Observation("b", (Q(0), Q(-1)), Q(1), Q(-1))]
        bounds = ceiling(changed)
        self.assertEqual(bounds["legacy"]["gain"], 0)
        self.assertEqual(bounds["signed"]["gain"], 1)

    def test_accounting(self):
        cases = [case(i, g) for i, g in enumerate(packet()["groups"])]
        for a, k in product((0, 1), repeat=2):
            v = score(Rule({"entry": a, "keep": k}), cases)
            self.assertEqual([v["gain"], v["forced_gain"]], [0, 0])
            self.assertEqual(v["miss"], 28*(1-a))
            self.assertEqual(v["harm"], 12*a)
            self.assertEqual(v["early_withdrawal"], 16*a*(1-k))
            self.assertEqual(v["late_retention"], 16*a*k)

    def test_rotation(self):
        data = packet()
        rows = tuple(case(i, g) for i, g in enumerate(data["groups"]))
        rotated = rotate(rows)
        self.assertEqual([v.audit for v in rotated], [v.audit for v in rows[1:]+rows[:1]])
        for x, y in zip(rows, rotated):
            self.assertEqual((x.key, x.signals, x.trial), (y.key, y.signals, y.trial))

    def test_separation(self):
        data = packet()
        a = diagnostic(data)
        changed = deepcopy(data)
        for i, fold in enumerate(a["folds"]):
            if fold == 0:
                changed["groups"][i] = data["groups"][-1]
        b = diagnostic(changed)
        for name in a["traces"]:
            self.assertEqual(a["traces"][name][0], b["traces"][name][0])
            for gen in range(4):
                for stage in a["totals"][name]:
                    v = a["totals"][name][stage][gen]
                    self.assertEqual(v["refuse"] + v["retain"] + v["withdraw"], 64)
        for name in ("entry_aligned", "entry_rotated"):
            self.assertEqual(a["totals"][name]["active"], a["totals"][name]["initial_retention"])
        self.assertEqual(a["folds"][::2], a["folds"][1::2])
        self.assertIn(a["strength"]["blocks_with_changed_totals"], range(8))
        self.assertIn(a["strength"]["unchanged_rows"], range(65))
        for matching in a["strength"]["comparisons"].values():
            self.assertTrue(all(0 <= n <= 7 for row in matching.values() for n in row))

    def test_malformed_and_small(self):
        data = packet()
        data["groups"][0][0]["scores"][0][0] = True
        with self.assertRaises(ValueError):
            diagnostic(data)
        data["component"] = [0]*64
        self.assertEqual(diagnostic(data)["status"], "insufficient_components")
        with self.assertRaises(ValueError):
            fit([(case(0, data["groups"][1]),)*2]*6, False, False)
