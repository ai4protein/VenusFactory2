"""Fabricated public ledger. No client, article or private receipt is opened."""
import copy
import unittest

import history_book as h
import verify_usage as check
from test_history_book import setup, create, KEY, CLIENT


def fixture():
    schedule = setup()
    rows, events = [], []
    for k in range(52):
        start = h.reservation(schedule, KEY, CLIENT)
        batch = [create(case) for case in schedule.next()]
        if k == 8:
            batch[1] = h.incomplete(*schedule.next()[1], KEY, None)
        finish = h.final(start, batch, CLIENT, [r["case"] for r in batch] if k != 8 else None)
        h.reconcile(schedule, start, finish, batch, KEY, CLIENT)
        rows.extend(batch)
        events.extend((start, finish))
    client = dict(executable=CLIENT, cli="codex-cli 0.0.0", requested=h.client.MODEL, effort=h.client.EFFORT)
    return rows, events, schedule.result(), h.account(rows), client, KEY


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = fixture()

    def test_time_and_disposition(self):
        check.combine(*self.ledger)
        result = self.ledger[3]["aggregate"]
        self.assertEqual(result["measured"]["total_tokens"], 155 * 115)
        self.assertIsNone(result["totals"]["total_tokens"])
        self.assertEqual(result["errors"]["interrupted_reservation"], 1)
        self.assertEqual(result["missing"]["cost_usd"], 156)
        self.assertEqual(result["missing"]["total_tokens"], 1)

    def test_ordered(self):
        order = check.order()
        self.assertEqual(order, [[x.key for x in z] for z in h.w.batches()])
        self.assertEqual(len(set(x for z in order for x in z)), 156)

    def test_omitted_or_repeated(self):
        for idx in (0, 1, 2):
            doc = copy.deepcopy(self.ledger)
            if idx == 0:
                doc[0].pop()
            if idx == 1:
                doc[1][-1] = doc[1][-3]
            if idx == 2:
                doc[2]["series"][1] = doc[2]["series"][0]
            with self.assertRaises(ValueError):
                check.combine(*doc)

    def test_tampered(self):
        for i in range(7):
            rows, events, series, usage, client, key = copy.deepcopy(self.ledger)
            if i == 0:
                usage["aggregate"]["measured"]["cached_input_tokens"] += 1
            if i == 1:
                usage["cells"]["matched_G2"]["n"] -= 1
            if i == 2:
                usage["arms"]["shared"]["missing"]["cost_usd"] = 0
            if i == 3:
                events[11]["started"] = []
            if i == 4:
                events[8]["utc"] = events[0]["utc"]
            if i == 5:
                series["summary_hashes"].pop(next(iter(series["summary_hashes"])))
            if i == 6:
                series["series"][9]["offers"][0] = {"replaced": "unauthorized"}
            with self.subTest(i=i), self.assertRaises(ValueError):
                check.combine(rows, events, series, usage, client, key)

    def test_no_raw_outputs(self):
        row = self.ledger[0][0]
        client = self.ledger[4]
        for change in [dict(prompt="fictional"), dict(timeouts=3), dict(usage=dict(row["usage"], total_tokens=120)),
                       dict(status="failed_delivery"), dict(receipt=None), dict(response_chars=9001),
                       dict(request="z" * 64), dict(rule=dict(row["rule"], rank="not numeric"))]:
            with self.assertRaises(ValueError):
                check.assignment(dict(row, **change), client)

    def test_launch_materials_only(self):
        plan = check.artifact("writers.lock", check.PLAN)
        incident = check.artifact("first_batch.lock", check.FIRST)
        check.sources(plan["files"])
        check.sources(incident["files"])
        self.assertEqual(check.order(), plan["records"])
        self.assertEqual(incident["plan"], check.PLAN)
        self.assertEqual(incident["unassigned_sha256"], check.digest(check.encode(
            [key for group in check.order()[1:] for key in group])))


if __name__ == "__main__":
    unittest.main()
