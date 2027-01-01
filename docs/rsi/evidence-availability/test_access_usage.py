import csv
from io import StringIO
from unittest import TestCase

import access_usage as u
from availability import sha
from test_access_choices import simulated


def counted():
    return [dict(item, receipt=sha(item["case"].encode()),
                 usage=dict(total_tokens=15, input_tokens=10, output_tokens=5, cached_input_tokens=2,
                            reasoning_output_tokens=3), reconnects=int(i % 2 == 1), seconds=1.25, cost_usd=None,
                 requested="gpt-6.3-astra", effort="ultra", confirmed_model=False, confirmed_effort=False,
                 source="summed") for i, item in enumerate(simulated())]


class Cost(TestCase):
    def test_charges(self):
        rows = counted()
        result = u.summary(rows)
        totals = result["aggregate"]
        self.assertEqual(totals["total"]["total_tokens"], 2340)
        self.assertEqual(totals["total"]["reconnects"], 78)
        self.assertEqual(totals["total"]["seconds"], 195.0)
        self.assertEqual(totals["missing"]["cost_usd"], 156)
        self.assertIsNone(totals["total"]["cost_usd"])
        self.assertGreater(totals["invalid"], 0)
        self.assertEqual(len(result["cells"]), 13)
        self.assertEqual(result["arms"]["shared"]["n"], 12)
        self.assertEqual(sum(x["n"] for x in result["arms"].values()), 156)
        self.assertEqual(sum(x["n"] for x in result["generations"].values()), 156)
        self.assertEqual(len(result["changed"]), 12)

    def test_repeated_rule_and_bad_history(self):
        rows = counted()
        for row in rows:
            row.update(status="valid", rule=u.s.parser.ZERO)
        rows[0].update(rule=None, status="invalid_expression")
        report = u.summary(rows)
        self.assertEqual(report["aggregate"]["different"], 1)
        self.assertEqual(report["aggregate"]["invalid"], 1)
        for d in report["changed"].values():
            self.assertEqual(d["any"], 0)
            self.assertEqual(d["unchanged_valid"], 12)
        with self.assertRaises(ValueError):
            u.summary(rows[::-1])
        rows[1]["receipt"] = rows[0]["receipt"]
        with self.assertRaises(ValueError):
            u.summary(rows)

    def test_public_table(self):
        rows = counted()
        visible = list(csv.DictReader(StringIO(u.programs(rows).decode("ascii"))))
        self.assertEqual(len(visible), len(rows))
        for public, record in zip(visible, rows, strict=True):
            self.assertEqual(public["case"], record["case"])
            self.assertEqual(public["total_tokens"], "15")
            self.assertEqual(public["cost_usd"], "")
            if record["rule"]:
                self.assertEqual({k: public[k][1:] for k in u.FIELDS}, record["rule"])
                self.assertTrue(all(public[k].startswith("'") for k in u.FIELDS))
            else:
                self.assertTrue(all(public[k] == "" for k in u.FIELDS))
