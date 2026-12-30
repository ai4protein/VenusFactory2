"""Held analysis, separation failures, and retention under a deliberately small mock study."""

from copy import deepcopy
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import adjudicate as release
import contrasts
from decisions import World
from experience import ARMS
from readout import histories, surface
from test_crosscheck import numerical
from test_findings import demo_data
from test_readout import spec
from transport import digest, pack
import write_rules


class Submission(TestCase):
    def test_separation(self):
        state = {"example": [1, 2]}
        trial = dict(
            choices="bound",
            matrix_pages_suppressed=12,
            payload=digest(pack(state)),
            sequences=24,
            identical=True,
        )
        release.isolation("bound", trial, 3, state)
        for k, v in (
            ("choices", "different"),
            ("identical", 1),
            ("payload", digest(pack({}))),
            ("sequences", 23),
            ("matrix_pages_suppressed", 8),
        ):
            with self.assertRaises(ValueError):
                release.isolation("bound", {**trial, k: v}, 3, state)

    def test_verify_never_repairs(self):
        with TemporaryDirectory() as folder:
            f = Path(folder) / "test"
            val = {"n": 2}
            with self.assertRaises(ValueError):
                release.retain(f, val, False)
            self.assertFalse(f.exists())
            seal = release.retain(f, val, True)
            self.assertEqual(seal, release.retain(f, val, False))
            for mode in (False, True):
                with self.assertRaises(ValueError):
                    release.retain(f, {"n": 3}, mode)
            self.assertEqual(f.read_bytes(), pack(val))
        files = release.outputs()
        self.assertEqual(len(files), 30)
        self.assertEqual(len(set(files)), len(files))

    @skipUnless(find_spec("numpy"), "Whole analysis requires the numerical suite")
    def test_accounting(self):
        x, y, beta = numerical()
        seen = {j: (a, b[:4] if j >= 8 else b) for j, (a, b) in y.items()}
        groups = spec()
        world = World(surface(x, seen, beta, groups), groups)
        logs = demo_data()[2]
        for row in logs:
            row["case"] = write_rules.case(row["block"], row["arm"], row["generation"])
        offers = histories({"logs": logs, "accounting": {"advance": True}})
        self.assertEqual(set(offers), {(b, a) for b in range(8) for a in ARMS})
        raw = json.loads(pack(world.trajectory(offers[0, ARMS[0]])))
        common = json.loads(pack(world.base()))
        extra = {8: {"publishers": [None]}, 9: {"publishers": [1, 3]}, 10: {"publishers": [3]}}
        with patch.object(contrasts, "REPLICATES", 134):
            values = release.adjudicate(
                x, y, beta, groups, common, logs, offers, lambda b, a: raw, extra
            )
        self.assertEqual(len(values), 30)
        exported = json.loads(pack(values))
        refs, books, diagnostics, publish, table, checks = exported[-6:]
        self.assertEqual(refs["order"], [8, 9, 10])
        self.assertFalse(table["decision"]["sustained"])
        self.assertEqual(checks["scored"], 72)
        self.assertEqual(len(table["contrasts"]), 53)
        self.assertEqual(publish["unknown"], [8])
        self.assertEqual(books["absent"]["native"][3]["events"]["failed"], 24)
        for k in ("approval", "native", "adapted"):
            bad = deepcopy(diagnostics)
            bad["arms"]["matched"]["all"][k][1] += 1
            with self.assertRaises(ValueError):
                release.reconcile(bad, books, 3)
        corrupt = deepcopy(books)
        corrupt["absent"]["native"][3]["events"]["failed"] -= 1
        with self.assertRaises(ValueError):
            release.reconcile(diagnostics, corrupt, 3)
