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

    def test_larger_intake_and_example_requirements(self):
        root = audit.HOME / "return-evidence"
        data = audit.packet(root)
        comparisons = data["comparisons.json"]
        with redirect_stdout(io.StringIO()):
            audit.intake(root, data)
            self.assertTrue(audit.teaching(root, data))
            self.assertTrue(audit.selection(root, data))
            with patch.dict(comparisons, persistence_possible=False), self.assertRaises(ValueError):
                audit.selection(root, data)
            change = comparisons["adjacent"]["paired4"]
            with patch.dict(change, changed=0), self.assertRaises(ValueError):
                audit.selection(root, data)
            block = comparisons["experience"][0]
            with patch.dict(block["counts"], other=7), self.assertRaises(ValueError):
                audit.selection(root, data)
            with patch.dict(comparisons, experience=[block] * 108), self.assertRaises(ValueError):
                audit.selection(root, data)
            with patch.dict(comparisons["gaps"]["shared"], sufficient=0), self.assertRaises(ValueError):
                audit.selection(root, data)

    def test_source_check_rejects_missing_groups(self):
        root = audit.HOME / "return-evidence"
        records = audit.packet(root)
        follow = audit.linked

        def altered(folder, name, pin):
            data = follow(folder, name, pin)
            if name == "sampling.json":
                data["sample"]["roles"]["title"]["retained_journals"] = 0
            return data

        with patch.object(audit, "linked", side_effect=altered), self.assertRaises(ValueError):
            audit.intake(root, records)

    def test_both_rounds_and_independent_checks(self):
        root = audit.HOME / "return-evidence"
        counts = dict(initial=dict(identical=12), shared=dict(identical=2))
        inputs = dict(keyword=counts, title=counts)
        for flag in (True, False):
            with patch.object(audit, "run", return_value=inputs) as run, redirect_stdout(io.StringIO()):
                self.assertEqual(audit.editing(root, flag), (216, 216, 5_116_605))
                calls = run.call_args_list
                scripts = [c.args[1] for c in calls]
                self.assertEqual([c.args[3] for c in calls if c.args[1] == "meter_reader.py"], ["one", "two"])
                self.assertEqual("read_effects.py" in scripts, flag)
                self.assertEqual("history_coverage.py" in scripts, flag)
                for name in ("read_signal.py", "read_information.py", "read_paired.py", "read_repeats.py",
                             "read_exchanges.py"):
                    self.assertEqual(scripts.count(name), 1)
                self.assertEqual(sum(c.kwargs.get("numpy", False) for c in calls), 2 * int(flag))
        with patch.object(audit, "run", return_value=inputs), redirect_stdout(io.StringIO()):
            with patch.dict(counts["initial"], identical=11), self.assertRaises(ValueError):
                audit.editing(root, False)
            with patch.dict(counts["shared"], identical=12), self.assertRaises(ValueError):
                audit.editing(root, False)
            sealed = audit.packet(root)
            with patch.object(audit, "packet", return_value=sealed):
                with patch.dict(sealed["information_results.lock"], grades=""), self.assertRaises(ValueError):
                    audit.editing(root, False)

    def test_bounds_exclude_claims_before_target_grading(self):
        root = audit.HOME / "return-evidence"
        seals = audit.packet(root)
        scoring = seals["results.lock"]
        record = audit.linked(root, "decisions.lock", scoring["decisions"])
        data = audit.linked(root, "opportunities.json", record["agreement"])
        reports = audit.linked(root, "estimates.json", scoring["public"]["estimates.json"])
        for panel in reports["panels"]:
            table = data["endpoints"][panel["endpoint"]]
            limits = table["limits"]
            tests = panel["tests"]
            audit.check_limits(tests, limits)
            self.assertEqual({k for k, d in limits.items() if not d["meets_minimum"] or d["reduced_high"] == 0},
                             {"J2_vs_shared", "L2_vs_shared", "N_vs_no_review_return"})
            self.assertFalse(panel["all_passed"]["judgment"])
            item = next(v for v in tests if v["name"] == "J2_vs_shared")
            self.assertLess(limits[item["name"]]["high"], 0.005)
            with patch.dict(item, estimate=0.005), self.assertRaisesRegex(ValueError, "outside"):
                audit.check_limits(tests, limits)
            with patch.dict(item["checks"], effect=True), self.assertRaisesRegex(ValueError, "Unattainable"):
                audit.check_limits(tests, limits)
            with patch.dict(limits["L2_vs_shared"], meets_minimum=True), self.assertRaises(ValueError):
                audit.check_limits(tests, limits)
