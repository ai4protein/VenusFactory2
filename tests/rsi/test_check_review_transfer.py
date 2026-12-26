"""Analytical transfer examples with no archive or model dependencies."""
from collections import Counter
from copy import deepcopy
import unittest

from scripts.evidence_lab import check_review_transfer as audit


REFUSE = dict(gate=10000, carry=50, cuts=[0]*9)
USE = dict(gate=-10001, carry=50, cuts=[-10001]*9)
TRIAL = dict(gate=-10001, carry=50, cuts=[10000]*9)
STOP = dict(seed=[50, 110], direction=[0, 10], window=4, regions=[])
GO = dict(STOP, seed=[50, -110])


def bank():
    # Rejected offers still enter the transfer. The first group always uses
    # a challenger, the second does so only during the trial period.
    data = {}
    for c in range(1, 7):
        for arm in ("active", "frozen", "state"):
            path = []
            for g in range(1, 6):
                tag = "shared" if g == 1 else arm
                path.append(dict(slot=f"g{g}-c{c}-{tag}", before=REFUSE, after=REFUSE,
                                 proposal=USE if c <= 3 else TRIAL, error=None, action="reject"))
            data[f"{c}-{arm}"] = path
        data[f"{c}-empirical"] = []  # No physical proposals.
    return data


def histories():
    result = {f"{c}-{a}": [dict(retained=STOP) for _ in range(5)]
              for c in range(1, 7) for a in ("inherit", "reset", "inherit_state", "reset_state")}
    result["6-reset_state"][4] = dict(retained=GO)
    return result


def pools(x, y, z):
    # For each of the three segments the two non-reference periods have
    # equal gains. The suppliers therefore give (x,y,z) and (x,y,z)/2.
    return [[5000]+[5000+gain]*15 for gain in (x, y, z) for _ in range(3)]


def fixture():
    training = [dict(topic=t, pools=pools(100, 100, -100)) for t in range(1, 64)]
    test = [dict(topic=i, reviews=[pools(*gains)]*6) for i, gains in enumerate(
        ((80, 80, -200), (80, 80, 200), (-80, 80, 200), (80, 0, -200)), 1)]
    # The two x cutoffs are 100 and 50. Testing on the opposite suppliers
    # continues the first half only. For x+y the analogous limits are 200
    # and 100, so both halves are withdrawn in the final example.
    forced = [.75, 0., 1.05, .75]
    stopped = [0., .75, 1.05, 0.]
    learned = dict(x=[.5, .25, 1.05, .5], xy=[.5, .25, 1.05, 0.])
    losses = {}
    for name in ("inherit", "reset", "inherit_state", "reset_state", "common_inherit",
                 "common_reset", "common_inherit_state", "common_reset_state", "continue", "x", "xy"):
        losses[name] = {}
        for c in range(1, 7):
            path = []
            for g in range(6):
                if name in learned:
                    reference = learned[name]
                elif (g == 0 or name == "continue" or name.startswith("common_")
                      or (name, c, g) == ("reset_state", 6, 5)):
                    reference = forced
                else:
                    reference = stopped
                path.append(reference[:])
            losses[name][str(c)] = path
    return histories(), bank(), training, test, dict(losses=losses)


class CheckReviewTransfer(unittest.TestCase):
    def test_all_methods_and_opposite_suppliers(self):
        h, b, fit, test, result = fixture()
        self.assertIsNone(audit.check(h, b, fit, test, result))
        # A single block is used irrespective of the historical window.
        revised = deepcopy(h)
        for path in revised.values():
            for event in path:
                event["retained"]["window"] = 1
        self.assertIsNone(audit.check(revised, b, fit[::-1], test, result))
        same_side = deepcopy(result)
        same_side["losses"]["x"]["1"][0][0] = 0.
        with self.assertRaisesRegex(ValueError, "x/1/G0/group 1"):
            audit.check(h, b, fit, test, same_side)

    def test_donor_slot_identity_noops_and_recalibrated_parent(self):
        paths = bank()
        for arm in ("active", "frozen", "state"):
            paths["1-"+arm][0].update(proposal=None, error="timeout")
        # A recalibrated parent need not equal the preceding final rule.
        paths["3-active"][1].update(before=TRIAL)
        left, right = audit._bank(paths)
        self.assertEqual((left.total(), right.total()), (39, 39))
        a, b = audit._signals(pools(60, 20, -10), (left, right))
        self.assertEqual(a, Counter({(60, 20, -10): 37, (0, 0, 0): 1, (30, 10, -5): 1}))
        self.assertEqual(b, Counter({(30, 10, -5): 39}))
        paths["1-state"][0].update(proposal=USE, error=None)
        with self.assertRaisesRegex(ValueError, "Shared donor"):
            audit._bank(paths)
        paths = bank()
        paths["6-active"][-1]["slot"] = "g5-c3-active"
        with self.assertRaisesRegex(ValueError, "donor slot"):
            audit._bank(paths)
        paths = bank()
        paths["6-frozen"][-1]["error"] = "timeout"
        with self.assertRaisesRegex(ValueError, "failure status"):
            audit._bank(paths)

    def test_inner_sequence_single_rounding_and_sign_cells(self):
        data = pools(0, 0, 0)
        data[0][1] += 370  # Trial evidence does not contribute directly.
        data[1][1] += 15
        data[4][15] += 15
        data[4][1] += 30
        data[8][2] -= 45
        a, b = audit._signals(data, audit._bank(bank()))
        self.assertEqual(a, Counter({(0, 2, -2): 39}))
        self.assertEqual(b, Counter({(0, 2, 0): 39}))
        cuts = [-10001]*9
        cuts[6] = 0
        rule = (0, 25, tuple(cuts))
        self.assertEqual(audit._payoff(rule, [(0, 20, 40), (3, -1, 7), (4, -1, 10)]), 8)

    def test_common_start_intercepts_overlap_and_clipping(self):
        program = dict(seed=[65, 3], direction=[80, -2], window=2,
                       regions=[[1, 5, -3, 5, 3, 2], [5, 8, 5, 5, 4, -1]])
        standard = list(audit._positions(program, False))
        common = list(audit._positions(program, True))
        self.assertEqual([w for w, _, _ in common], [50, 0, 100, 0, 100])
        self.assertEqual([k for _, k, _ in common], [0, 200, -200, 400, -400])
        self.assertEqual(standard[0][:2], (65, 300))
        self.assertEqual(common[2][2], ((1, 5, -3, 5, 200), (5, 8, 5, 5, -100)))
        self.assertEqual(audit._reward(standard[0], {(5, 5): 8}), 0)
        self.assertEqual(audit._reward(common[0], {(5, 5): 8}), 8)
        # A common-start candidate can still change as a function of direction.
        selected = audit._fit(histories(), {(10, 10): -6})
        self.assertEqual(selected["common_inherit", "1", 1], common_threshold(10))
        self.assertEqual(selected["common_inherit", "1", 0], common_threshold(0))

    def test_empirical_ties_and_no_trial_fallback(self):
        self.assertEqual(audit._empirical({}, True), (100, 0, ()))
        # The two entries with x=1 cancel, including their multiplicities.
        terminal = {(1, 2): -6, (1, 3): 6}
        self.assertEqual(audit._empirical(terminal, False), (100, 0, ()))
        self.assertEqual(audit._empirical(terminal, True), (50, 150, ()))
        equal = {(1, 0): -8, (2, 0): 8, (3, 0): -8}
        self.assertEqual(audit._empirical(equal, False), (100, 100, ()))

    def test_shapes_nonfinite_and_absolute_error(self):
        h, b, fit, test, result = fixture()
        with self.assertRaisesRegex(ValueError, "63"):
            audit.check(h, b, fit[:-1], test, result)
        with self.assertRaisesRegex(ValueError, "identities"):
            audit.check(h, b, fit, test+[test[0]], result)
        with self.assertRaisesRegex(ValueError, "six queries"):
            audit.check(h, b, fit, [dict(test[0], reviews=[]), *test[1:]], result)
        with self.assertRaisesRegex(ValueError, "Pool"):
            audit._signals([[True]*16]*9, audit._bank(b))
        broken = deepcopy(result)
        broken["losses"]["reset"]["2"][5].pop()
        with self.assertRaisesRegex(ValueError, "dimensions"):
            audit.check(h, b, fit, test, broken)
        cell = result["losses"]["common_reset_state"]["6"][5]
        cell[3] = .75 + 5e-13
        self.assertIsNone(audit.check(h, b, fit, test, result))
        for wrong in (.75 + 2e-12, float("nan"), False):
            cell[3] = wrong
            with self.assertRaisesRegex(ValueError, "common_reset_state/6/G5/group 4"):
                audit.check(h, b, fit, test, result)


def common_threshold(cutoff):
    return (50, 100*cutoff, ())


if __name__ == "__main__":
    unittest.main()
