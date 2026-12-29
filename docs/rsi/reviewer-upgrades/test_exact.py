"""Synthetic checks at the exact integer decision boundaries."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from gate_table import CELL, EXTERNAL, N, criteria, table


def _decision(value, slots):
    counts = (slots, 0, 0)
    zeros = (0, 0, 0)
    return SimpleNamespace(n=slots, loss=value, chosen=counts, available=counts,
                           errors=zeros, wins=zeros, harm=zeros, material=zeros,
                           regret=0, restore_gain=0, failed=0, repeat=0)


def _writer():
    # G0 to G4 gains equal one scaled unit for both estimands.
    final = CELL // 2
    initial = final + CELL // 10000
    path = [initial]*4 + [final]
    actions = [_decision(v, 1) for v in path[1:]]
    shared = [_decision(EXTERNAL*v, EXTERNAL) for v in path]
    runs = {mode: (path, actions, shared[-1]) for mode in ("native", "install", "audit", "shrunk")}
    return dict(direct=path, shared=shared, runs=runs, grid=[0]*3)


def _checks(summary):
    # The displayed means cannot preserve one-unit changes to the raw sums.
    same = dict(positive=True, mean=1.0, periods=[1.0, 1.0], omit=[1.0]*8)
    limits = dict.fromkeys(("gate", "native", "change_reassigned", "change_absent"), same)
    return criteria(limits, summary, {"eligible": [True]*3})["tests"]


class ExactThresholds(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = table([[_writer() for _ in range(24)]]*N)

    def test_exact_minimum_and_final_tie(self):
        q = self.summary["matched"]
        gate = q["shared"]
        path = q["paths"]["native"]
        self.assertEqual(gate[0]["loss_sum"]-gate[4]["loss_sum"], N*8*EXTERNAL*CELL//10000)
        self.assertEqual(path["loss_sums"][0]-path["loss_sums"][4], N*8*CELL//10000)
        flags = _checks(self.summary)
        self.assertTrue(flags["minimum"])
        self.assertFalse(flags["final"])

    def test_one_integer_unit_either_side_of_each_minimum(self):
        for mode in ("gate", "native"):
            for delta in (-1, 1):
                with self.subTest(mode=mode, delta=delta):
                    summary = deepcopy(self.summary)
                    q = summary["matched"]
                    if mode == "gate":
                        q["shared"][0]["loss_sum"] += delta
                        slots = N*8*EXTERNAL
                    else:
                        q["paths"]["native"]["loss_sums"][0] += delta
                        slots = N*8
                    gain = slots*CELL//10000 + delta
                    # Both sides would compare as 1.0 using the gate mean.
                    if mode == "gate":
                        self.assertEqual(gain*10000/(slots*CELL), 1.0)
                    self.assertEqual(_checks(summary)["minimum"], delta == 1)

    def test_one_integer_unit_final_advantage_over_both_controls(self):
        for arm in ("absent", "reassigned"):
            for delta in (-1, 0, 1):
                with self.subTest(arm=arm, delta=delta):
                    summary = deepcopy(self.summary)
                    for other in ("absent", "reassigned"):
                        final = summary[other]["shared"][4]
                        final["loss_sum"] += delta if other == arm else 1
                        self.assertEqual(final["loss_sum"]*10000/(final["n"]*CELL),
                                         summary["matched"]["shared"][4]["loss"])
                    self.assertEqual(_checks(summary)["final"], delta > 0)
