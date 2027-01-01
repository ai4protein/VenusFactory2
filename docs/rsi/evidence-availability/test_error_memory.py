"""Controlled errors and complete synthetic trajectories with known temporal boundaries."""
from copy import deepcopy
from itertools import product
import unittest

import access_error_memory as history
import access_error_cost as cost
import check_error_cost as checks
from availability import pack, sha
from test_access_archive import fixture
from test_access_score import exercise


def trial(action, *, outcome=1, update="100e", decision="100m"):
    q = history.q
    rule = history.p.Rule.parse(dict(history.peer.oracle.ZERO, update=update, install=decision, restore=decision))
    first = q.Menu(tuple(q.Track((100,), (p,)) for p in (250, 900, 800)), (1,))
    prior = q.Review(first, action, (outcome,))
    next_menu = q.Menu(tuple(q.Track((100, p), (p,)) for p in (250, 900, 800)), (1, outcome))
    memory = q.remember(rule, (prior,))
    chosen = q.decide(rule, (prior,), next_menu)
    step = history.t.Step((1, 2, 0), 1, memory, next_menu, chosen)
    return history.intervene(rule, (prior,), step)


class Signals(unittest.TestCase):
    def test_all_event_types_and_inclusive_boundaries(self):
        for action, option, gain in product(range(3), (1, 2), (-1001, -1000, -999, 0, 999, 1000, 1001)):
            actual = history.category(action, option, gain)
            self.assertEqual(history.peer.event(action, option, 5000, 5000+gain), actual)
            self.assertEqual(actual is None, abs(gain) < 1000 or action not in (0, option))
        observed = set()
        for action, result in product(range(3), range(2)):
            observed.update(x[3] for x in trial(action, outcome=result))
        self.assertEqual(observed, set(checks.KINDS))

    def test_two_simultaneous_refusals(self):
        both = trial(0)
        self.assertEqual(both[0][:4], [1, 0, 1, "false_refusal"])
        self.assertEqual(both[1][:4], [1, 0, 2, "missed_return"])
        # With full credit, tied positive scores prefer installing. Erasing one credit leaves the other intact.
        self.assertEqual(both[0][4:], [[1000, 1], [0, 2], [0, 2]])
        self.assertEqual(both[1][4:], [[1000, 1], [0, 1], [0, 1]])

    def test_previous_wrong_change(self):
        for action, kind in ((1, "wrong_install"), (2, "wrong_return")):
            entry, = trial(action, outcome=0, decision="-100m")
            self.assertEqual(entry[3], kind)
            self.assertEqual(entry[4:], [[-1000, action], [0, 0], [0, 0]])
            favorable, = trial(action, outcome=1)
            self.assertEqual(favorable[4], favorable[5])

    def test_indicator_is_distinct_from_gain(self):
        refused, _ = trial(0, update="100y")
        self.assertEqual(refused[4], refused[5])
        self.assertNotEqual(refused[5], refused[6])
        # Removing outcome-dependent terms leaves both the action and constant terms.
        applied, = trial(1, outcome=0, update="1 20ew 11w")
        self.assertEqual(applied[4][0], -80)
        self.assertEqual(applied[5][0], 120)
        self.assertEqual(applied[6][0], 120)


class Calculation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths, cls.tables, _, cls.inputs = exercise(2)
        cls.fit, _, cls.history = fixture()
        cls.programs = history.forward.library(cls.history)
        cls.info = cost.columns(cls.tables["cells"], 2)

    def test_full_match(self):
        group, labels, ref, policies, _ = self.inputs
        results = cost.Summary()
        for i, (prompt, prior) in enumerate(self.paths):
            self.assertEqual(group[i], prompt)
            first = history.primary(self.fit, prompt, prior, self.programs)
            other = history.peer.alternative(ref, prompt, prior, policies)
            self.assertEqual(sha(pack(first)), sha(pack(other)))
            self.assertEqual(len(first), 180)
            self.assertTrue(all(k[0] in (1, 2, 3) for r in first for k in r[3]+r[4]))
            results.include(prior, first, prompt["known"], labels[i], self.info)
        records = results.emit("artificial")
        header = cost.KEYS+cost.COUNTS+cost.COSTS

        def check(items):
            return checks.check(cost.report(header, items), {"artificial": self.tables["actions"]}, {"artificial": 2})
        self.assertEqual(check(records), 624)
        for field in ("n", "gain_units", "mean_gain", "blocks", "ordinary_cost"):
            bad = [list(x) for x in records]
            j = header.index(field)
            bad[0][j] = -77
            self.assertRaises(ValueError, check, bad)

    def test_mismatch_before_scoring(self):
        source, path = self.paths[0]
        broken = deepcopy(path)
        broken["results"][0]["common"][1][4] = 7
        self.assertRaises(ValueError, history.primary, self.fit, source, broken, self.programs)
        self.assertRaises(ValueError, history.peer.alternative, self.inputs[2], source, broken, self.inputs[3])

    def test_conditional_sample(self):
        values = [[b, arm, g, [[1, 1, 1, "wrong_install"]], []]
                  for b, arm, g in product(range(12), history.writer.ARMS, range(1, 6))]
        initial = cost.common_events(values)
        self.assertTrue(all(len(s) == 1 for s in initial.values()))
        values[2][3] = []
        after = cost.common_events(values)
        self.assertFalse(after[0, history.writer.ARMS[0]])
        self.assertEqual(sum(map(len, after.values())), 35)
