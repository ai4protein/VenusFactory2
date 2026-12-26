"""Integration tests for the single-year calibration estimates."""
import unittest

from scripts.evidence_lab import screen_calibrate as study


def fixtures():
    rows = []
    for i in range(8):
        rows.append({"family": str(i), "positives": 10, "parent": 4, "Chi-Squared": 4+i%4,
                     "Log_Likelihood": 3+i%2, "Odds_Ratio": 6-i%5})
    raw = {"gate": -10000, "audit": 0, "carry": 50, "penalty": 0}
    fits = [{"chain": c, "gen": g, "current": raw, "calibrated": {"rule": raw if g == 1 else dict(raw, gate=0)},
             "simple": {"rule": raw}} for c in range(1, 7) for g in range(1, 5)]
    return rows, fits


class EstimationTest(unittest.TestCase):
    def test_first_generation_and_counts(self):
        rows, fits = fixtures()
        result = study.annual(rows, fits)
        self.assertEqual(len(result["families"]), 8)
        first, *_, last = result["generations"]
        self.assertEqual(first["costs"]["changed"], 0)
        self.assertEqual(first["difference"]["raw"]["pp"], 0.)
        self.assertEqual(last["costs"]["opportunities"], 6*3*8*7*6)
        self.assertEqual(last["difference"]["zero"]["adjusted"], [0., 0.])
        self.assertAlmostEqual(last["costs"]["avoided"] - last["costs"]["missed"],
                               last["difference"]["raw"]["pp"])
        self.assertEqual({k for k, v in last["difference"].items() if "adjusted" in v}, {"raw", "zero"})

    def test_replication_within_family_does_not_inflate_sample(self):
        rows, fits = fixtures()
        a = study.annual(rows, fits)
        b = study.annual(rows+[rows[0]], fits)
        self.assertEqual(a["generations"], b["generations"])

    def test_insufficient_sample(self):
        rows, fits = fixtures()
        self.assertEqual(study.annual(rows[:5], fits)["failure"], "insufficient_families")
