"""Synthetic, disjoint calibration and assessment groups for inherited rules."""
from collections import Counter
from copy import deepcopy
from itertools import permutations
import json
from unittest.mock import patch
import unittest

from scripts.evidence_lab import inheritance_transfer as transfer


START = dict(gate=0, carry=50, cuts=[0]*9)
ALL = dict(gate=-10001, carry=50, cuts=[-10001]*9)
PROGRAM = dict(seed=START, axis=[-2000, 0]+[0]*9, window=4)
POS = (-1000, 2000, 2000)
NEG = (-1000, -1000, -1000)


def row(i, values):
    return dict(topic=i, reviews=[[[5000]+[5000+x]*15 for x in values*3] for _ in range(6)])


def synthetic():
    rows = [row(i, POS if i % 2 else NEG) for i in range(1, 61)]
    histories, donors = {}, {}
    for c in range(1, 7):
        for a in ("active", "frozen", "state", "empirical"):
            # Historical weights need not match the outcome of recalibration.
            histories[f"{c}-{a}"] = [dict(retained=PROGRAM if a == "active" else None,
                                          after=ALL if g == 5 else START)
                                      for g in range(1, 6)]
        for a in ("record", "shuffled", "state", "empirical"):
            path = []
            for g in range(1, 6):
                name = None if a == "empirical" else f"g{g}-c{c}-"+("shared" if g == 1 else a)
                candidate = ALL if name == "g1-c1-shared" or name is None else START
                failed = name == "g3-c6-shuffled"
                path.append(dict(before=START, after=START, slot=name,
                                 proposal=None if failed else candidate,
                                 error="timeout" if failed else None))
            donors[f"{c}-{a}"] = path
    return histories, donors, rows


class InheritanceTransfer(unittest.TestCase):
    def test_adaptation_can_harm_and_all_donor_chains_are_used(self):
        histories, donors, rows = synthetic()
        original = deepcopy((histories, donors, rows))
        out = transfer.analyse(histories, donors, rows)
        self.assertEqual(original, (histories, donors, rows))
        self.assertEqual(out, json.loads(json.dumps(out, allow_nan=False)))
        self.assertEqual(set(out), {"primary", "direct", "unadapted", "adaptation"})
        for table in out.values():
            self.assertEqual(len(table), 30)
            for path in table.values():
                self.assertEqual(len(path), 6)
                self.assertEqual([len(vector) for vector in path], [30]*6)
        for c in range(1, 7):
            name = f"{c}-active"
            # G0 rejects x=-1000, missing two gains in one third of the
            # positive group's orders. Its direct losses are 10 and 0 pp.
            self.assertEqual(out["direct"][name][0], [5.]*30)
            # Calibrating on POS instead selects gate=-2000. It incurs 5 pp
            # trial harm on NEG. The reverse calibration selects G0, losing
            # 10 pp on POS. Fitting on the test group would reverse the sign.
            self.assertEqual(out["direct"][name][1:], [[7.5]*30]*5)
            self.assertEqual(out["adaptation"][name][1:], [[-2.5]*30]*5)
            # Exactly one shared offer on donor chain 1 changes the rule.
            # It loses 1000 bp on NEG. The judge there tries, then withdraws.
            # It must be counted once even for evaluated chain 1. Failures
            # and repeated no-change proposals remain in the denominator.
            self.assertEqual(out["primary"][name][1:], [[2.5/78]*30]*5)
            self.assertEqual(out["primary"][name][0], [0]*30)
            self.assertEqual(out["unadapted"][name][:5], [[5]*30]*5)
            self.assertEqual(out["unadapted"][name][5], [20/3]*30)
            self.assertEqual(out["unadapted"][f"{c}-empirical"][5], [20/3]*30)
            for a in ("frozen", "state", "zero"):
                self.assertEqual(out["direct"][f"{c}-{a}"], [[5]*30]*6)
                self.assertEqual(out["adaptation"][f"{c}-{a}"], [[0]*30]*6)
            self.assertEqual(out["unadapted"][f"{c}-zero"], [[5]*30]*6)

    def test_first_pair_directions_training_counts_and_empirical_fit(self):
        h, d, rows = synthetic()
        pos = Counter({k: n*6*3*15 for k, n in Counter(permutations(POS)).items()})
        neg = Counter({NEG: 1620})
        self.assertEqual(transfer._training(rows[0]["reviews"]), pos)
        self.assertEqual(transfer._training(rows[1]["reviews"]), neg)
        fit = transfer.policy.empirical
        propose = transfer.policy.propose
        with patch.object(transfer.policy, "empirical", wraps=fit) as empirical, \
                patch.object(transfer.policy, "propose", wraps=propose) as search:
            out = transfer.analyse(h, d, rows)
        for function in (empirical, search):
            # A repeated generator is calibrated once per direction.
            self.assertEqual(function.call_count, 60)
            for i, call in enumerate(function.call_args_list):
                self.assertEqual(call.args[-1], [pos if i % 2 == 0 else neg])
        expected = float((transfer.policy.cost(fit([pos]), neg)
                          + transfer.policy.cost(fit([neg]), pos))/200)
        self.assertEqual(out["direct"]["3-empirical"], [[expected]*30]*6)
        for value in out["adaptation"]["3-empirical"][0]:
            self.assertAlmostEqual(value, 5-expected)

    def test_pair_order_and_unused_last_group(self):
        h, d, rows = synthetic()
        rows[2] = row(3, NEG)
        rows.append(row(61, (1000, 1000, 1000)))
        answer = transfer.analyse(h, d, rows)
        self.assertEqual(answer["direct"]["1-active"][1][:3], [7.5, 0, 7.5])
        rows.pop()
        for i in range(0, len(rows), 2):
            a, b = rows[i:i+2]
            a["reviews"], b["reviews"] = b["reviews"], a["reviews"]
        self.assertEqual(transfer.analyse(h, d, rows), answer)

    def test_adaptation_uses_the_generator_seed_not_g0_or_after(self):
        h, d, rows = synthetic()
        h["2-state"][1]["retained"] = dict(seed=ALL, axis=[0, 1]+[0]*9, window=1)
        out = transfer.analyse(h, d, rows)
        self.assertEqual(out["direct"]["2-state"][2], [20/3]*30)
        self.assertEqual(out["adaptation"]["2-state"][2], [0]*30)
        self.assertEqual(out["unadapted"]["2-state"][2], [5]*30)
        self.assertEqual(out["direct"]["2-state"][3], [5]*30)

    def test_reject_incomplete_malformed_or_unpaired_inputs(self):
        h, d, rows = synthetic()
        with self.assertRaisesRegex(ValueError, "30 complete"):
            transfer.analyse(h, d, rows[:-1])
        with self.assertRaises(ValueError):
            transfer.analyse(h, d, rows[::-1])
        for invalid in (dict(PROGRAM, window=5), dict(PROGRAM, axis=[0]*11),
                        dict(PROGRAM, axis=[0, 101]+[0]*9), dict(PROGRAM, seed=dict(START, carry=True))):
            bad = deepcopy(h)
            bad["2-state"][0]["retained"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                transfer.analyse(bad, d, rows)
        bad = deepcopy(h)
        bad["6-empirical"][4]["retained"] = PROGRAM
        with self.assertRaises(ValueError):
            transfer.analyse(bad, d, rows)
        bad = deepcopy(d)
        bad["1-state"][0]["proposal"] = START
        with self.assertRaises(ValueError):
            transfer.analyse(h, bad, rows)
        del h["4-frozen"]
        with self.assertRaises(ValueError):
            transfer.analyse(h, d, rows)
