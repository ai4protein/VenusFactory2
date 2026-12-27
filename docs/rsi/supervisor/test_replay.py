"""Tests for the frozen cohort, cost signs and sequential information barrier."""
from copy import deepcopy
from fractions import Fraction as Q
from itertools import product
import json
import unittest

from check import verify
from learning import State
from replay import HERE, replay, score


class Accounting(unittest.TestCase):
    def test_every_outcome_and_decision(self):
        for b,c in product(map(Q, (-2,-1,0,1,2)), repeat=2):
            pay = {"R": Q(), "W": b/2, "A": (b+c)/2}
            for action, forced in (("R", True), ("R", False), ("A", True), ("W", False)):
                result = score(action, forced, b, c)
                self.assertEqual(Q(result["value"]), pay[action])
                self.assertEqual(sum(map(Q, result["costs"].values())), max(pay.values())-pay[action])
                self.assertEqual(result["missed_profitable"],
                                 action == "R" and pay["A" if forced else "W"] > 0)

    def test_state_identity_and_order(self):
        zero = (Q(),)*4
        signals = ((Q(1), Q(2)),)*4
        s = State("entry")
        for _ in range(2):
            s = s.begin(signals).trial(zero).finish(zero)
        with self.assertRaises(ValueError):
            State("joint", s.history)
        with self.assertRaises(ValueError):
            State("entry", s.history[::-1])

    def test_evidence_only_after_completed_round(self):
        for policy in ("entry","continuation","joint","last","rotated"):
            s = State(policy)
            early = ((Q(1),Q(1)),)*4
            trial = s.begin(early).trial((Q(1),)*4)
            a = trial.finish((Q(-20),)*4)
            b = trial.finish((Q(20),)*4)
            self.assertEqual(trial.actions, ("A",)*4)
            self.assertEqual(s.history, ())
            self.assertNotEqual(a.begin(early).trial((Q(1),)*4).actions,
                                b.begin(early).trial((Q(1),)*4).actions)


class Archived(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = replay()

    def test_saved_and_independent(self):
        r = self.data
        self.assertEqual(r, json.loads((HERE/"results.json").read_bytes()))
        self.assertEqual((r["slots"], len(r["failures"])), (52, 7))
        verified = verify(r)
        for name, arm in r["arms"].items():
            self.assertEqual(set(arm), set(r["comparisons"][name]["joint_minus"])|{"joint"})
            self.assertEqual(sum(g["rotated"] for g in arm["rotated"]["generations"][:-1]),
                             verified[name]["rotated_c_changed_before_G5"])
            for key, policy in arm.items():
                values = [Q(row["value"]) for row in policy["rows"][4:]]
                later = policy["later"]
                self.assertEqual(Q(later["mean"]), sum(values)/16)
                self.assertEqual(later["delivered"]+later["counts"].get("failed",0),16)
                if key == "joint":
                    continue
                change = r["comparisons"][name]["joint_minus"][key]
                gain = Q(arm["joint"]["later"]["mean"])-Q(later["mean"])
                self.assertEqual(gain, Q(change["later"]))
                self.assertEqual(gain, sum(map(Q,change["generation"][1:]))/4)
                self.assertEqual(gain, sum(map(Q,change["path_means"]))/4)

    def test_independent_reader_rejects_tampering(self):
        for field, value in (("path", 1), ("value", "1/3"), ("forced", 1), ("action", None)):
            bad = deepcopy(self.data)
            bad["arms"]["inherit"]["joint"]["rows"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(bad)
