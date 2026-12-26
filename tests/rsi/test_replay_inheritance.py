"""Exercise the archive boundary with fabricated counts, hashes and no study inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import replay_inheritance as module


class Offline(TestCase):
    def test_cross_validation(self):
        value = dict(pairs=30, donor_slots=78, verified_intervals=12, verified_cells=21600,
                     decisions_sha256="x", max_abs_error=0)
        with patch.object(module, "evaluate", return_value=dict(pairs=30)), \
                patch.object(module.check_inheritance_transfer, "verify", return_value=value), \
                patch.object(module.check_inheritance_ledger, "verify",
                             return_value=dict(verified_transitions=120, decisions_sha256="x", failed_slots={})), \
                patch.object(module, "sensitivity", return_value="y"):
            self.assertEqual(module.replay()["cells"], 21600)
            for name in ("pairs", "donor_slots", "verified_intervals", "verified_cells", "decisions_sha256"):
                with patch.dict(value, {name: 1}), self.assertRaisesRegex(ValueError, "Conflicting"):
                    module.replay()

    def test_diagnostics_cannot_be_retrofitted(self):
        with TemporaryDirectory() as tmp, patch.object(module.study, "validate"), \
                patch.object(module, "inputs", return_value={"test": "a"}):
            base = Path(tmp)
            module.freeze(base)
            with self.assertRaisesRegex(ValueError, "Cannot"):
                module.freeze(base)
            with patch.object(module, "inputs", return_value={"test": "b"}):
                with self.assertRaisesRegex(ValueError, "Changed"):
                    module.sensitivity(base)

    def test_files_cover_both_diagnostics(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for f in ("analysis.json", "axes.md"):
                (root/f).write_bytes(b"sample")
            hashes = module.inputs(root)
            self.assertEqual(set(hashes), {"analysis.json", "axes.md", "replay_inheritance.py",
                                          "inheritance_axes.py", "inheritance_offers.py"})
            self.assertTrue(all(len(x) == 64 for x in hashes.values()))
