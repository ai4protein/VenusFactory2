"""Test shared histories, missing edits and unknown billing without a client."""
from copy import deepcopy
from unittest import TestCase

import fictional
import resource_use as usage


def sample():
    rows = fictional.rules()
    for i,row in enumerate(rows):
        number = i+10
        row.update(version="test",requested="requested",effort="requested",
                   confirmed_model=False,confirmed_effort=False,source="summed",
                   input_bytes=3000,response_chars=20,reconnects=i%2,seconds=0.5,cost_usd=None,
                   usage=dict(input_tokens=number,cached_input_tokens=5,output_tokens=8,
                              reasoning_output_tokens=7,total_tokens=number+8))
    return rows


class CostProof(TestCase):
    def test_totals(self):
        rows = sample()
        result = usage.budget(rows)
        unique = result["unique"]
        self.assertEqual(unique["tokens"]["total_tokens"]["total"],sum(range(18,198)))
        self.assertEqual(unique["confirmed_model"],0)
        self.assertEqual(unique["missing_cost"],180)
        self.assertIsNone(unique["cost_usd"])
        self.assertEqual([v["n"] for v in result["groups"].values()],[12,48,48,48,24])
        self.assertEqual([v["n"] for v in result["paths"].values()],[60]*4)
        self.assertEqual(len(result["batches"]),15)
        self.assertEqual(len(result["edits"]),180)
        self.assertEqual(unique["reconnects"],90)

    def test_seed_reuse(self):
        rows = sample()
        values = {r["case"]:r for r in rows}
        group = "edition33-00-"
        shared = values[group+"shared-1"]
        shared["rule"] = deepcopy(usage.schedule.verify.ZERO)
        pair = values[group+"paired-2"]
        pair["rule"] = {**shared["rule"],"update":"0"}
        values[group+"paired-3"]["rule"] = None
        values[group+"swapped-4"]["rule"] = {**pair["rule"],"install":"0"}
        diff = usage.changes(rows)
        self.assertEqual(diff[group+"paired-2"],["update"])
        self.assertIsNone(diff[group+"paired-3"])
        self.assertEqual(diff[group+"swapped-4"],["install"])

    def test_missing_fields(self):
        part = sample()[:2]
        part[0]["usage"]["cached_input_tokens"] = None
        part[1]["cost_usd"] = 1.5
        stats = usage.resource(part)
        self.assertEqual(stats["tokens"]["cached_input_tokens"],dict(missing=1,measured=5,total=None))
        self.assertIsNone(stats["cost_usd"])
        self.assertEqual(stats["missing_cost"],1)
        part[1]["usage"]["total_tokens"] -= 1
        self.assertRaises(ValueError,usage.resource,part)

    def test_duplicates(self):
        rows = sample()
        self.assertRaises(ValueError,usage.budget,rows[:-1])
        self.assertRaises(ValueError,usage.budget,rows[:-1]+[rows[0]])
        for key in ("reasoning_output_tokens","cached_input_tokens"):
            wrong = deepcopy(rows[:1])
            wrong[0]["usage"][key] = 40000
            self.assertRaises(ValueError,usage.resource,wrong)
