"""Exercise schema creation and the previous collision without network or a client."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import preflight
import issue


class SchemaCheck(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.home = Path(space.name).resolve()
        self.inside = self.home/"corpus"
        self.methods = self.home/"methods"
        self.outside = self.home/"scratch"
        for p in (self.methods, self.inside, self.outside):
            p.mkdir()
        self.delivery = issue.client.runtime().delivery
        self.gate = SimpleNamespace(tmp=self.outside, turns=0, started=set(), allowed=set(),
                                    directory=self.inside/"ledger")

    def run_check(self, folder):
        with patch.dict(os.environ, {"VF2_REVIEW_SCRATCH": str(folder)}), \
                patch.object(tempfile, "tempdir", str(folder)), \
                patch.object(issue.limited.subprocess, "Popen", side_effect=AssertionError("No process")):
            preflight.check(self.gate, self.delivery, issue.h.w.p.FIELDS, (self.methods, self.inside))

    def test_write_and_read_then_discard(self):
        with patch.object(self.delivery, "_save", wraps=self.delivery._save) as save:
            self.run_check(self.outside)
            self.assertEqual(save.call_count, 1)
            self.assertEqual(save.call_args.args[0].name, "schema.json")
        self.assertFalse(self.gate.directory.exists())
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_overlap_in_both_directions(self):
        nested = self.inside/"temporary"
        nested.mkdir()
        for path in (self.methods, self.inside, self.home, nested):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Separate temporary"):
                self.run_check(path)
        self.assertFalse(self.gate.directory.exists())

    def test_policy_rejects_previous_location(self):
        policy = issue.h.boundary([], root=self.inside/"archive")
        for base in (issue.client.a.BASE, self.inside):
            path = base/"temporary"/"schema.json"
            self.assertRaises(PermissionError, policy, "open", (str(path), "wb", os.O_WRONLY | os.O_CREAT))
            self.assertRaises(ValueError, preflight.location, base, (base,))

    def test_directory_mismatch(self):
        self.gate.tmp = self.methods
        self.assertRaisesRegex(ValueError, "Different temporary", self.run_check, self.outside)

    def test_failed_or_incorrect_schema_leaves_no_reservation(self):
        def wrong(path, data):
            path.write_bytes(b"{}")
        for error, action in ((PermissionError, PermissionError()), (ValueError, wrong)):
            with patch.object(self.delivery, "_save", side_effect=action):
                self.assertRaises(error, self.run_check, self.outside)
            self.assertFalse(self.gate.directory.exists())
            self.assertEqual(list(self.outside.iterdir()), [])

    def test_never_probe_after_reservation(self):
        self.gate.directory.mkdir()
        self.assertRaisesRegex(ValueError, "resume", self.run_check, self.outside)
        self.assertEqual(list(self.gate.directory.iterdir()), [])
