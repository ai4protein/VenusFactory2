"""Synthetic checks only. The scoring module runs with in-memory stand-ins."""

from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from random import Random
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def _local(name):
    spec = spec_from_file_location("_synthetic_" + name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


curves = _local("check_curves")


def _evaluator():
    # No imports from collection, delivery or the model project. Supply
    # scoring.py with an in-memory expression wrapper and arithmetic only.
    class Rule:
        def __init__(self, data):
            self.data = data

        def to_data(self):
            return self.data

    def cases(rule, memory, targets, mode):
        return curves.independent(rule.data, memory, targets, mode)

    def need(ok):
        if not ok:
            raise AssertionError("Invalid synthetic fixture")

    compare = SimpleNamespace(ARMS=("paired", "permuted", "unaided"),
                              FIXED=("own", "recent", "shrink"), SCALE=43200,
                              Program=Rule, DEFAULT=Rule(dict(offer="c", restore="d")),
                              rows=lambda block, n: tuple(map(tuple, block)),
                              batches=lambda rows: [(rows[:6], rows[6:])], cases=cases)
    frame = SimpleNamespace(need=need, cost=lambda p, z: z*(120-p)**2 + (3-z)*p**2)
    with patch.dict(sys.modules, {"compare": compare, "frame": frame}):
        return _local("scoring").evaluate


def _inputs():
    rng = Random(372)
    held = {k: [[[rng.randrange(4) for _ in range(4)] for _ in range(12)]
                for _ in range(20)] for k in ("title", "access")}
    records = []
    start = dict(offer="c", restore="d")
    first = dict(offer="x", restore=0)
    second = dict(offer="y", restore=1)
    for line in range(3):
        for arm in ("paired", "permuted", "unaided"):
            last = {"paired": ("m", "bias", ["sub", "wrong", "miss"])[line],
                    "permuted": 0, "unaided": 1}[arm]
            final = dict(offer=["div", "y", 2], restore=last)
            entries = [("adopt", first, first, 2),
                       ("failed", None, first, 2),
                       ("return", second, start, 1),
                       ("hold", second, start, 1) if arm == "unaided"
                       else ("adopt", final, final, 2)]
            updates = [dict(choice=act, submitted=offer, active=rule, depth=depth)
                       for act, offer, rule, depth in entries]
            records.append(dict(line=line, arm=arm, start=start, updates=updates))
    return records, held


class TestCurves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.held = _inputs()
        cls.expected = _evaluator()(cls.records, cls.held, 20)

    def test_full_recomputation(self):
        report = self.expected["title"]["results"]["recent"]
        self.assertGreater(report["diagnostics"]["shuffled"]["predictions_changed"], 0)
        self.assertEqual(report["contrasts"]["content"]["repeat"], 32)
        self.assertTrue(curves.check_curves(self.records, self.held, self.expected))

    def test_reject_changed_stack(self):
        records = deepcopy(self.records)
        records[0]["updates"][2]["choice"] = "hold"
        with self.assertRaisesRegex(ValueError, "active"):
            curves.check_curves(records, self.held, self.expected)

    def test_reject_altered_statistics(self):
        # Rebuild one mode and compare each corrupted field against it.
        from functools import cache
        import json

        tracks, _ = curves._programs(self.records)
        groups = [tuple(map(tuple, block)) for block in self.held["title"]]

        @cache
        def panel(key, mode, group):
            return curves._panel(json.loads(key), mode, group)

        rebuilt = curves._mode("recent", tracks, groups, panel, curves._inference(20))
        result = self.expected["title"]["results"]["recent"]
        curves._match(result, rebuilt, "recent")
        for path in [("profiles", "paired", 1, "counts", "decisions"),
                     ("contrasts", "content", "interval", 1),
                     ("contrasts", "versus_smooth", "sums", 12),
                     ("diagnostics", "shuffled", "predictions_changed"),
                     ("forecast_disagreements", "permuted"), ("passed",)]:
            with self.subTest(path=path):
                altered = deepcopy(result)
                parent = altered
                for field in path[:-1]:
                    parent = parent[field]
                if path[-1] == "passed":
                    parent["passed"] = not parent["passed"]
                else:
                    parent[path[-1]] += 1
                with self.assertRaisesRegex(ValueError, "/".join(map(str, path))):
                    curves._match(altered, rebuilt, "recent")

    def test_corrupt_approval(self):
        answers = deepcopy(self.expected)
        answers["title"]["approvals"][0]["actions"][1]["regret"] += 0.5
        with self.assertRaisesRegex(ValueError, "regret"):
            curves.check_curves(self.records, self.held, answers)


if __name__ == "__main__":
    unittest.main()
