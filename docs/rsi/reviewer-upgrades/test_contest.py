"""Synthetic tests for locked writer slots, masks and counterfactual accounting."""
from unittest import TestCase

from contest import Contest, ORDER, decide
from folds import AUDIT, M, SHRUNK, Selector, features
from gate_losses import CELL, EXTERNAL, UNIT, close
from pathways import INITIAL, Panel, Version, export


def constant(i, j):
    return Selector({"install":i, "restore":j})


def experiment():
    items = [Version(constant(1, 0), constant(0, 1)), None, Version(SHRUNK, AUDIT),
             Version(constant(0, 1), constant(1, 0))]
    logs = []
    for b, a in ORDER:
        prev = INITIAL
        for i, candidate in enumerate(items, 1):
            prev = candidate or prev
            logs.append(dict(block=b, arm=a, generation=i, draft=export(prev),
                             status="valid" if candidate else "failed_delivery"))
    matrix = ((6*M,)*48, (0,)*48, (3*M,)*48)
    records = [features(matrix, matrix, [[0]*4, [0]*4])]*9
    return Contest.from_logs(logs), Panel(records)


class Challenges(TestCase):
    def test_every_slot(self):
        ledger, panel = experiment()
        result = decide(ledger, panel)
        for i, (b, a) in enumerate(ORDER):
            self.assertTrue(all(j//12 != b for j in ledger.external(b)))
            self.assertEqual([len(x) for x in result["paths"][i]["shared"]], [84]*5)
        values = close(ledger, result, [(0, 3, 6)]*9)
        for row in values:
            self.assertEqual(row["direct"], [27, 27, 27, 27, 54])
            self.assertEqual(row["runs"]["install"][0], row["direct"])
            self.assertEqual(row["runs"]["native"][0], [27]*5)
            self.assertEqual(row["shared"][0].loss, EXTERNAL*27)
            self.assertEqual(row["shared"][0].failed, 21)
            self.assertEqual(row["shared"][0].repeat, 21)
            self.assertEqual(row["shared"][4].loss, EXTERNAL*27+21*27)
            self.assertEqual(row["shared"][4].harm, [0, 21*27, 0])
            self.assertEqual(row["grid"], [7*54]*3)
            self.assertEqual(row["runs"]["native"][2].n, 84)
            self.assertEqual(row["runs"]["native"][1][1].failed, 1)

    def test_no_failed_offer_or_restore_without_parent(self):
        ledger, panel = experiment()
        journal = decide(ledger, panel)
        path = journal["paths"][0]
        path["runs"]["native"] = "rfkk"
        with self.assertRaises(ValueError):
            close(ledger, journal, [(1, 0, 1)]*9)
