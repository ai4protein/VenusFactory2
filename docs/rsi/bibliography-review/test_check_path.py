"""Manual counterexamples and differential tests on synthetic complete panels."""
from copy import deepcopy
from random import Random
from unittest import TestCase

import numpy as np

from check_path import verify
import episodes


T = 604800
TREE = dict(base=[100]+[0]*11, pairs=[], update=0, review=[[1], [1, 1], [1, 1, 1]],
            cuts=[0]*3, penalty=[100]*3)


def manual(stage, action, losses, earned):
    a, b, c, _ = stage
    return dict(weights=TREE["base"].copy(), own=[max(x, 0) for x in stage],
                base=[max(-x, 0) for x in stage], cutoff_ties=[0]*4,
                solo=[sum(stage)*T]+[0]*11, prefix=[x*T for x in stage], cuts=[0]*3,
                votes=[a > 0, a+b > 0, a+b+c > 0], action=action,
                costs=[x*T for x in losses], realized=earned*T)


def learned():
    # Score zero is refused, but all three downstream periods would be profitable.
    first = manual((0, 1, 1, 1), 0, (3, 0, 0, 0, 0, 0), 0)
    path = [first]
    for missed in (100, 75, 50):
        path.append(dict(deepcopy(first), cuts=[-1, 0, 0], votes=[True]*3, action=3,
                         realized=3*T, costs=[0]*6, weights=[100]+[missed]*11))
    return dict(TREE, update="miss"), path


def query(rng):
    n = rng.randrange(13)
    values = [[rng.randint(0, 4)*250 for _ in range(12)] for _ in range(n)]
    target = [rng.choice((False, True)) for _ in range(n)]
    hit = sum(target[:5])
    solo = tuple(sum(target[i] for i in sorted(range(n), key=lambda i: -values[i][j])[:5])
                 for j in range(12))
    return episodes.Query(np.array(values, dtype=np.int16).reshape(n, 12),
                          np.array(target, dtype=bool), hit, solo)


class PathAudit(TestCase):
    def test_all_reached_errors(self):
        cases = [
            ((-1, 2, 1, 1), 0, 4, 0),
            ((1, -3, 0, 0), 1, 3, -3),
            ((1, -2, 2, 2), 1, 4, -2),
            ((3, 0, -4, 0), 2, 4, -4),
            ((1, 0, -3, 3), 2, 3, -3),
            ((1, 0, 0, -2), 3, 2, -2),
        ]
        for i, (stage, action, loss, payoff) in enumerate(cases):
            costs = [0]*6
            costs[i] = loss
            row = manual(stage, action, costs, payoff)
            with self.subTest(error=i):
                self.assertIsNone(verify(TREE, [row]*4, 1))
                swapped = costs[::-1]
                bad = manual(stage, action, swapped, payoff)
                with self.assertRaises(ValueError):
                    verify(TREE, [row]*3+[bad], 1)

    def test_manual_learning_and_no_future_access(self):
        tree, path = learned()
        frozen = deepcopy((tree, path))
        self.assertIsNone(verify(tree, path, 1))
        self.assertEqual((tree, path), frozen)
        for which, wrong in ((0, -1), (1, 0), (2, -2)):
            bad = deepcopy(path)
            bad[which]["cuts"][0] = wrong
            with self.assertRaises(ValueError):
                verify(tree, bad, 1)
        # A change to an unreached second vote alone does not improve the full path.
        row = manual((-1, 1, 1, 1), 0, (3, 0, 0, 0, 0, 0), 0)
        self.assertIsNone(verify(TREE, [row]*4, 1))
        with self.assertRaises(ValueError):
            verify(TREE, [row]*3+[dict(row, cuts=[0, -1, 0])], 1)

    def test_all_widths_and_history_signals(self):
        rng = Random(41291)
        updates = ["mean", "last", "spread", "n", "balance", "miss", "harm", "late", "back",
                   ["pos", "balance", ["mul", -73, ["abs", "w"]],
                    ["max", ["neg", "last"], ["min", ["add", "mean", 81],
                                               ["sub", -70, "spread"]]]]]
        for width, update in enumerate(updates, 1):
            count = 16*((width-1) % 5+1)
            panel = [[query(rng) for _ in range(width)] for _ in range(count)]
            tree = dict(TREE, base=[rng.randint(-100, 100) for _ in range(12)],
                        update=update, review=[[-3], [2, -1], [-4, 5, 3]],
                        cuts=[2, -3, 1], penalty=[0, width % 3, 1],
                        pairs=[[1, 3, -80], [11, 11, 100]])
            path = episodes.lower(panel, tree)
            with self.subTest(width=width):
                self.assertIsNone(verify(tree, path, width))
                path[-1]["weights"][0] += 1
                with self.assertRaises(ValueError):
                    verify(tree, path, width)

    def test_input_types_and_magnitude(self):
        tree, path = learned()
        for field, value in (
            ("own", [0, 1.0, 1, 1]), ("own", [0, True, 1, 1]), ("base", [-1]*4),
            ("base", [6]*4), ("base", [0]*3), ("weights", [True]+[0]*11),
            ("weights", [99]+[0]*11), ("cuts", [0.0, 0, 0]), ("votes", [0, 1, 1]),
            ("votes", [False]*3), ("action", False), ("action", 1), ("realized", 0.0),
            ("realized", T), ("costs", [0]*6), ("prefix", [0, T, T, T+1]),
            ("cutoff_ties", [2]*4), ("cutoff_ties", [0, 0, 0, False]),
            ("solo", [1]*12), ("solo", [-T]*12), ("extra", 0),
        ):
            bad = deepcopy(path)
            bad[0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                verify(tree, bad, 1)
        row = manual((1, -3, 0, 0), 1, (0, 3, 0, 0, 0, 0), -3)
        for v in (-4*T, 18*T):
            with self.assertRaises(ValueError):
                verify(TREE, [dict(row, solo=[v]*12)]*4, 1)
        for field in path[0]:
            bad = deepcopy(path)
            del bad[0][field]
            with self.assertRaises(ValueError):
                verify(tree, bad, 1)

    def test_dimensions_and_program(self):
        tree, path = learned()
        for width in (False, 1.0, 0, 11, None):
            with self.assertRaises(ValueError):
                verify(tree, path, width)
        for rows in ([], None, {}, path[:-1], path*6, [None]*4):
            with self.assertRaises(ValueError):
                verify(tree, rows, 1)
        for change in (dict(extra=1), dict(base=[100]+[0]*10), dict(penalty=[-1]*3),
                       dict(review=[[1], [0, 0], [1, 2, 3]]), dict(cuts=[False, 0, 0]),
                       dict(pairs=[[1, 12, 10]]), dict(pairs=[[1, 2, 101]]),
                       dict(update=["sub", 4]), dict(update="future"),
                       dict(update=["pos", 0, ["unknown"], "miss"])):
            with self.assertRaises(ValueError):
                verify(dict(tree, **change), path, 1)
