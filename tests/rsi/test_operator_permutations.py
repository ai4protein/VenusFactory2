"""Synthetic fixed-stream repeat diagnostics, checked against full rescoring."""
from copy import deepcopy
from hashlib import sha256
import json
from statistics import fmean, median
import unittest
from unittest.mock import patch

from scripts.evidence_lab import operator_permutations as repeat, operator_transfer as primary


def records(h=500):
    # A positive h offers a beneficial change on each of the three branches.
    return [(h, 0, 1000, 0), (-h, 0, -1000, 0),
            (h, 1000, 0, -1000), (-h, 1000, 0, 1000),
            (h, 1000, -1000, 1000), (-h, 1000, -1000, -1000)]


def fixture():
    training = records()*8
    context = primary.policy.gains(training)
    histories = {}
    for path in range(1, 13):
        old = primary.policy.INITIAL
        history = histories[str(path)] = []
        for g in range(1, 6):
            selected = {"reject": 2, "accept": 4, "rollback": 5}
            offer = {k: [3, 100, 1000, 3, 0 if g >= first else 1000, 1]
                     for k, first in selected.items()}
            error = "timeout" if g == 3 else None
            event = primary.policy.step(old, None if error else offer, error, context, [training]*3, g)
            history.append(dict(event, slot=f"g{g}-p{path}"))
            old = event["retained"]
    adaptation = records()*666+records()[:4]
    # An unseen h magnitude needs backoff to sign. Negative h reverses direction.
    groups = [(records(h)*14)[:80] for h in (500, 45, 120, -500)]*50
    losses, _ = primary.loss_matrix(histories, adaptation, groups)
    return histories, adaptation, groups, losses


def manual_shuffle(index):
    def permute(rows, path):
        output = {}
        for name, obs in rows.items():
            ordering = [(sha256(f"vf-operator-repeat-v1|{index}|{path}|{name}|{i}".encode("ascii")).hexdigest(),
                         row[-1]) for i, row in enumerate(obs)]
            output[name] = [(*obs[i][:3], outcome) for i, (_, outcome) in enumerate(sorted(ordering))]
        return output
    return permute


class RepeatDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = fixture()
        cls.result = repeat.analyse(*cls.fixture)

    def test_primary_and_three_repeats_match_independent_complete_rescoring(self):
        histories, context, groups, losses = self.fixture
        self.assertEqual(self.result["verified_losses"], 12*6*5*200)
        self.assertEqual(self.result["failure_types"], {"timeout": 12})
        for r in (0, 1, 13, 31):
            if r == 0:
                expected = losses
            else:
                with patch.object(primary, "permute", side_effect=manual_shuffle(r)):
                    expected = primary.loss_matrix(histories, context, groups)[0]
            draw = self.result["draws"][r]
            self.assertEqual(draw["repeat"], r)
            for method in ("shuffled", "reject", "accept", "rollback"):
                curve = [fmean(x-y for path in histories
                               for x, y in zip(expected[method][path][g], losses["aligned"][path][g]))
                         for g in range(6)]
                self.assertEqual(draw[method]["curve_pp"], curve)
                self.assertAlmostEqual(draw[method]["g5_minus_g1_pp"], curve[5]-curve[1])
                self.assertAlmostEqual(draw[method]["g5_minus_g3_pp"], curve[5]-curve[3])

    def test_all_draws_preserve_retained_tables_and_partition(self):
        self.assertEqual(json.loads(json.dumps(self.result, allow_nan=False)), self.result)
        self.assertEqual(len(self.result["draws"]), 32)
        for row in self.result["draws"]:
            for method in repeat.METHODS:
                curve = row[method]["curve_pp"]
                self.assertEqual(curve[0], 0)
                self.assertEqual(curve[2], curve[3])
            for g in range(6):
                self.assertAlmostEqual(row["shuffled"]["curve_pp"][g],
                                       sum(row[k]["curve_pp"][g] for k in ("reject", "accept", "rollback")))
        self.assertGreater(len({r["shuffled"]["curve_pp"][5] for r in self.result["draws"]}), 1)
        for name, start in (("summary", 0), ("additional", 1)):
            values = [d["shuffled"]["g5_minus_g3_pp"] for d in self.result["draws"][start:]]
            stats = self.result[name]["shuffled"]["g5_minus_g3_pp"]
            self.assertEqual(stats["median_pp"], median(values))
            self.assertEqual(stats["range_pp"], [min(values), max(values)])
            self.assertEqual(stats["positive"], sum(x > 0 for x in values))
            self.assertEqual(stats["negative"], sum(x < 0 for x in values))
            self.assertEqual(stats["ties"], values.count(0))

    def test_cancellation_and_backoff_are_scored_before_group_pooling(self):
        spec = [3, 100, 1000, 2, 0, 1]
        examples = [((500, 0, 0), 50), ((500, 0, 0), -50), ((100, 0, 0), 60)]
        outcomes = {(500, 0, 0): {0: 1000}, (100, 0, 0): {0: 25, 1: -25}}
        table = repeat._compile(spec, examples, outcomes)
        # Supported tie blocks backoff for 500. The sparse cell for 100 pools.
        self.assertEqual(repeat._earn(table, [50, -50, 60], 2), [25, -25])
        self.assertEqual(repeat._earn(table, [50, -50, 60]), 0)
        self.assertEqual(repeat._earn(table, [50, 60, -50]), 1000)

    def test_changed_primary_cell_and_incomplete_inputs_fail(self):
        histories, context, groups, losses = self.fixture
        for name in ("reject", "shuffled", "aligned"):
            changed = deepcopy(losses)
            changed[name]["1"][5][199] += 1/16000
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Primary mismatch "+name):
                repeat.analyse(histories, context, groups, changed)
        with self.assertRaises(ValueError):
            repeat.analyse(histories, context[:-1], groups, losses)
        with self.assertRaises(ValueError):
            repeat.analyse(histories, context, groups[:-1], losses)


if __name__ == "__main__":
    unittest.main()
