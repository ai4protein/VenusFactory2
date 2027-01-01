"""All experiments in these tests use artificial observations."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

import access_actions as actions
import access_choices as choices
import access_measure as table
import access_score as score
import verify_access_score as peer
from availability import pack, sha
from test_access_archive import fixture


def exercise(n=1):
    fit, data, responses = fixture()
    groups = data["tasks"]["supplements"][:n]
    labels = [[0, 1, 0, 0], [0, 0, 0, 0]][:n]
    rules = choices.library(responses)
    paths, notes = [], []
    for i, group in enumerate(groups):
        x, y = table.release.inputs.panel(group)
        original = choices.journal(fit, x, y, i, rules)
        digest = pack(original)
        paths.append((group, original))
        notes.append(dict(index=i, numerical=sha(digest), bytes=len(digest)))
    summary, numbers = table.tabulate(paths, labels, fit.describe())
    args = groups, labels, fit.describe(), peer.reconstruct.programs(responses), notes
    return paths, summary, numbers, args


class Units(TestCase):
    def test_outcomes(self):
        for size in (1, 4):
            self.assertEqual(score.cost([500]*size, [0]*size), 1000000)
            self.assertEqual(score.cost([10]*size, [1]*size), 3920400)
            for outcomes in product((0, 1), repeat=size):
                self.assertEqual(score.cost([37]*size, outcomes), peer.expense([37]*size, outcomes))
        with self.assertRaises(ValueError):
            score.cost([1200], [0])

    def test_boundaries_and_coincidence(self):
        for delta in (-4000, -3999, 0, 3999, 4000):
            trial = score.Trial(0, (10000, 10000-delta, 10000-delta))
            recorded = actions.result(trial)
            self.assertEqual("false_refusal" in recorded, delta == 4000)
            self.assertEqual("missed_return" in recorded, delta == 4000)
            self.assertEqual("strict_regret" in recorded, delta > 0)
            for i in (1, 2):
                alternate = score.Trial(i, trial.loss)
                code = "wrong_install" if i == 1 else "wrong_return"
                self.assertEqual(code in actions.result(alternate), delta == -4000)
                self.assertEqual(actions.contrast(alternate, trial)["gain"], delta)
        self.assertEqual(score.Trial(0, (500, None, None)).regret, 0)
        with self.assertRaises(ValueError):
            score.Trial(2, (10000, 9000, None))

    def test_correspondence(self):
        short = score.Trial(2, (100000, 75000, 105000))
        later = score.Trial(2, (200000, 220000, 100000))
        install, back = list(actions.outlook(short, later))
        self.assertEqual(install[0:2], ("install", False))
        self.assertEqual(back[0:2], ("return", True))
        self.assertEqual(install[-1]["help_harm"], 1)
        self.assertEqual(back[-1]["harm_help"], 1)


class Measurements(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths, cls.data, cls.counts, cls.args = exercise(2)

    def test_reproduction(self):
        self.assertEqual(self.counts["cells"], 360)
        self.assertEqual(peer.verify(self.data, *self.args), 360)
        items = list(peer.rows(self.data["cells"]))
        self.assertTrue(all(int(r["C"])-int(r["D"]) == int(r["A"]) for r in items))
        self.assertTrue(all(int(r["J"])-int(r["J_best"]) == int(r["J_regret"]) for r in items))

    def test_guard(self):
        info = deepcopy(self.paths[0][1]["results"][4])
        truth = self.args[1][0]
        actual = score.follow(info["active"], self.paths[0][0]["known"], truth)
        chosen = actual[0].choice
        info["branches"][0][chosen][0] = [500]*4 if actual[-1].realized != 1_000_000 else [990]*4
        with self.assertRaises(ValueError):
            score.branches(info, actual, truth)

    def test_changed_summary(self):
        amended = dict(self.data)
        raw = amended["actions"].decode().splitlines()
        left, _ = raw[1].rsplit(",", 1)
        raw[1] = left+",999999"
        amended["actions"] = ("\n".join(raw)+"\n").encode()
        with self.assertRaises(ValueError):
            peer.verify(amended, *self.args)
        with self.assertRaises(ValueError):
            table.audit_columns(self.data["cells"], 3)
