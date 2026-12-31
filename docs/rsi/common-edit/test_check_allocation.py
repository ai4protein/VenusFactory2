"""Cross-check transitive journals and disjoint author sensitivity in artificial frames."""
from random import Random
import unittest

import check_allocation as a
import journal_groups
from test_article_frame import articles


def fake(sizes):
    rows = articles(sizes)
    for j, row in enumerate(rows):
        row.update(number=str(j), reasons=[])
    old = dict(identities=[], expanded=[], additional=[], web=[], venues=["id1", "id4"], people=[])
    return rows, old


class Groups(unittest.TestCase):
    def check(self, data, prior):
        roster, summary = journal_groups.allocate(data, prior)
        case = dict(records=data, roster=roster)
        checked = a.validate(case, prior, summary)
        self.assertEqual(checked["pairs"], len(roster))
        self.assertEqual(checked["unmatched"], summary["unmet"])
        return case, summary

    def test_equivalent(self):
        rng = Random(731)
        for n in (1, 30, 75, 180, 215):
            rows, known = fake([rng.randint(1, 16) for _ in range(n)])
            for k, row in enumerate(rows):
                if k % 59 == 0:
                    row["venues"].append("extra" + str(k // 300))
                if k % 13 == 0:
                    row["people"].append("shared")
            known["people"] = ["shared"]
            self.check(rows, known)

    def test_sparse(self):
        self.check(*fake([]))
        self.check(*fake([1] * 8))
        rows, old = fake([14] * 100)
        old["venues"] = ["id" + str(i) for i in range(100)]
        case, summary = self.check(rows, old)
        self.assertFalse(summary["capacity"])
        self.assertEqual(len(case["roster"]), 63)

    def test_guard(self):
        rows, old = fake([10] * 100)
        case, summary = self.check(rows, old)
        self.assertTrue(summary["capacity"])
        case["roster"][-1]["omit"] = True
        with self.assertRaises(ValueError):
            a.validate(case, old, summary)
        old["additional"] = [rows[23]["keys"][0]]
        with self.assertRaises(ValueError):
            a.schedule(rows, old)


if __name__ == "__main__":
    unittest.main()
