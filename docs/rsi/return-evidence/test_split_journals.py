"""Agreement of two allocation methods with shared authors and transitive journal matches."""
from random import Random
import unittest

from archive_client import order
import audit_journals as replay
import split_journals as groups


def mock(sizes):
    rows = []
    for n, size in enumerate(sizes):
        for _ in range(size):
            number = str(len(rows) + 1)
            rows.append(dict(number=number, venues=["id" + str(n)], people=["p" + number],
                             key=order("article", number), reason="eligible", reasons=[],
                             keys=["t" + number], flags=[]))
    old = {k: [] for k in ("identities", "expanded", "additional", "web", "common_edit", "people")}
    old["venues"] = ["id3", "id5"]
    return rows, old


class Replication(unittest.TestCase):
    def review(self, rows, old):
        roster, totals = groups.allocate(rows, old)
        case = dict(records=rows, roster=roster)
        checked = replay.validate(case, old, totals)
        self.assertEqual(checked["pairs"], len(roster))
        self.assertEqual(checked["unmatched"], totals["unmet"])
        return case, totals

    def test_limit(self):
        rows, old = mock([4] * 440)
        case, status = self.review(rows, old)
        self.assertTrue(status["capacity"])
        self.assertEqual(len(case["roster"]), 879)
        self.assertEqual(status["discarded"]["unused_teaching"], 1)
        self.assertEqual([status["roles"][k]["journals"] for k in groups.ROLES], [8, 192, 192, 24, 24])
        self.assertEqual(self.review(rows[::-1], old)[1], status)
        self.assertFalse(self.review(rows[:-4], old)[1]["capacity"])
        self.assertFalse(self.review(rows[:-1], old)[1]["capacity"])
        old["people"] = [r["people"][0] for r in rows]
        revised, second = self.review(rows, old)
        self.assertEqual(second["unmet"], ["keyword_sensitivity", "title_sensitivity"])
        self.assertEqual([r["support"] for r in case["roster"]], [r["support"] for r in revised["roster"]])

    def test_chains(self):
        rng = Random(2751)
        for n in (1, 125, 440, 635, 1650):
            rows, known = mock([rng.randint(1, 19) for _ in range(n)])
            for k, row in enumerate(rows):
                if k % 239 == 0:
                    row["venues"].append("link" + str(k // 600))
                if k % 37 == 0:
                    row["people"].append("same")
            known["people"] = ["same"]
            self.review(rows, known)

    def test_alias_and_change(self):
        rows, old = mock([16] * 640)
        case, totals = self.review(rows, old)
        self.assertTrue(totals["capacity"])
        self.assertGreater(totals["pairing"]["capped"], 0)
        case["roster"][-1]["omit"] = True
        with self.assertRaises(ValueError):
            replay.validate(case, old, totals)
        for field in ("additional", "web", "common_edit"):
            old[field] = [rows[4]["keys"][0]]
            with self.assertRaises(ValueError):
                replay.schedule(rows, old)
            old[field] = []

    def test_insufficient(self):
        for sizes in ([], [5], [1] * 1700, [500] * 5):
            self.assertFalse(self.review(*mock(sizes))[1]["capacity"])
        rows, old = mock([4] * 460)
        old["venues"] = ["id" + str(i) for i in range(450)]
        _, totals = self.review(rows, old)
        self.assertEqual(totals["discarded"]["prior_journal_pairs"], 116)
        self.assertEqual(totals["unmet"], ["keyword_primary", "keyword_sensitivity",
                                          "title_primary", "title_sensitivity"])
        with self.assertRaises(ValueError):
            groups.allocate(rows + [rows[0]], old)


if __name__ == "__main__":
    unittest.main()
