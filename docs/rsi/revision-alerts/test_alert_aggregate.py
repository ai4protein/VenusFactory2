"""No sources are contacted. Totals consist entirely of fictitious predictions."""
from copy import deepcopy
from dataclasses import replace
from unittest import TestCase

from source import SUBJECTS
import alert_inputs
import alert_paths
import alert_aggregate as agg
from test_alert_paths import example, invented


def fake_months():
    cases = alert_inputs.subjects(*example())
    methods = alert_paths.histories(invented())[0]
    rows = []
    index = []
    for field, offset in zip(SUBJECTS, (0, 300), strict=True):
        for i, t in enumerate((0, 29)):
            item = replace(cases[offset+i], number=i, period=t)
            row = alert_paths.project(item, methods)
            rows.append((row, b""))
            index.append((field, i, t))
    return agg.accumulate(rows, (0, 1, 1, 0), index)


class Aggregate(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.papers = fake_months()

    def test_check_bounds_and_point_mass(self):
        seq = self.papers[SUBJECTS[0]]
        self.assertEqual(seq[0][0]["fixed"]["n"], 1)
        self.assertEqual(seq[1][0]["fixed"]["n"], 0)
        self.assertEqual(agg.month(29), "2024-12")
        table, moves = agg.total(seq)
        self.assertEqual(table["fixed"]["events"], 1)
        for key in agg.CASES:
            r = table[key]
            self.assertEqual(r["A"], r["product"]-r["square"])
            self.assertEqual(r["T"], r["K"]-r["D"])
            self.assertEqual(r["J"], r["J_regret"] + table["fixed"]["oracle"])
        for pair in moves.values():
            self.assertEqual(sum(pair["n_"+k] for k in agg.SHIFTS), 2)

    def test_canonical_representation(self):
        field = SUBJECTS[1]
        source = self.papers[field]
        a, b = agg.export(field, source)
        self.assertEqual(len(a.splitlines()), 1+30*154)
        self.assertEqual(len(b.splitlines()), 1+30*18)
        self.assertEqual(agg.parse(field, a, b), source)
        self.assertRaises(ValueError, agg.parse, field, a+b"\n", b)
        self.assertRaises(ValueError, agg.parse, SUBJECTS[0], a, b)

    def test_reject_false_savings_and_modified_credit(self):
        for col in ("A", "T", "K", "product", "square", "J_harm_return", "F"):
            data, flips = deepcopy(self.papers[SUBJECTS[0]][0])
            data[agg.CASES[0]][col] += 20
            with self.assertRaises(ValueError):
                agg.validate(data, flips)
        data, flips = deepcopy(self.papers[SUBJECTS[0]][0])
        flips[2, 1]["gain_install_keep"] += 10
        self.assertRaises(ValueError, agg.validate, data, flips)
