"""Refuse damaged or incomplete releases before starting any analysis."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import replay_screening as audit, check_directed, screen_threshold


class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        space = TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.path = base = Path(space.name)
        for directory, n in ((base, 60), (base / "governance", 42)):
            (directory / "calls").mkdir(parents=True)
            for i in range(n):
                (directory / "calls" / f"{i}.json").write_bytes(b"{}")
            h = sha256(b"{}").hexdigest()
            data = {"calls": {str(i): h for i in range(n)}, "dispatch" if n == 60 else "plan": h}
            (directory / "dispatch.json").write_bytes(b"{}")
            (directory / "locked.json").write_text(json.dumps(data), encoding="utf8")
        (base / "external").mkdir()
        for name in ("results.json", "active_results.json", "sensitivity.json", "diagnostic.json",
                     "external/cohorts.json", "external/directed.json", "governance/results.json",
                     "governance/threshold.json"):
            (base / name).write_bytes(b"{}")

    def test_freeze(self):
        audit.preflight(self.path)
        (self.path / "governance/calls/3.json").write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "Receipt"):
            audit.preflight(self.path)

    def test_sealed_results_required(self):
        (self.path / "external/directed.json").unlink()
        with self.assertRaises(FileNotFoundError):
            audit.preflight(self.path)

    def test_partial_receipt(self):
        (self.path / "calls/10.pending").touch()
        with self.assertRaisesRegex(ValueError, "pending"):
            audit.preflight(self.path)

    def test_dispatch(self):
        (self.path / "dispatch.json").write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "manifest"):
            audit.preflight(self.path)

    @patch("scripts.evidence_lab.replay_screening.subprocess.run")
    def test_no_user_supplied_commands(self, call):
        with self.assertRaises(ValueError):
            audit.verify("screen_trials --collect")
        call.assert_not_called()
        call.return_value.returncode = 0
        for name in audit.CHECKS:
            audit.verify(name)
            cmd = call.call_args.args[0]
            self.assertEqual(cmd[-1], "scripts.evidence_lab." + name)
            self.assertNotIn("--collect", cmd)
            self.assertNotIn("--write", cmd)


class CrossPlatformChecks(unittest.TestCase):
    def test_one_step_only_for_standard_error(self):
        from math import nextafter
        x = 1.9266719704249382
        y = nextafter(x, 2.)
        self.assertEqual(check_directed.compare({"a": [{"se": x}]}, {"a": [{"se": y}]}), 1)
        with self.assertRaises(ValueError):
            check_directed.compare({"se": x}, {"se": nextafter(y, 2.)})
        with self.assertRaises(ValueError):
            check_directed.compare({"pp": x}, {"pp": y})

    def test_structural_and_nonfinite_changes(self):
        for a, b in ((True, 1), (1, 2), ([], [1]), ({"se": 1}, {}), ("accept", "reject"),
                     (float("inf"), float("inf")), (1., float("nan"))):
            with self.assertRaises(ValueError):
                check_directed.compare(a, b)

    def test_first_threshold_ablation(self):
        p = dict(gate=-10000, audit=100, carry=45, penalty=4)
        v = screen_threshold.variants(p)
        self.assertEqual(v["restore_first"], dict(p, gate=0))
        self.assertEqual(v["change_first_only"], dict(v["initial"], gate=-10000))
        self.assertEqual(p["gate"], -10000)
        for name, rule in v.items():
            outcome = screen_threshold.estimate([-.2, 0, .4, .03], rule)
            self.assertEqual(sum(outcome["actions"].values()), 24)
            self.assertAlmostEqual(sum(outcome["costs"].values()), outcome["regret"])
            if name == "observed":
                self.assertEqual(outcome["actions"].get("reject", 0), 0)
