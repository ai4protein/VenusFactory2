"""Analytical examples and report corruption checks using synthetic inputs only."""
from copy import deepcopy
from fractions import Fraction as Q
import unittest

import check_transfer as audit


def offers(*items):
    return tuple(tuple(map(Q, x)) for x in items)


def paths():
    result = {}
    for p in range(3):
        for branch in ("carry", "reset", "reassign"):
            rules = []
            for i in range(1, 6):
                entry = "last" if i == 3 else "avg" if i == 5 else 0
                keep = "last" if i == 3 else "avg" if i == 5 else 0
                rules.append(dict(installed=dict(entry=entry, keep=keep)))
            result[f"{p}-{branch}"] = rules
    return result


BASE = offers((-2, 0, 4, 2), (2, 2, -4, 2), (1, 1, 1, -4), (0, 0, 0, 0))


class Audit(unittest.TestCase):
    def test_actions_forced_and_split_hindsight_losses(self):
        episode = (BASE,)*5
        report = audit._expected(paths(), (episode,))
        panel = report["episodes"][0]
        policies = panel["policies"]
        self.assertEqual(len(policies), 60)
        self.assertEqual(len(panel["attribution"]), 54)
        self.assertEqual(len(panel["switches"]), 12)
        self.assertEqual(len(report["comparisons"]["contrasts"]), 13)
        expected = dict(actions="RWAR"*5, forced="1010"*5, costs=["12", "4", "4", "8"],
                        mean="-7/8", waves=["-7/8"]*5)
        self.assertEqual(policies["fixed"], expected)
        for key in ("0-carry-r1-rotated", "2-reset-r1-matched", "1-reassign-r1-rotated"):
            self.assertEqual(policies[key], expected)
        for key, flag, keep, mean, costs in (("withdraw", "W", "0", "1/8", [0, 4, 8, 0]),
                                             ("accept", "A", "1", "1/8", [0, 4, 0, 8]),
                                             ("refuse", "R", "0", "0", [14, 0, 0, 0])):
            self.assertEqual(policies[key], dict(actions=flag*20, forced=keep*20, mean=mean,
                                                  costs=list(map(str, costs)), waves=[mean]*5))

    def test_joint_means_last_wave_and_no_intrawave_feedback(self):
        episode = tuple(offers((1, 1, 0, c))*4 for c in (-4, 2, 0, 0, 0))
        joint = audit._conventional("joint", episode)
        last = audit._conventional("last", episode)
        self.assertEqual(joint[:12], [(True, True)]*4+[(False, False)]*8)
        self.assertEqual(last[:12], [(True, True)]*4+[(False, False)]*4+[(True, True)]*4)
        # No matching class in G2. The last-wave rule discards G1 completely.
        different = episode[:1]+(offers((-1, -1, 0, -9))*4,)+episode[2:]
        self.assertEqual(audit._conventional("last", different)[8], (True, True))
        self.assertEqual(audit._conventional("joint", different)[8], (False, False))

    def test_first_rotation_and_factual_rewards(self):
        wave = offers((1, 1, 0, 4), (-1, -1, 0, -4))*2
        report = audit._expected(paths(), ((wave,)*5, (wave,)*5))
        panel, again = report["episodes"]
        self.assertEqual(panel, again)
        name = "1-carry-r5-"
        matched = panel["policies"][name+"matched"]
        rotated = panel["policies"][name+"rotated"]
        self.assertEqual(matched["actions"], "AR"*10)
        self.assertEqual(rotated["actions"][:8], "ARARRRRR")
        self.assertEqual(rotated["forced"][:8], "10100101")
        self.assertEqual(rotated["waves"][:2], ["1", "0"])
        self.assertEqual(panel["attribution"][name+"matched"], dict(changed=0, across=0))
        self.assertEqual(panel["attribution"][name+"rotated"], dict(changed=20, across=20))
        switches = panel["switches"]["1-vs-"+name+"rotated"]
        self.assertGreater(switches["entry_nonzero"], 0)
        self.assertGreater(switches["forced"], switches["keep"])

    def test_last_position_must_be_jointly_feasible(self):
        history = offers((1, 1, 1, 3), (1, 1, 1, -5))*2
        episode = (history,)+(offers((1, 1, 1, -1))*4,)*4
        panel = audit._expected(paths(), (episode,))["episodes"][0]
        # A and R both return zero. W would earn 1/2, but cannot be obtained
        # by giving different last positions to the two identical classes.
        self.assertEqual(panel["order"]["2-reassign-r3"],
                         dict(entry=4, forced=4, action=4, payoff=0, mean_max_abs="0"))
        signal = [((0, 0), Q(1), True)]
        self.assertEqual(audit._status(Q(4), signal), "variable")
        self.assertEqual(audit._status(Q(-4), signal), "below_or_equal")
        self.assertEqual(audit._status(Q(5), signal), "above")

    def test_regret_switches_and_deletions(self):
        # Two attempted switches are payoff ties, one switch only changes a
        # forced continuation after refusal.
        yes, stop, no = (True, True), (True, False), (False, False)
        current = [yes]*4+[yes, yes, (False, True), stop]
        other = [yes]*4+[no, stop, no, yes]
        events = BASE+offers((1, 1, 2, -2), (1, 1, 4, 0), (1, 1, 0, 1), (1, 1, 1, 2))
        self.assertEqual(audit._changes(current, other, events),
                         dict(entry=1, entry_nonzero=0, forced=4, keep=2, keep_nonzero=1,
                              action=3, payoff=1, sums=dict(entry="0", keep="-1")))
        one = audit._paired([[Q(1)]*3])
        self.assertEqual(one["drop_episode"], [None])
        self.assertFalse(one["survives_deletions"])
        cells = [[Q(3), Q(0), Q(0)], [Q(3), Q(0), Q(0)]]
        weak = audit._paired(cells)
        self.assertTrue(weak["positive"])
        self.assertFalse(weak["survives_deletions"])
        self.assertEqual(weak["drop_sequence"], ["0", "3/2", "3/2"])

    def test_public_interface_and_corruption(self):
        empty = dict(episodes=[], insufficient=True, encouraging=False)
        self.assertEqual(audit.verify({}, (), empty)["decisions"], 0)
        with self.assertRaises(ValueError):
            audit.verify({}, (), dict(empty, encouraging=True))
        programs, eps = paths(), ((BASE,)*5,)
        expected = audit._expected(programs, eps)
        self.assertEqual(audit.verify(programs, eps, expected)["decisions"], 1200)
        for keys, value in [
            (("episodes", 0, "policies", "joint", "forced"), "0"),
            (("episodes", 0, "policies", "2-reset-r3-rotated", "actions"), "W"*3),
            (("episodes", 0, "policies", "fixed", "costs", 2), "0"),
            (("episodes", 0, "attribution", "1-reassign-r5-matched", "changed"), False),
            (("episodes", 0, "switches", "2-vs-fixed", "sums", "entry"), "-1234"),
            (("episodes", 0, "possible", "scheduled"), 20),
            (("episodes", 0, "order", "1-reset-r3", "payoff"), 100),
            (("comparisons", "contrasts", "carry-r5-vs-rotated", "drop_episode", 0), "0"),
            (("encouraging",), True),
        ]:
            changed = deepcopy(expected)
            dest = changed
            for k in keys[:-1]:
                dest = dest[k]
            dest[keys[-1]] = value
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                audit.verify(programs, eps, changed)


if __name__ == "__main__":
    unittest.main()
