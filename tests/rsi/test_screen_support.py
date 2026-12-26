"""Compare the exact post hoc calculation with direct floating-point rule replay."""
from fractions import Fraction
from itertools import permutations
import json
from math import fsum
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.scientist.evidence_lab.governance_transfer import act
from scripts.evidence_lab import screen_support as study


class SupportTests(unittest.TestCase):
    def test_gate_boundary_and_action_types(self):
        raw = (-10000, 0, 0, 0)
        fitted = (-500, 0, 0, 0)
        gains = [Fraction(-1, 20), Fraction(1, 10), Fraction(0)]
        result = study.metrics(study.count(gains, [(raw, fitted)]))
        self.assertEqual(result["opportunities"], 6)
        self.assertEqual(result["action_changes"], 2)
        self.assertEqual(result["choice_changes"], 1)
        self.assertEqual(result["rollback_to_reject"], 1)
        self.assertEqual(result["regret_reduction_pp"], 0)
        self.assertEqual(study.metrics(study.count(gains, [(raw, raw)]))["action_changes"], 0)
        with self.assertRaisesRegex(ValueError, "tightening"):
            study.count(gains, [(fitted, raw)])
        with self.assertRaisesRegex(ValueError, "tightening"):
            study.count(gains, [(raw, (-500, 100, 0, 0))])
        with self.assertRaisesRegex(ValueError, "three families"):
            study.count(gains[:2], [(raw, fitted)])

    def test_g4_against_independent_action_enumeration(self):
        base = study.check.BASE
        rows = json.loads((base / "cohort.json").read_bytes())["rows"]
        self.assertEqual(len({r["family"] for r in rows}), len(rows))
        fits = [r for r in json.loads((base / "frozen.json").read_bytes())["fits"] if r["gen"] == 4]
        report = study.report()
        self.assertEqual((report["families"], report["paths"]), (18, 6))
        methods = ("Chi-Squared", "Log_Likelihood", "Odds_Ratio")
        self.assertEqual([(r["parent"], r["candidate"]) for r in report["directions"]],
                         list(permutations(methods, 2)))
        for result in report["directions"]:
            gains = [(r[result["candidate"]] - r[result["parent"]]) / r["positives"] for r in rows]
            actions = choices = 0
            values = []
            for path in fits:
                for x, y, z in permutations(gains, 3):
                    old = act(path["current"], x, y)
                    new = act(path["calibrated"]["rule"], x, y)
                    actions += old != new
                    choices += (old == "accept") != (new == "accept")
                    values.append(z * ((new == "accept") - (old == "accept")))
            self.assertEqual(actions, result["action_changes"])
            self.assertEqual(choices, result["choice_changes"])
            self.assertEqual(actions - choices, result["rollback_to_reject"])
            self.assertEqual(len(values), result["opportunities"])
            self.assertAlmostEqual(fsum(values) * 100 / len(values), result["regret_reduction_pp"])
        aggregate = study.verify()
        self.assertEqual((aggregate["opportunities"], aggregate["action_changes"],
                          aggregate["choice_changes"]), (176256, 29376, 1648))
        self.assertAlmostEqual(aggregate["regret_reduction_pp"], -0.007606745340843)

    def test_bad_or_missing_archive(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            with self.assertRaisesRegex(ValueError, "cohort.json"):
                study.verify(base)
            for name in study.PINS:
                original = (study.check.BASE / name).read_bytes()
                (base / name).write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "Changed input"):
                    study.verify(base)
                (base / name).write_bytes(original)
            with self.assertRaisesRegex(ValueError, "support.json"):
                study.verify(base)
            report = study.report(base)
            report["aggregate"]["action_changes"] += 1
            (base / "support.json").write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "action_changes"):
                study.verify(base)
