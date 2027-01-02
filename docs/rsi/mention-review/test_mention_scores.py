"""Mistakes, ambiguous options, paired comparisons and blocked answer access."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from acquire import digest, encoded
import mention_scores as s


def examples():
    options = [200, 260, 200]
    trials = {}
    for key in sorted(s.CASES):
        b, arm, g = s.ROUTE.decode(key)
        long = (g == 1 or (g == 5 and arm == "matched"))
        choice = (b+g) % 3
        votes = [[k, options[k]] for k in (choice, 1, choice if g == 1 else 0)]
        trials[key] = [[220+g, 230]]*(4 if long else 1)+votes
    return dict(decisions=trials, options=options, source="nlm", index=2, ticket="b"*64, check="0"*64,
                comparisons=dict(keep=200, install=260, back=200, prefix=260),
                reference=dict.fromkeys(s.FIXED, 222))


class Treatment(unittest.TestCase):
    def test_overlapping_misses_cannot_be_added(self):
        x = s.decision(0, [400, 380, 350], 0)
        self.assertEqual((x["miss_install"], x["miss_return"], x["wrong_keep"]), (1, 1, 1))
        self.assertEqual(x["cost_wrong_keep"], 400**2-350**2)
        self.assertNotEqual(x["cost_wrong_keep"], x["cost_miss_install"]+x["cost_miss_return"])
        y = s.decision(1, [400, 380, 350], 1)
        self.assertEqual(y["harm_install"], 1)
        self.assertEqual(y["cost_harm_install"], 620**2-600**2)

    def test_cutoff_missing_and_equal_actions(self):
        for y in (0, 1):
            z = s.decision(1, [498, 499, None], y)
            self.assertEqual((z["offered_return"], z["harm_install"]), (0, 0))
            self.assertEqual(s.decision(0, [500, 499, 500], y)["wrong_keep"], 0)
            self.assertEqual(s.decision(1, [500, 501, 500], y)["harm_install"], int(not y))
            with self.assertRaises(ValueError):
                s.decision(2, [500, 499, None], y)
        self.assertEqual(s.decision(2, [500, 500, 500], 1)["regret"], 0)

    def test_exact_loss_and_oracle(self):
        for a, b, c, y in product((10, 500, 990), (10, 501, 900), (75, 169, 761), (0, 1)):
            stats = s.correction(a, b, c, y)
            self.assertEqual(stats["A"], (a-b)*(a+b-2000*y))
            self.assertEqual(stats["T"], (c-b)*(c+b-2000*y))
        record = examples()
        for y in (0, 1):
            ref, blocks = s.grade(record, y)
            self.assertEqual(ref["oracle"], min(s.loss(v, y) for v in record["options"]))
            self.assertTrue(all(v["J"] == ref["oracle"]+v["regret"] for v in blocks.values()))
        record["decisions"].popitem()
        with self.assertRaises(ValueError):
            s.grade(record, 1)

    def test_action_decomposition_and_empty_subgroup(self):
        sample = ((c, i, "test", False, *s.grade(examples(), i)) for c in ("nlm", "med") for i in (0, 1))
        result = s.summary(sample)
        for corpus, columns in result.items():
            self.assertEqual(columns["n"], 2)
            self.assertEqual(columns["fixed"]["event"], 1)
            self.assertIsNone(columns["strata"]["1"]["seen"])
            self.assertEqual(columns["strata"]["5"]["new"]["n"], 18)
            for step in ("1", "3"):
                self.assertEqual(sum(v["n"] for v in columns["comparisons"][step]["table"].values()), 18)
        self.assertIn("test", result["med"]["strata"]["1"])
        self.assertNotIn("test", result["nlm"]["strata"]["1"])

    def test_no_answer_before_the_prediction_gate(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder, output = root/"a", root/"b"
            folder.mkdir()
            output.mkdir()
            for receipt in ({"matched": False}, {"matched": True, "forecast": "0"*64}):
                proof = encoded(receipt)
                (output/"verified.lock").write_bytes(proof)
                with patch.object(s.f.intake, "checked", side_effect=AssertionError("answer read")):
                    with self.assertRaises(ValueError):
                        list(s.observations(folder, output, "f"*64, digest(proof)))


if __name__ == "__main__":
    unittest.main()
