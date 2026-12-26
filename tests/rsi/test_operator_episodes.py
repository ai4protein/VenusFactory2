"""Historical development checks and wholly synthetic external allocation tests."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.evidence_lab import operator_episodes as op


def order(name, values, *fields):
    prefix = "|".join([f"vf-operator-{name}-v1", *map(str, fields)])+"|"
    return sorted(values, key=lambda v: sha256((prefix+str(v)).encode("ascii")).hexdigest())


def synthetic(n=300):
    return [dict(topic=t, reviews=[[[((t+1)*r*r+q*r+i*37*r) % 10001 for r in range(16)]
                                    for i in range(3)] for q in range(10)]) for t in range(1, n+1)]


def direct(row, prior, year):
    records = []
    for q, pools in enumerate(row["reviews"]):
        for i in range(len(pools)//3):
            idx = order("pairs", range(16), year, row["topic"], q, 3*i)
            for j in range(8):
                a, b = idx[2*j:2*j+2]
                records.append((prior[a][b], *(p[b]-p[a] for p in pools[3*i:3*i+3])))
    return records


class OperatorEpisodes(unittest.TestCase):
    def test_balanced_historical_assignments_and_disjointness(self):
        plan, adaptation, blocks = op.development()
        self.assertEqual(json.loads(json.dumps(plan)), plan)
        self.assertEqual(plan["denominator"], 3672)
        self.assertEqual(set(blocks), set(range(1, 13)))
        self.assertEqual(len(adaptation), 5760)
        self.assertTrue(all(type(row) is tuple and len(row) == 4 for row in adaptation))
        self.assertEqual(len({json.dumps(p) for p in plan["batches"].values()}), 12)
        for y, n in (("2022", 87), ("2023", 90), ("2024", 89), ("2025", 89)):
            split = plan["splits"][y]
            ranked = order("split", range(1, n+1), y)
            self.assertEqual(split, dict(prior=ranked[:17], adaptation=ranked[17:27],
                                         training=ranked[27:87], unused=ranked[87:]))
            for c in blocks:
                sequence = plan["batches"][str(c)]
                expected = order("train", ranked[27:87], y, c)
                self.assertEqual([v[y] for v in sequence], [expected[i:i+4] for i in range(0, 60, 4)])
        reference = Counter(row for b in blocks[1] for row in b)
        self.assertEqual(reference.total(), 34560)
        for series in blocks.values():
            self.assertEqual([len(v) for v in series], [2304]*15)
            self.assertEqual(Counter(row for b in series for row in b), reference)
            for b in series:
                self.assertTrue(any(x > 0 and z > 0 for h, x, y, z in b))
                self.assertTrue(any(x > 0 and z < 0 for h, x, y, z in b))

    def test_every_historical_prior_and_first_complete_batch(self):
        plan, adaptation, blocks = op.development()
        base = Path(op.ROOT)/"docs"/"rsi"
        panels = json.loads((base/"direct-review"/"panel.json").read_bytes())
        for year, folder in (("2024", "generator-inheritance"), ("2025", "trial-learning")):
            panels[year] = json.loads((base/folder/"panel.json").read_bytes())
        sums = [0]*16
        for year in sorted(panels):
            for t in plan["splits"][year]["prior"]:
                for review in panels[year]["rows"][t-1]["reviews"]:
                    for pool in review:
                        sums = [x+y for x, y in zip(sums, pool, strict=True)]
        matrix = [[round(Fraction(b-a, 68*54)) for b in sums] for a in sums]
        self.assertEqual((plan["totals"], plan["prior"]), (sums, matrix))
        context, first = [], []
        for year in sorted(panels):
            for key, ids in ((context, plan["splits"][year]["adaptation"]),
                             (first, plan["batches"]["1"][0][year])):
                for t in ids:
                    key.extend(direct(panels[year]["rows"][t-1], matrix, year))
        self.assertEqual(context, adaptation)
        self.assertEqual(first, blocks[1][0])

    def test_external_pure_projection_order_and_nonoverlap(self):
        rows = synthetic(303)
        with patch.object(Path, "open", side_effect=AssertionError("No file reads")):
            plan, adaptation, groups = op.external(rows)
        self.assertEqual(json.loads(json.dumps(plan)), plan)
        ranked = order("split", range(1, 304), "external")
        self.assertEqual(plan["splits"], dict(prior=ranked[:50], adaptation=ranked[50:100], test=ranked[100:]))
        self.assertEqual((len(adaptation), len(groups), plan["denominator"]), (4000, 203, 1500))
        for t, g in zip(ranked[100:], groups, strict=True):
            self.assertEqual(g, direct(rows[t-1], plan["prior"], "external"))
            self.assertEqual(len(g), 80)
        self.assertEqual(adaptation, [v for t in ranked[50:100]
                                      for v in direct(rows[t-1], plan["prior"], "external")])
        rows[ranked[100]-1]["reviews"][0][2][0] += 1
        plan2, adaptation2, groups2 = op.external(rows)
        self.assertEqual((plan, adaptation, groups[1:]), (plan2, adaptation2, groups2[1:]))
        self.assertEqual(sum(a != b for a, b in zip(groups[0], groups2[0])), 1)
        self.assertEqual([v[:3] for v in groups[0]], [v[:3] for v in groups2[0]])
        rows[ranked[50]-1]["reviews"][0][0][0] += 1
        plan3, adaptation3, groups3 = op.external(rows)
        self.assertEqual((plan2, groups2), (plan3, groups3))
        self.assertNotEqual(adaptation2, adaptation3)

    def test_difference_before_rounding_ties_and_duplicate_examples(self):
        rows = [dict(topic=t, reviews=[[[0]*16 for _ in range(3)] for _ in range(10)])
                for t in range(1, 301)]
        prior_group = order("split", range(1, 301), "external")[0]
        rows[prior_group-1]["reviews"][0][0][:5] = [0, 750, 2250, 900, 1650]
        plan, _, groups = op.external(rows)
        matrix = plan["prior"]
        self.assertEqual((matrix[0][1], matrix[0][2], matrix[2][0], matrix[3][4]), (0, 2, -2, 0))
        self.assertEqual(matrix[1][2], 1)
        self.assertEqual(len(groups), 200)
        self.assertTrue(all(len(g) == 80 and len(set(g)) < 80 for g in groups))

    def test_invalid_schemas_and_modified_history_are_rejected(self):
        rows = synthetic()
        with self.assertRaises(ValueError):
            op.external(rows[:-1])
        for first in (dict(rows[0], topic=True), dict(rows[0], topic=2), dict(rows[0], title="forbidden"),
                      dict(rows[0], reviews=rows[0]["reviews"][:-1]),
                      dict(rows[0], reviews=[[[0]*16]*9]*10),
                      dict(rows[0], reviews=[[[0]*15]*3]*10)):
            with self.assertRaises(ValueError):
                op.external([first]+rows[1:])
        for value in (-1, 10001, "1", False, 0.5):
            rows[0]["reviews"][0][0][0] = value
            with self.assertRaises(ValueError):
                op.external(rows)
        with patch.object(Path, "read_bytes", return_value=b"{}"), self.assertRaisesRegex(ValueError, "Changed"):
            op.development()


if __name__ == "__main__":
    unittest.main()
