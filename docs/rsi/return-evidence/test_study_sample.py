"""Integration from anonymous field flags to eligibility and sensitivity."""
from collections import Counter
import unittest

import study_sample as s
from test_split_journals import mock


class Intake(unittest.TestCase):
    def test_empty_reference_not_a_filter(self):
        rows, old = mock([5] * 500)
        previous = {k: set() for k in s.screen.HISTORY}
        for n, r in enumerate(rows):
            r["year"] = 2016 + n % 10
        received = Counter(str(r["year"]) for r in rows)
        table, report = s.assemble(rows, old, previous, received)
        self.assertTrue(report["sample"]["capacity"])
        self.assertEqual(999, len(table["roster"]))
        self.assertEqual(report["flow"]["total"]["first"]["eligible"], len(rows))
        old["common_edit"] = [r["keys"][0] for r in rows]
        table, report = s.assemble(rows, old, previous, received)
        self.assertEqual(report["flow"]["total"]["first"]["common_edit"], len(rows))
        self.assertEqual(table["roster"], [])
        self.assertFalse(report["sample"]["capacity"])

    def test_ineligibility_precedes_prior_match(self):
        rows, old = mock([1, 2, 3])
        prior = {k: set() for k in s.screen.HISTORY}
        for row in rows:
            row["year"] = 2021
        old["web"] = rows[2]["keys"]
        rows[2]["flags"] = ["metadata"]
        prior["catalogue"].add(rows[2]["keys"][0])
        table, report = s.assemble(rows, old, prior, {"2021": 6})
        self.assertEqual(len(table["roster"]), 1)
        self.assertEqual(table["records"][2]["reasons"], ["metadata", "web", "catalogue"])
        self.assertEqual(report["flow"]["total"]["first"]["eligible"], 5)
        self.assertEqual(report["flow"]["total"]["multiple"], 1)
        with self.assertRaises(ValueError):
            s.assemble(rows, old, prior, {"2020": 6})


if __name__ == "__main__":
    unittest.main()
