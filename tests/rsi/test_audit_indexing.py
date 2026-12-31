"""Release checks use only public numbers. No client or article access."""
from contextlib import redirect_stdout
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.rsi.evaluation import audit_indexing as audit


class ReadPublishedRecords(unittest.TestCase):
    def test_wrong_file_wrong_line_ending_and_missing_file(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            ok = b"one\n"
            key = hashlib.sha256(ok).hexdigest()
            item = root / "number"
            for name in ("number", "../number", "nested/number", str(item)):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    audit.checked(root, name, key)
            item.write_bytes(ok)
            self.assertEqual(audit.checked(root, item.name, key), ok)
            with self.assertRaises(ValueError):
                audit.checked(root, str(item), key)
            item.write_bytes(b"one\r\n")
            with self.assertRaisesRegex(ValueError, "LF endings"):
                audit.checked(root, item.name, key)

    def test_ledger_includes_failures_and_does_not_add_subtotals(self):
        data = dict(input_tokens=10, output_tokens=5, total_tokens=15,
                    cached_input_tokens=9, reasoning_output_tokens=4)
        body = {"aggregate": dict(n=3, response_status=dict(valid=2, failed_delivery=1),
                                  measured=data, missing=dict.fromkeys(data, 0))}
        self.assertEqual(audit.charges(body), (3, 2, 15))
        for changed in (dict(cached_input_tokens=11), dict(reasoning_output_tokens=6),
                        dict(total_tokens=28), dict(output_tokens=5.0), dict(input_tokens=-1)):
            with self.subTest(**changed), patch.dict(data, changed), self.assertRaises(ValueError):
                audit.charges(body)
        with patch.dict(body["aggregate"]["missing"], total_tokens=1), self.assertRaises(ValueError):
            audit.charges(body)
        with patch.dict(body["aggregate"], n=2), self.assertRaises(ValueError):
            audit.charges(body)
        with patch.dict(body["aggregate"], response_status={"ignored": 3}), self.assertRaises(ValueError):
            audit.charges(body)

    def test_recompute_failed_screen(self):
        root = audit.HOME / "common-edit"
        readings = audit.packet(root)
        with redirect_stdout(io.StringIO()):
            audit.first_screen(root)
        counts = readings["return_counts.json"]
        rows = readings["training.json"]["teaching"]["opportunities"]
        with patch.object(audit, "packet", return_value=readings), redirect_stdout(io.StringIO()):
            with patch.dict(counts, calls=1), self.assertRaises(ValueError):
                audit.first_screen(root)
            with patch.dict(counts, rounds=counts["rounds"][:-1]), self.assertRaises(ValueError):
                audit.first_screen(root)
            with patch.dict(rows, harmful_return=[6, 3]), self.assertRaises(ValueError):
                audit.first_screen(root)
            with patch.dict(counts["units"], chosen_loss=[2, 2, 1]), self.assertRaises(ValueError):
                audit.first_screen(root)

    def test_refuse_outputs_after_an_ineligible_intake(self):
        data = audit.packet(audit.HOME / "common-edit")
        with tempfile.TemporaryDirectory() as work, redirect_stdout(io.StringIO()):
            root = Path(work).resolve()
            self.assertFalse(audit.teaching(root, data))
            (root / "results.lock").touch()
            with self.assertRaisesRegex(ValueError, "Unexpected continuation"):
                audit.teaching(root, data)

    def test_success_requires_six_pairs_and_three_groups(self):
        screen = audit.packet(audit.HOME / "common-edit")
        report = screen["training.json"]
        report.update(eligible=True, unmet=[])
        row = report["teaching"]["opportunities"]
        with tempfile.TemporaryDirectory() as work, redirect_stdout(io.StringIO()):
            root = Path(work).resolve()
            for counts in ([5, 3], [6, 2], [6, 7], [6, 0]):
                with patch.dict(row, harmful_return=counts), self.assertRaises(ValueError):
                    audit.teaching(root, screen)
            row["harmful_return"] = [6, 3]
            self.assertTrue(audit.teaching(root, screen))

    def test_default_readback_skips_resampling(self):
        root = audit.HOME / "curation-adaptation"
        for flag in (False, True):
            with self.subTest(resample=flag), patch.object(audit, "run") as run, redirect_stdout(io.StringIO()):
                self.assertEqual(audit.decision_review(root, flag), (156, 153, 2_790_030))
                scripts = [call.args[1] for call in run.call_args_list]
                self.assertEqual("verify_inference.py" in scripts, flag)
                self.assertIn("verify_usage.py", scripts)
                self.assertIn("delayed_checks.py", scripts)
