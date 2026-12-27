"""Synthetic sensitivity checks. No vault, scoring release or writer is used."""
from collections import Counter
from copy import deepcopy
import sys
from types import SimpleNamespace
from unittest import TestCase, mock

import numpy as np

import episodes as e
import learning as l


ARMS = ("linked", "concealed", "reassigned", "fresh")
# The CLI dependencies have no part in numerical replay.
with mock.patch.dict(sys.modules, evaluation=SimpleNamespace(), trajectory=SimpleNamespace(),
                     writing=SimpleNamespace(ARMS=ARMS)):
    import exploration as x


REVERSE = dict(l.START, base=[0, 100]+[0]*10)
U = 30240


def sample(target=None, n=7):
    """Count favors the left end, ten other columns favor the right end."""
    matrix = np.empty((7, 12), dtype=np.int16)
    matrix[:, 0] = [1000, 950, 900, 850, 800, 200, 0]
    matrix[:, 1:] = matrix[::-1, 0:1]
    matrix[:, 2] = [0, 1000, 1000, 1000, 1000, 1000, 0]
    matrix = matrix[:n]
    truth = np.array([i == target for i in range(n)], dtype=bool)
    hits = tuple(int(target in sorted(range(n), key=lambda i: -int(col[i]))[:5])
                 for col in matrix.T)
    return e.Query(matrix, truth, hits[2], hits)


def activated(later, initial=(None, 0, 0, 0)):
    return [[sample(i)] for i in initial]+[[later] for _ in range(12)]


def fixture(panel, tree, generation):
    states = e.new_states(ARMS)
    if generation == 2:
        # A profitable refused offer lowers the incoming cutoff by one integer.
        key = e.Comparison("1"*64, "2"*64, "3"*64)
        book, _ = e.episode(e.Ledger(), key, [0, U, U, U])
        states = {a: [(book, l.START) for _ in range(6)] for a in ARMS}
    submitted = {a: [tree]*4+[deepcopy(l.START), None] for a in ARMS}
    _, rows, paths = e.step(states, submitted, generation, panel=panel)
    return states, submitted, generation, dict(decisions=rows, paths=paths)


class Width(TestCase):
    def test_balanced_order_all_positions(self):
        for width in range(1, 11):
            panel = [[(i, j) for j in range(width)] for i in range(16)]
            for k in range(1, width+1):
                seen = Counter()
                for offset in range(width):
                    group = x.crop(panel, k, offset)
                    for b, source in zip(group, panel, strict=True):
                        self.assertEqual(b, (source[offset:]+source[:offset])[:k])
                        seen.update(b)
                self.assertEqual(seen, Counter({item: k for b in panel for item in b}))
        for k, offset in ((True, 0), (1, False), (0, 0), (11, 0), (2, -1), (2, 10)):
            with self.assertRaises(ValueError):
                x.crop(panel, k, offset)

    def test_incoming_gate_and_recomputed_returns(self):
        panel = [[sample(6), sample(0), sample()] for _ in range(16)]
        args = fixture(panel, REVERSE, 2)
        frozen = deepcopy(args)
        variants = x.circular(panel, *args)
        self.assertEqual(args, frozen)
        # One favorable, one adverse and one neutral position in every block.
        expected = {(1, 0): 15*U, (1, 1): -15*U, (1, 2): 0,
                    (2, 0): 0, (2, 1): -15*U//2, (2, 2): 15*U//2, (3, 0): 0}
        self.assertEqual([(v["width"], v["index"]) for v in variants], list(expected))
        for v in variants:
            gain = expected[v["width"], v["index"]]
            action = 0 if gain < 0 else 1 if gain == 0 else 3
            self.assertEqual(set(v["metrics"]), set(ARMS))
            for arm, m in v["metrics"].items():
                self.assertEqual(m["outcomes"][4:], [None, None])
                self.assertEqual(m["upper"]["scheduled"], 6)
                self.assertEqual(m["upper"]["offers"], 4)
                self.assertEqual(m["lower"]["scheduled"], 20)
                self.assertEqual(m["upper"]["realized"], 4*max(0, 3*gain))
                for offer in m["outcomes"][:4]:
                    self.assertEqual(offer["cuts"], [-1, 0, 0])
                    self.assertEqual(offer["prefix"], [gain]*4)
                    self.assertEqual(offer["action"], action)
                if v["width"] == 3:
                    self.assertEqual(m["outcomes"],
                                     [r["upper"] for r in args[3]["decisions"][arm]])

    def test_common_generation_and_full_width_commitment(self):
        panel = activated(sample(6))
        args = fixture(panel, dict(l.START, update="miss"), 1)
        variants = x.circular(panel, *args)
        self.assertEqual(len(variants), 1)
        self.assertEqual(list(variants[0]["metrics"]), ["linked"])
        self.assertEqual(list(x.ablate(panel, *args)["decisions"]), ["linked"])
        for field in ("paths", "decisions"):
            bad = deepcopy(args)
            if field == "paths":
                bad[3][field][l.fingerprint(l.START)][-1]["own"][0] += 1
            else:
                bad[3][field]["fresh"][0]["status"] = "missing"
            with self.assertRaisesRegex(ValueError, "complete block"):
                x.circular(panel, *bad)


class Costs(TestCase):
    def test_present_is_not_active(self):
        panel = activated(sample(6))
        for update in (0, "late", ["sub", "miss", "miss"], ["mul", "miss", 0]):
            tree = dict(l.START, update=update)
            before = e.lower(panel, tree)
            stats, after = x.dependency(tree, panel, before)
            self.assertEqual(after, before)
            self.assertEqual(stats["present"]["miss"], isinstance(update, list))
            self.assertEqual(stats["present"]["late"], update == "late")
            self.assertFalse(any(stats["changed_weights"].values()))
            for k in ("changed_sets", "changed_hits", "changed_votes", "changed_stops"):
                self.assertEqual(stats[k], 0)

    def test_separate_cost_channels(self):
        # Target 0 gains one hit against the reference. Target 5 loses one.
        cases = dict(miss=(None, 0, 0, 0), harm=(0, 5, None, None),
                     back=(0, None, 5, 0), late=(0, None, None, 5))
        for name, first in cases.items():
            tree = dict(l.START, update=name)
            panel = activated(sample(6), first)
            path = e.lower(panel, tree)
            stats, after = x.dependency(tree, panel, path)
            with self.subTest(signal=name):
                self.assertEqual(stats["present"], {k: k == name for k in cases})
                self.assertEqual(stats["changed_weights"],
                                 {**{k: 3*int(k == name) for k in cases}, "all": 3})
                self.assertEqual(after, e.lower(panel, l.START))
                self.assertEqual(stats["changed_sets"], 12)
                self.assertEqual(stats["changed_hits"], 12)

    def test_membership_hits_and_reached_actions(self):
        tree = dict(l.START, update=["max", "miss", "late"])
        # Reordering five items, replacing two irrelevant items, then adding a hit.
        for sample_row, changes in ((sample(3, 5), (0, 0, 0, 0)),
                                    (sample(3), (12, 0, 0, 0)),
                                    (sample(6), (12, 12, 6, 3))):
            panel = activated(sample_row)
            before = e.lower(panel, tree)
            stats, after = x.dependency(tree, panel, before)
            self.assertEqual(stats["changed_weights"]["all"], 3)
            self.assertEqual(stats["changed_weights"]["late"], 0)
            self.assertEqual(stats["changed_weights"]["miss"], 3)
            self.assertEqual(after, e.lower(panel, l.START))
            fields = ("changed_sets", "changed_hits", "changed_votes", "changed_stops")
            self.assertEqual(tuple(stats[k] for k in fields), changes)
        self.assertEqual(stats["before"]["forced_hits"], 15)
        self.assertEqual(stats["after"]["forced_hits"], 3)
        self.assertEqual(stats["before"]["realized_hits"], 9)
        self.assertEqual(stats["after"]["realized_hits"], 0)

    def test_rejudge_both_sides_without_advancing_state(self):
        panel = activated(sample(6))
        proposed = dict(l.START, update="miss")
        states, submitted, g, _ = fixture(panel, proposed, 2)
        # Swap the two lower programs on one arm.
        states["fresh"][0] = states["fresh"][0][0], proposed
        submitted["fresh"][0] = l.START
        _, rows, paths = e.step(states, submitted, g, panel=panel)
        actual = dict(decisions=rows, paths=paths)
        frozen = deepcopy((states, submitted, actual))
        result = x.ablate(panel, states, submitted, g, actual)
        self.assertEqual((states, submitted, actual), frozen)
        self.assertEqual(set(result["methods"]), {l.fingerprint(t) for t in (proposed, l.START)})
        for arm in ARMS:
            changes = result["decisions"][arm]
            self.assertEqual(changes[4:], [dict(before=None, after=None)]*2)
            old, new = changes[0]["before"], changes[0]["after"]
            sign = -1 if arm == "fresh" else 1
            self.assertEqual(old["prefix"], [0]+[sign*15*U]*3)
            self.assertEqual(new["prefix"], [0]*4)
            self.assertEqual(old["cuts"], [-1, 0, 0])
            self.assertEqual(old["cuts"], new["cuts"])
            self.assertEqual(old["action"], 1 if sign < 0 else 3)
            self.assertEqual(new["action"], 1)

    def test_reject_inconsistent_history(self):
        panel = activated(sample(6))
        tree = dict(l.START, update="miss")
        for field in ("costs", "weights"):
            before = e.lower(panel, tree)
            before[1][field][0] -= 1
            with self.assertRaises(ValueError):
                x.dependency(tree, panel, before)
