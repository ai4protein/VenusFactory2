"""Numerical replay tests using dummy corrections on the previous public ledger."""
from fractions import Fraction as Q
import unittest

import outcomes
from reader import digest, wire
import revision as r
import test_revision


def example():
    def wave(prompts):
        rows = test_revision.responses(prompts,{"r2-p0-reassign","r5-p2-reset"})
        for slot,y in rows.items():
            y.update(receipt=digest(slot), completed_by_360s=False, actual_model=None)
            if not y["error"]:
                if slot.endswith("carry"):
                    y["program"] = dict(entry=["add",1,"last"],keep=-1.5)
                y.update(total_tokens=20,formula_digest=digest(wire(y["program"])))
        return rows
    data = r.run(r.data(),wave)
    data["lock"] = digest(wire(r.registration()))
    return data


class Outcomes(unittest.TestCase):
    def test_sources_and_controls(self):
        out = outcomes.evaluate(example())
        self.assertEqual(out["valid"],37)
        self.assertEqual(out["unique"],2)
        self.assertEqual(out["budget"]["totals"]["total_tokens"],dict(known=740,unknown=2))
        self.assertEqual(sum(b["calls"] for b in out["attributed"].values()),45)
        for s,panels in out["sources"].items():
            self.assertEqual(Q(panels["g2"]["average"]["reassign"]),0)
            for arm,series in panels["later"]["runs"].items():
                base = series["summaries"]["carry"]
                self.assertEqual(base["scheduled"],12)
                for k,comparison in series["carry_minus"].items():
                    self.assertGreaterEqual(Q(comparison["movement"]),abs(Q(comparison["diff"])))
                    period = [panels["g"+str(i)]["runs"][arm]["carry_minus"][k] for i in (3,4,5)]
                    self.assertEqual(sum(Q(m["diff"]) for m in period)/3,Q(comparison["diff"]))

    def test_public_tampering(self):
        x = example()
        row = x["slots"]["r1-p0-common"]
        row["total_tokens"] = 19
        with self.assertRaises(ValueError):
            outcomes.check_public(x)
        row["total_tokens"] = 20
        row["prompt_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            outcomes.check_public(x)

    def test_independent_decisions(self):
        x = example()
        path = x["paths"]["1-carry"][3]
        row = next(t for t in path["groups"]["inherit"] if t)
        row["learned_keep"] = not row["learned_keep"]
        with self.assertRaises(ValueError):
            outcomes.check_revision.verify(x)
