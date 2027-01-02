"""Use invented costs and formulas to check that common requests are counted only once."""
from copy import deepcopy
from unittest import TestCase

import alert_budget as book
from test_alert_paths import invented
from routing import ARMS, verify


def artificial():
    rows = invented()
    for i, row in enumerate(rows):
        received = 115 + i
        parts = dict(input_tokens=received, cached_input_tokens=14, output_tokens=63,
                     reasoning_output_tokens=45, total_tokens=received+63)
        row.update(usage=parts, cost_usd=None, source="summed", requested="fictional",
                   version="example", effort="unspecified", confirmed_model=0, confirmed_effort=0,
                   input_bytes=514, response_chars=48, reconnects=i % 2, seconds=62)
    return rows


class Accounting(TestCase):
    def test_shared_cost(self):
        rows = artificial()
        costs = book.totals(rows)
        self.assertEqual(costs["overall"]["usage"]["missing_cost"], 153)
        self.assertIsNone(costs["overall"]["usage"]["cost_usd"])
        self.assertEqual([costs["including_shared"][a]["usage"]["n"] for a in ARMS], [45]*4)
        self.assertEqual([costs["after_first"][a]["usage"]["n"] for a in ARMS], [36]*4)
        actual = costs["overall"]["usage"]["tokens"]["total_tokens"]
        self.assertEqual(actual["total"], sum(178+i for i in range(153)))
        self.assertEqual(actual["total"], actual["measured"])

    def test_unknown_does_not_become_zero(self):
        rows = artificial()
        rows[1]["usage"]["cached_input_tokens"] = None
        parts = book.totals(rows)["overall"]["usage"]["tokens"]["cached_input_tokens"]
        self.assertEqual(parts, dict(total=None, measured=14*152, missing=1))

    def test_invalid_proposals_keep_position(self):
        rows = artificial()
        first = rows[0]
        first["rule"] = None
        block = first["case"].split("-")[1]
        cases = {v["case"]: v for v in rows}
        second = cases[f"alert36-{block}-ordinary-2"]
        third = cases[f"alert36-{block}-ordinary-3"]
        second["rule"] = verify.ZERO.copy()
        third["rule"] = dict(verify.ZERO, update="100m")
        old = deepcopy(rows)
        diff = book.changed(rows)
        self.assertEqual(diff[second["case"]], [])
        self.assertEqual(diff[third["case"]], ["update"])
        self.assertIsNone(diff[first["case"]])
        self.assertEqual(rows, old)

    def test_missing_slot_and_disagreement(self):
        rows = artificial()
        self.assertRaises(ValueError, book.totals, rows[:-1])
        self.assertRaises(ValueError, book.totals, rows[::-1])
        rows[91]["usage"]["total_tokens"] += 3
        self.assertRaises(ValueError, book.totals, rows)
