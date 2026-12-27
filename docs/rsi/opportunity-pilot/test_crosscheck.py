"""Compare the scalar implementation with the vectorized record and all deletions."""
from pathlib import Path
from unittest import TestCase
import json

import check_exposure


class Reproduction(TestCase):
    def test_independent_counts(self):
        a = check_exposure.audit()
        b = json.loads(Path(__file__).with_name("exposure.json").read_bytes())
        bank, receipt = a["proposals"], b["offers"]
        self.assertEqual(bank["source_paths"], b["source_cohorts"])
        self.assertEqual(bank["offers_per_round"], receipt["by_round"])
        self.assertEqual(bank["totals"]["physical"], receipt["attempts"])
        self.assertEqual(bank["totals"]["kept"], receipt["valid"])
        self.assertEqual(bank["totals"]["distinct_children"], receipt["distinct_children"])
        self.assertEqual(sorted(bank["failures"]), sorted(receipt["excluded"]["failed"]))
        self.assertEqual(sorted(bank["repeated_pair_of"]), sorted(receipt["excluded"]["duplicate"]))
        self.assertEqual(a["full"]["votes"], b["decisions"])
        self.assertEqual(a["full"]["passed"], b["adequate"])
        left = dict(all=a["full"], **a["leave_one_source_out"])
        right = dict(all=b["support"], **b["leave_source_out"])
        self.assertEqual(set(left), set(right))
        for omission, report in left.items():
            for k in "RWA":
                with self.subTest(omission=omission, decision=k):
                    ref, test = report["by_action"][k], right[omission][k]
                    signs = ref["signs"]
                    self.assertEqual(ref["votes"], test["choices"])
                    self.assertEqual(signs["tie"]["votes"], test["ties"])
                    self.assertEqual(signs["negative" if k=="A" else "positive"]["votes"],
                                     test["terminal_errors"])
                    self.assertEqual(signs["positive"]["source_paths"], test["sign_sources"]["benefit"])
                    self.assertEqual(signs["negative"]["source_paths"], test["sign_sources"]["harm"])
                    self.assertEqual(ref["sequence_ids"], test["sequence_ids"])
                    self.assertEqual(ref["sequences"], test["sequences"])
                    self.assertEqual(sum(ref["by_adjacent_pair"]), test["repeated_pairs"])
                    self.assertEqual(ref["passed"], test["eligible"])
