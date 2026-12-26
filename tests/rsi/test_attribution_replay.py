"""Administrative checks cannot dispatch or silently omit an attempted slot."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from scripts.evidence_lab.replay_screening import preflight_attribution, CHECKS


class Replay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.folder = self.path/"calls"
        self.folder.mkdir()
        records = {}
        for i in range(60):
            data = str(i).encode()+b"\n"
            (self.folder/f"{i}.json").write_bytes(data)
            records[str(i)] = sha256(data).hexdigest()
        for key in ("cohort", "purged", "decisions", "results", "upgrades", "sensitivity", "dispatch"):
            (self.path/f"{key}.json").write_bytes(b"{}\n")
        lock = dict(receipts=records, dispatch=sha256(b"{}\n").hexdigest())
        (self.path/"locked.json").write_bytes(json.dumps(lock).encode())

    def test_sensitivity_included(self):
        self.assertTrue({"check_attribution", "run_attribution", "attribute_upgrades",
                         "stress_attribution", "screen_support"} <= set(CHECKS))
        preflight_attribution(self.path)
        (self.path/"sensitivity.json").unlink()
        with self.assertRaises(FileNotFoundError):
            preflight_attribution(self.path)

    def test_partial_and_mutated_receipts(self):
        failed = self.folder/"g5.pending"
        failed.touch()
        with self.assertRaisesRegex(ValueError, "pending"):
            preflight_attribution(self.path)
        failed.unlink()
        (self.folder/"1.json").write_bytes(b"2\n")
        with self.assertRaisesRegex(ValueError, "Changed receipt"):
            preflight_attribution(self.path)

    def test_changed_plan(self):
        (self.path/"dispatch.json").write_bytes(b"{ }\n")
        with self.assertRaisesRegex(ValueError, "Changed dispatch"):
            preflight_attribution(self.path)
