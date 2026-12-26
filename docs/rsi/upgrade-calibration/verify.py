"""Tests for reproducibility, decision timing, isolation and descriptive bounds."""
import hashlib
import json
from pathlib import Path
import unittest

import check as c
from extract import project


BASE = Path(__file__).resolve().parent
SLICE = "06ecc0db5d1fe81e76f59df156553d1761cc1a80084d2130f5b8edb9b80132b7"
REPORT = "e54e17d619ef4237da9052cf01dafd8f9d3efdeb50213c58804cc0e6916f3ed4"


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((BASE / "slice.json").read_bytes())
        cls.report = c.run(cls.data)

    def test_projection(self):
        toy = {a: {str(j): list(range(60)) for j in range(1, 31)}
               for a in ("parent", *c.ARMS, "unused")}
        for group in project(toy).values():
            self.assertEqual(len(group), 24)
            self.assertEqual(set(map(tuple, group.values())), {tuple(range(50))})
        self.assertEqual(set(project(toy)), {"parent", *c.ARMS})

    def test_input(self):
        digest = hashlib.sha256((BASE / "slice.json").read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(digest.hexdigest(), SLICE)

    def test_replay(self):
        encoded = (json.dumps(self.report, sort_keys=True, indent=2) + "\n").encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), REPORT)
        self.assertEqual(json.loads((BASE / "report.json").read_bytes()), self.report)

    def test_bad_columns(self):
        x = json.loads(json.dumps(self.data["topics"]))
        x["parent"]["1"].append(1)
        with self.assertRaises(ValueError):
            c.prepare(x)

    def test_bad_packets(self):
        x = json.loads(json.dumps(self.data["topics"]))
        x["paired"]["25"] = x["paired"]["1"]
        with self.assertRaises(ValueError):
            c.prepare(x)

    def test_all_folds(self):
        rows, _ = c.prepare(self.data["topics"])
        for p in c.PATHS:
            for t in c.TRIPLES:
                stripped = {idx: v for idx, v in rows.items() if idx[0] != p and idx[1] != t}
                training = c.train_fold(stripped, p, t)
                self.assertEqual(sum(map(len, training.values())), 594)
                self.assertEqual(training, c.train_fold(rows, p, t))
                self.assertTrue(all(q != r for q, r in c.rotate(c.PATHS, p).items()))
                self.assertTrue(all(q != r for q, r in c.rotate(c.TRIPLES, t).items()))

    def test_payoff(self):
        self.assertEqual(c.gain("reject", -1, 1, 8), 1)
        self.assertEqual(c.gain("reject", -1, 2, -8), -6)
        self.assertEqual(c.gain("accept", 1, 30, -7), 7)
        self.assertEqual(c.gain("rollback", 1, -10, -7), -7)
        self.assertEqual(c.context(1, 0, -8), c.context(1, 0, 2))

    def test_threshold_support_backoff(self):
        state = c.context(1, -2, 0)
        spec = [1, 10, 10, 2, 100, 1]
        cells = c.decision_table(spec, [(state, 100, 1), (c.context(-1, -1, 0), 100, -1)])
        v = {n: (a, b, d) for n, a, b, d in c.variants(state, spec, cells)}
        self.assertEqual(v["original"], (100, True, False))
        self.assertEqual(v["constant_zero"], (100, True, True))
        self.assertEqual(v["signed_zero"], (0, True, False))
        self.assertEqual(v["minimal_zero"], (100, True, True))
        spec[-1] = 0
        self.assertEqual(next(c.variants(state, spec, cells))[1:], (0, False, False))

    def test_four_se_bound(self):
        for k in range(1, 13):
            gains = {(p, t, i): 50 if p <= k else 0 for p in c.PATHS
                     for t in c.TRIPLES for i in range(6)}
            d = c.dependence(gains)
            self.assertAlmostEqual(d["lower_pp"], d["upper_on_lower_pp"])
            self.assertEqual(d["lower_pp"] > 0, k >= 8)

    def test_checks_from_independent_counts(self):
        for label, switches, totals, stability in [
            ("topics", [62, 94, 61], [237.5, -318.75, 562.5],
             [(87,73,138), (42,34,19), (4,13,22)]),
            ("evidence", [188, 104, 57], [-1287.5, -825, 200],
             [(91,65,74), (48,46,51), (21,22,14)])]:
            v = self.report[label]
            for i, b in enumerate(c.BRANCHES):
                stats = v["methods"]["original_zero/G5"]["branches"][b]
                self.assertEqual(stats["switches"], switches[i])
                self.assertEqual(stats["sum_bp"], totals[i])
                self.assertEqual(tuple(v["stability"][b][k] for k in ("alike","opposed","zero")), stability[i])

    def test_observed_vs_artificial(self):
        for corpus in self.report.values():
            self.assertEqual(len(corpus["methods"]), 54)
            for name, m in corpus["methods"].items():
                self.assertEqual(sum(r["n"] for r in m["branches"].values()), 720)
                if m["artificial"]:
                    self.assertNotIn("saving_pp", m)
                    if name.startswith("constant_zero"):
                        for b in m["branches"].values():
                            self.assertEqual(b["switches"], b["support"])
                else:
                    s = sum(b["sum_bp"] for b in m["branches"].values())
                    self.assertAlmostEqual(m["saving_pp"], s / 144000)
                    if m["upper_on_lower_pp"] is not None:
                        self.assertLessEqual(m["lower_pp"], m["upper_on_lower_pp"] + 1e-12)


if __name__ == "__main__":
    unittest.main()
