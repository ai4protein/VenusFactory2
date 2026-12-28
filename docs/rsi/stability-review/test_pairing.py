"""Synthetic checks of shared, within-batch pairing diagnostics."""
from copy import deepcopy
from itertools import permutations
import json
from random import Random
from unittest import TestCase

import pairing
from access import pack, sha
import feedback
import forecast
import upgrade


def fixture():
    rng = Random(781)

    def rows(n):
        return [[rng.randrange(4) for _ in range(4)] for _ in range(n)]

    groups = [dict(support=rows(4), targets=rows(6)) for _ in range(12)]
    rules = [(0, 0), (1, 1), ("u", "trial_delta"), ("under", "last"), (["sub", "n", 1], "avg")]
    programs = [pack(dict(entry=e, keep=k)) for e, k in rules]
    orders = ((0, 2, 3, 4), (1, 2, 0, 3), (3, 4, 2, 0))
    tracks = {("aligned", i): ((programs[0],)*4, tuple(programs[j] for j in order))
              for i, order in enumerate(orders)}
    return groups, tracks


def direct_shuffle(groups, secondary):
    """Permute actual outcome pairs on a private copy without a cost matrix."""
    rng = Random(25117)
    copy = deepcopy(groups)
    for start in (0, 4, 8):
        lo = start + (2 if secondary else 0)
        for k in range(4):
            rows = [r for g in copy[lo:start+4] for r in g["targets"] if r[0] == k]
            donors = [r[2:] for r in rows]
            rng.shuffle(donors)
            for row, pair in zip(rows, donors, strict=True):
                row[2:] = pair
    return copy


class PairingTests(TestCase):
    def test_protocol_replay_and_counts(self):
        groups, tracks = fixture()
        original = deepcopy(groups)
        result = pairing.sensitivity(groups, tracks)
        self.assertEqual(groups, original)
        self.assertEqual(result, json.loads(pack(result)))
        self.assertEqual((result["seed"], result["draws"]), (25117, 512))
        primary = upgrade.develop(groups, tracks)["decisions"]
        secondary = feedback.train(groups, tracks)["fitted"]
        for name, records, actual, rotated, field, base, changed in (
            ("primary", primary, "actual", "rotated", "policies", "cumulative", "shifted"),
            ("secondary", secondary, "real", "distorted", "paths", "learned", "rotated"),
        ):
            report = result[name]
            for label, key, mode in (("actual", actual, base), ("rotated", rotated, changed)):
                tables = [record[key] for record in records]
                self.assertEqual(report[label+"_digest"], sha(pack(tables)))
                expected = [[v["stack"][-1] for v in d[field][mode]] for d in records]
                self.assertEqual(report[label], expected)
            self.assertEqual(len(report["different"]), 3)
            for frequencies in report["different"]:
                self.assertEqual(len(frequencies), 4)
                self.assertEqual(sum(frequencies), 512)
                self.assertLessEqual(report["same"], frequencies[0])
            self.assertGreater(report["same"], 0)
            self.assertLess(report["same"], 512)
        # Current screening decisions precede the first delayed feedback.
        self.assertEqual(result["secondary"]["different"][0], [512, 0, 0, 0])

    def test_random_tables_against_direct_reassignment(self):
        groups, tracks = fixture()
        programs = tuple(p for i in range(3) for p in tracks["aligned", i][1])
        costs = pairing._costs(groups, programs)
        for secondary in (False, True):
            blocks = list(pairing._blocks(groups, costs, secondary))
            tables = pairing._tables(blocks, rng=Random(25117))
            reassigned = direct_shuffle(groups, secondary)
            for i in range(3):
                for j, group in enumerate(reassigned):
                    expected = tuple(forecast.loss(p, pack(group), "entry")
                                     for p in tracks["aligned", i][1])
                    self.assertEqual(tables[i][j], expected)
                    self.assertEqual(group["support"], groups[j]["support"])
                    if secondary and j % 4 < 2:
                        self.assertEqual(group, groups[j])

    def test_rectangles_against_exhaustive_sums(self):
        rng = Random(239)
        for n in (1, 2, 3, 4):
            for _ in range(8):
                matrix = [[(i+j, 2*i-j+5, rng.randrange(4)) for j in range(n)] for i in range(n)]
                for offer in (1, 2):
                    sums = {sum(matrix[i][j][0] - matrix[i][j][offer] for i, j in enumerate(p))
                            for p in permutations(range(n))}
                    self.assertEqual(pairing._constant(matrix, 0, offer), len(sums) == 1)

    def test_invariant_uses_original_parent_and_design_window(self):
        fixed = (0,)*12
        changed = (0, 0, 1) + (0,)*9
        blocks = [(0, [2, 3], [[fixed, fixed], [fixed, changed]])]
        paths = [[0, 2, 2], [0, 0, 0], [0, 0, 0]]
        cumulative = pairing._invariant(blocks, paths, False)
        delayed = pairing._invariant(blocks, paths, True)
        self.assertEqual(cumulative[0], [True, False, False])
        self.assertEqual(cumulative[1:], [[True]*3, [True]*3])
        self.assertEqual(delayed, [[True]*3]*3)

    def test_only_development_groups(self):
        groups, tracks = fixture()
        for data in (groups[:-1], groups + [groups[0]]):
            with self.assertRaises(ValueError):
                pairing.sensitivity(data, tracks)
