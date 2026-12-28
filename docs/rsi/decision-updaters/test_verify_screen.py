"""Hand-calculated synthetic information screens."""

from copy import deepcopy
import json
import unittest

from verify_screen import verify


def episode(hits):
    # W = 1/4, J = 1/2, H = 5/12. The second window chooses J.
    # Starting from W permits restoring W. Starting from J does not.
    return [[250000] * 16, [0, 0, 1, 1] + [1] * 4 + [0] * 4 +
            [1] * hits + [0] * (4 - hits)]


def tied(hits):
    return [[500000] * 16, episode(hits)[1]]


def make(wave, prior=(500000, 500000)):
    return dict(prior=list(prior), waves=[deepcopy(wave) for _ in range(4)])


ZERO = dict(win=[0]*3, harm=[0]*3, exercised=[0]*3,
            specific=[[0]*3 for _ in range(3)],
            best_changed=0, regret_changed=0, room=0.0)


class Screen(unittest.TestCase):
    def test_count_each_journal_once(self):
        panel = make([[episode(h), tied(h)] for h in (0, 4, 4, 0)])
        before = deepcopy(panel)
        both = verify(panel)
        self.assertEqual(panel, before)
        self.assertEqual(json.loads(json.dumps(both)), both)
        # With four misses, restore wins from W, install wins from J.
        # With four hits, keep wins from both. Parent one keeps while
        # parent two switches. J is the best fixed choice across journals.
        self.assertEqual(both, [
            dict(win=[8, 8, 8], harm=[8, 8, 8], exercised=[8, 8, 8],
                 specific=[[8, 0, 0], [0, 8, 8], [0, 8, 8]],
                 best_changed=16, regret_changed=16, room=19/288),
            ZERO])

    def test_donor_sends_to_successor_within_odd_half(self):
        # Only the first receiver in the larger half can change its
        # optimum. Its predecessor has four hits and its successor none.
        wave = [[episode(4), episode(0)], [episode(4), episode(0)],
                [episode(0), episode(4)], [tied(0), episode(4)],
                [tied(4), episode(4)]]
        a, b = verify(make(wave))
        self.assertEqual((a["best_changed"], a["regret_changed"]), (4, 4))
        self.assertEqual((b["best_changed"], b["regret_changed"]), (0, 0))
        self.assertEqual(a["win"], [8, 4, 4])

    def test_parent_order_and_union(self):
        # The bases agree at 1/2. H = 2/3 earns b = 5/36 and c = -4/36.
        # Only average installs. Each count spans both identical starts.
        p = [250000] * 4 + [500000] * 12
        y = [0, 0, 1, 1] + [1] * 4 + [1, 0, 0, 0]
        a, b = verify(make([[[p, y + [0] * 4], [p, y + [1] * 4]]]))
        self.assertEqual(a["specific"], [[0, 4, 0], [0, 0, 0], [0, 0, 0]])
        self.assertEqual(b["specific"], [[0, 0, 0], [4, 0, 0], [4, 0, 0]])
        self.assertEqual(a["exercised"], [0, 4, 0])
        self.assertEqual(b["exercised"], [4, 0, 0])
        # With c = -1/36, discount now installs too. Recent still keeps.
        y[-1] = 1
        a = verify(make([[[p, y + [0] * 4], tied(0)]]))[0]
        self.assertEqual(a["specific"], [[0, 4, 0], [0, 0, 0], [0, 4, 0]])

    def test_mixture_of_forecasts(self):
        # Across targets with frequencies 1/4 and 1/2 the best fixed
        # forecast is 7/18. Its average squared calibration error is
        # 41/2592. The oracle's is 1/144, with common variance cancelling.
        a, b = verify(make([[episode(h), tied(h)] for h in (1, 2)]))
        self.assertEqual(a["room"], 23/2592)
        self.assertEqual(a["best_changed"], 0)
        self.assertEqual(b, ZERO)

    def test_inclusive_boundary(self):
        # Both bases equal 0.94, proposal 0.96, all target labels one.
        # The positive gain is exactly 0.002. Every parent installs.
        gain = [[970000] * 4 + [940000] * 12, [1] * 16]
        # Bases 0.71, proposal 0.69, target frequency 0.75. Screening
        # favors the proposal but it loses exactly 0.002 on the target.
        loss = [[780000] * 4 + [710000] * 12,
                [1, 1, 1, 0] + [0] * 8 + [1, 1, 1, 0]]
        a, b = verify(make([[gain, loss]], (820000, 630000)))
        self.assertEqual(a, ZERO | dict(win=[0, 4, 0], harm=[4, 0, 0]))
        self.assertEqual(b, ZERO | dict(win=[4, 0, 0], harm=[0, 4, 0],
                                        specific=[[0, 4, 0] for _ in range(3)],
                                        exercised=[0, 4, 0]))
        loss[0][-4:] = [710001] * 4
        below = verify(make([[gain, loss]], (820000, 630000)))[1]
        for k in ("win", "harm", "exercised"):
            self.assertEqual(below[k], [0, 0, 0])

    def test_negative_room_and_small_positive_regret(self):
        # W = H = 0.8 and J = 0.5. Screening selects W with zero
        # installation gain. W and H tie, and no parent switches.
        first = [500000] * 4 + [800000] * 12
        fail = [first, [0, 0, 1, 1] + [1] * 8 + [0] * 4]
        # The better J can only be restored for one of the starts.
        a = verify(make([[fail, tied(0)]]))[0]
        self.assertAlmostEqual(a["room"], -0.195, places=14)
        self.assertEqual(a["win"], [0, 0, 4])
        self.assertEqual(a["exercised"], [4, 0, 0])
        # A small change of winner counts for reassignment even when no
        # loss reaches the support threshold. All parents still keep.
        near = [500000] * 4 + [500001] * 12
        wave = [[[near, [0, 0, 1, 1] + [1] * 8 + [y] * 4], tied(y)]
                for y in (0, 1, 0, 1)]
        a = verify(make(wave))[0]
        self.assertEqual((a["regret_changed"], a["best_changed"]), (16, 16))
        self.assertEqual(a["harm"], [0, 0, 0])

    def test_validation(self):
        panel = make([[episode(0), episode(1)]])
        for bad in (None, {}, panel | dict(prior=[False, 0]),
                    panel | dict(waves=[]), panel | dict(waves=[[]] * 4),
                    make([[episode(1)]]), make([[episode(1), [[0]*16, [True]*16]]])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                verify(bad)


if __name__ == "__main__":
    unittest.main()
