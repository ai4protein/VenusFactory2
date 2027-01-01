"""Read only the offline decision studies. No article archive, API credentials or GPU required."""
from copy import deepcopy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.rsi.evaluation import audit_coverage as audit


class ReadEvidence(TestCase):
    def test_local_input_and_line_endings(self):
        with TemporaryDirectory() as work:
            direct = Path(work).resolve()
            p = direct/"tiny"
            data = b'{"version":1}\n'
            pin = hashlib.sha256(data).hexdigest()
            p.write_bytes(data)
            self.assertEqual(audit.content(direct, p.name, pin), {"version": 1})
            for bad in ("", "../tiny", str(p), "sub/tiny", "removed"):
                with self.assertRaises(ValueError):
                    audit.content(direct, bad, pin)
            p.write_bytes(data.replace(b"\n", b"\r\n"))
            with self.assertRaisesRegex(ValueError, "LF"):
                audit.content(direct, p.name, pin)

    def test_uniform_and_mixed_journals(self):
        starts = [{"known": row} for row in [[0]*4, [1]*4, [1, 0, 0, 0], [0, 1, 0, 0]]]
        ends = [[0]*4, [1]*4, [1, 0, 0, 1], [0, 0, 0, 0]]
        self.assertEqual(audit.flag_counts(starts, ends), (1, 1, 2, 2, 6, 6))
        for invalid in (ends[:-1], ends[:-1]+[[0]*5], ends[:-1]+[[0, 0, 0, True]],
                        ends[:-1]+[[0, 0, 0, -1]]):
            with self.assertRaises(ValueError):
                audit.flag_counts(starts, invalid)
        with self.assertRaises(ValueError):
            audit.flag_counts([], [])

    def test_total_opportunities(self):
        data = audit.content(audit.LATER, "usage.json", audit.USAGE)
        checked = audit.budget(data)
        self.assertEqual(checked["n"], 156)
        self.assertEqual(checked["valid"]+checked["invalid"], 156)
        for group in (None, "arms", "generations", "cells"):
            for field in ("n", "valid", "invalid", "total_tokens", "missing", "subtotal"):
                altered = deepcopy(data)
                row = altered["aggregate"] if group is None else next(iter(altered[group].values()))
                if field == "total_tokens":
                    row["total"][field] += 1
                elif field == "missing":
                    row[field]["total_tokens"] = 1
                elif field == "subtotal":
                    row["total"].update(input_tokens=20, cached_input_tokens=21)
                else:
                    row[field] += 1
                with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                    audit.budget(altered)
        missing = deepcopy(data)
        missing["cells"].pop("paired_g2")
        with self.assertRaises(ValueError):
            audit.budget(missing)

    def test_usage_detects_balanced_transfers_between_rows(self):
        original = audit.content(audit.LATER, "usage.json", audit.USAGE)
        for kind, first, second in (("arms", "paired", "displaced"), ("generations", "2", "3"),
                                    ("cells", "paired_g2", "displaced_g2")):
            altered = deepcopy(original)
            rows = altered[kind]
            for label, sign in ((first, 1), (second, -1)):
                for group in ("total", "measured"):
                    for field in ("total_tokens", "input_tokens"):
                        rows[label][group][field] += sign
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                audit.budget(altered)

    def test_summary_does_not_request_expensive_checks(self):
        for flags in ([], ["--paths"], ["--resample"], ["--paths", "--resample"]):
            with patch.object(audit, "execute") as execute, redirect_stdout(io.StringIO()):
                audit.main(flags)
            calls = {c.args[1]: c for c in execute.call_args_list}
            self.assertEqual(len(calls), len(execute.call_args_list))
            self.assertIn("check_sample.py", calls)
            self.assertIn("check_deposit.py", calls)
            self.assertIn("check_coverage.py", calls)
            self.assertIn("check_deposit_results.py", calls)
            self.assertEqual("verify_access_score.py" in calls, "--paths" in flags)
            self.assertEqual("--packets" in calls["check_public_access.py"].args, "--paths" in flags)
            for name in ("check_access_parts.py", "check_error_cost.py"):
                self.assertEqual("--paths" in calls[name].args, "--paths" in flags)
            for name in ("verify_access_statistics.py", "check_attainable.py"):
                self.assertEqual("--resample" in calls[name].args, "--resample" in flags)
                self.assertEqual(calls[name].kwargs["numpy"], "--resample" in flags)

    def test_external_has_no_writing_budget(self):
        plan = audit.content(audit.EXTERNAL, "transfer.lock", "b16ef65ac632bbd7f5151142a6ba9444348512a8af259c4e794bda65673449a7")
        self.assertEqual((plan["slots"], plan["writing"]), (0, audit.CLIENT))
        entry = audit.content(audit.EXTERNAL, "statistics.lock", audit.DEPOSIT)
        self.assertEqual(entry["primary"], audit.STATISTICS)

    def test_error_propagates(self):
        with patch.object(audit, "execute", side_effect=subprocess.CalledProcessError(1, "check")):
            with self.assertRaises(subprocess.CalledProcessError):
                audit.main([])

    def test_summary_on_public_data(self):
        result = self.run_cli("audit_coverage.py")
        self.assertIn("Public checks passed", result)
        self.assertIn("Journals with no, all or mixed flags link 74 67 2", result)
        self.assertIn("Later flags differing from first link 5 of 572", result)
        self.assertIn("Journals with no, all or mixed flags supplements 6 24 52", result)
        self.assertIn("Journals with no, all or mixed flags text 48 39 46", result)
        self.assertEqual(result.count("Condition, attempts, valid, tokens "), 4)
        self.assertIn("Writing attempts, valid, invalid, measured tokens 156 ", result)

    @staticmethod
    def run_cli(filename, *args, expected=0):
        cmd = [sys.executable, "-B", "-S", "-W", "error", "-X", "utf8",
               str(audit.ROOT/"scripts"/"rsi"/"evaluation"/filename), *args]
        run = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             check=False, encoding="utf-8", timeout=240)
        if run.returncode != expected:
            raise AssertionError((run.returncode, run.stderr[-1000:]))
        return run.stdout if expected == 0 else run.stderr

    def test_review_evidence(self):
        for task in ("supplements", "text", "link"):
            result = self.run_cli("trace_coverage.py", task, "--json")
            data = json.loads(result)
            self.assertEqual((data["task"], data["generation"], data["block"], data["journal"]), (task, 5, 0, 0))
            self.assertEqual(len(data["steps"]), 4)
            self.assertEqual(len(data["numerical"]), 64)
            for t, row in enumerate(data["steps"], 1):
                before, after = row["before"], row["after"]
                self.assertEqual(len(before["known"]), t)
                self.assertNotIn("observed", before)
                self.assertEqual(len(after["observed"]), 1 if t < 4 else 4)
                self.assertEqual(set(before["choices"]), set(after["final_costs"]))
                self.assertEqual(after["final_costs"][before["action"]]*4, data["losses"]["E"])
        human = self.run_cli("trace_coverage.py", "text", "--block", "11", "--arm", "displaced", "--generation",
                             "3", "--review", "common")
        self.assertIn("Mean common-menu Brier loss", human)
        self.assertIn("Journal path SHA-256", human)

    def test_predeclared_search(self):
        result = self.run_cli("trace_coverage.py", "text", "--find", "wrong_install", "--json")
        data = json.loads(result)
        self.assertEqual((data["journal"], data["block"], data["match"]), (0, 0, 2))
        self.assertIn(data["requested"], data["steps"][data["match"]-1]["after"]["mistakes"])

    def test_invalid_request(self):
        for opts in (["--journal", "-1"], ["--journal", "82"], ["--find", "wrong_return", "--block", "2"],
                     ["--generation", "0"], ["--block", "12"], ["--review", "unknown"]):
            self.assertIn("error:", self.run_cli("trace_coverage.py", "supplements", *opts, expected=2))
