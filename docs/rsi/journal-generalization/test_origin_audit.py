"""Perturbations of the public records, with no endpoint data or model calls."""
import unittest

import origin_audit as audit


class OriginTest(unittest.TestCase):
    def setUp(self):
        self.args = audit.source()
        self.label = audit.observed()

    def summarize(self):
        return audit.summary(*self.args, self.label)

    def test_ledger(self):
        x = self.summarize()
        self.assertEqual(x["counts"]["all"]["totals"]["total_tokens"], 2782774)
        self.assertEqual([w["valid"] for w in x["counts"]["all"]["waves"]], [24, 24, 24, 20])
        self.assertEqual(len(x["invalid"]), 4)
        self.assertEqual(x["counts"]["matched"]["missing_cost"], 32)

    def test_duplicate(self):
        self.args[0][1] = self.args[0][0]
        with self.assertRaises(ValueError):
            self.summarize()

    def test_orphan_state(self):
        self.args[2].pop()
        with self.assertRaises(ValueError):
            self.summarize()

    def test_missing_usage(self):
        self.args[0][4]["usage"]["input_tokens"] = None
        with self.assertRaises(ValueError):
            self.summarize()

    def test_extra_cached_input(self):
        self.args[0][9]["usage"]["cached_input_tokens"] = 2**42
        with self.assertRaises(ValueError):
            self.summarize()

    def test_wrong_arm(self):
        self.args[1][5]["arm"] = "unknown"
        with self.assertRaises(ValueError):
            self.summarize()

    def test_model_not_inferred(self):
        self.args[0][2]["observed_model"] = True
        with self.assertRaises(ValueError):
            self.summarize()

    def test_version(self):
        self.label = "another build"
        with self.assertRaises(ValueError):
            self.summarize()


if __name__ == "__main__":
    unittest.main()
