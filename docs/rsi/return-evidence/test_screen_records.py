"""Accounting for rare collisions between collections, including unassigned papers."""
from collections import Counter
import unittest

import screen_records as rule
import split_journals as split
import audit_journals as check
from test_split_journals import mock


def articles(n):
    rows, old = mock([n])
    for j, r in enumerate(rows):
        r["year"] = 2016 + j % 10
    return rows, old, {k: set() for k in rule.HISTORY}


class Inventory(unittest.TestCase):
    def test_hidden_duplicate_and_overlap(self):
        rows, old, archived = articles(30)
        for j, k in enumerate(archived):
            archived[k].add(rows[j]["keys"][0])
        for j, name in enumerate(rule.SOURCE.values(), 10):
            old[name] = rows[j]["keys"][:]
        rows[20]["flags"] = ["short", "author"]
        rows[20]["keys"] = rows[21]["keys"]
        old["common_edit"] += rows[20]["keys"]
        seen = rule.classify(rows, old, archived)
        totals = rule.summary(seen, {str(k): 3 for k in range(2016, 2026)})["total"]
        self.assertEqual(totals["multiple"], 2)
        self.assertEqual(totals["first"]["eligible"], 30 - len(rule.SOURCE) - len(archived) - 2)
        for k in (*archived, *rule.SOURCE, "author", "duplicate"):
            self.assertEqual(totals["first"][k], 1)
        self.assertEqual(totals["any_match"]["duplicate"], 2)
        self.assertEqual(totals["any_match"]["common_edit"], 3)
        self.assertEqual(seen[20]["reasons"], ["author", "short", "duplicate", "common_edit"])

    def test_guard(self):
        rows, old, archived = articles(10)
        seen = rule.classify(rows, old, archived)
        for received in ({"2016": 10}, {"2016": 1}):
            with self.assertRaises(ValueError):
                rule.summary(seen, received)
        with self.assertRaises(ValueError):
            rule.classify(rows + rows[:1], old, archived)
        with self.assertRaises(ValueError):
            rule.classify(rows, old, {**archived, "web": set()})
        rows[3]["flags"] = ["unknown"]
        with self.assertRaises(ValueError):
            rule.classify(rows, old, archived)

    def test_maximum(self):
        rows, old = mock([16] * 1000 + [8] * 1600)
        history = {k: set() for k in rule.HISTORY}
        for j, row in enumerate(rows):
            row["year"] = 2016 + (j % 10)
            if j % 17 == 0:
                old["common_edit"].extend(row["keys"])
            if j % 13 == 0:
                history["additional"].update(row["keys"])
            if j % 7 == 0:
                row["flags"] = ["short"]
        used = rule.classify(rows, old, history)
        flow = rule.summary(used, Counter(str(r["year"]) for r in rows))
        self.assertEqual(flow["total"]["input"], 28800)
        roster, status = split.allocate(used, old)
        self.assertTrue(status["capacity"])
        self.assertEqual(flow["total"]["first"]["eligible"], status["pairing"]["eligible"])
        self.assertEqual(check.schedule(used, old), roster)


if __name__ == "__main__":
    unittest.main()
