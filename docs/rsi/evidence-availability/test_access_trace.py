"""Artificial journals with forced choices and known patterns of succession."""
import json
from unittest import TestCase

from availability import pack, sha
import access_choices as original
import access_inputs as inputs
import access_trace as trace
import access_measure as prices
from test_access_archive import fixture


def example(*, missing=(), tie=False, later=None, arm="paired", g=5, index=0):
    fit, panels, records = fixture()
    data = panels["tasks"]["supplements"][index]
    terminal = [1, 1, 0, 0] if later is None else later
    for r in records:
        gen = int(r["case"][-1])
        if gen in missing:
            r.update(rule=None, status="invalid_expression")
        else:
            rule = dict(trace.policy.ZERO, install="0" if tie else "1", restore="0" if tie else "2",
                        rank=str(10*gen)+"a")
            r.update(rule=rule, status="valid")
    points, known = inputs.panel(data)
    programs = original.library(records)
    facts = original.journal(fit, points, known, 0, programs)
    raw = pack(facts)
    note = dict(numerical=sha(raw), rows=180, bytes=len(raw), index=0)
    files, _ = prices.tabulate([(data, facts)], [terminal], fit.describe())
    entry = trace.selected(files["cells"], 0, 0, arm, g)
    return data, terminal, fit.describe(), records, note, entry


class Example(TestCase):
    def test_exact_order_and_gains(self):
        result = trace.trace(*example(), "active")
        steps = result["steps"]
        self.assertEqual([k["before"]["action"] for k in steps], ["install", "return"]*2)
        self.assertEqual([k["before"]["reviewer"] for k in steps], ["G1", "G2", "G1", "G4"])
        self.assertEqual([k["before"]["stack"] for k in steps],
                         [["G1"], ["G1", "G2"], ["G1"], ["G1", "G4"]])
        for number, row in enumerate(steps):
            before, after = row["before"], row["after"]
            choice = before["action"]
            self.assertEqual(len(before["replayed_updates"]), number)
            self.assertEqual(len(before["known"]), number+1)
            self.assertEqual(after["gain"], after["costs"]["keep"]-after["costs"][choice])
            self.assertEqual(after["final_gain"], after["final_costs"]["keep"]-after["final_costs"][choice])
            for option in before["choices"].values():
                self.assertEqual(sum(v[1] for v in option["contributions"]), option["score"])
        self.assertEqual(json.loads(pack(result)), result)
        text = trace.render(result)
        self.assertEqual(text.count("Step "), 4)
        self.assertIn("Final loss uses one forced choice", text)
        self.assertIn(result["numerical"], text)

    def test_terminal_changes_never_enter_decisions(self):
        a = example(later=[0, 0, 0, 0])
        b = example(later=[1, 1, 1, 1])
        for name in ("common", "active"):
            left, right = [trace.trace(*args, name) for args in (a, b)]
            self.assertEqual(left["numerical"], right["numerical"])
            self.assertEqual([i["before"] for i in left["steps"]], [i["before"] for i in right["steps"]])
            for earlier, other in zip(left["steps"][:3], right["steps"][:3], strict=True):
                for field in ("costs", "gain", "regret", "observed", "mistakes"):
                    self.assertEqual(earlier["after"][field], other["after"][field])
            self.assertNotEqual(left["steps"][-1]["after"]["observed"], right["steps"][-1]["after"]["observed"])

    def test_missing_edits_and_common_advice(self):
        sample = example(missing=(1, 2, 4, 5), g=4, arm="displaced", index=1)
        result = trace.trace(*sample, "active")
        self.assertEqual(result["latest"], "G3")
        self.assertEqual(result["steps"][0]["before"]["reviewer"], "reference")
        self.assertNotIn("install", result["steps"][0]["before"]["choices"])
        self.assertNotIn("final_costs", result["steps"][0]["after"])
        advice = trace.trace(*sample, "common")
        self.assertTrue(all(t["before"]["reviewer"] == "G3" for t in advice["steps"]))
        self.assertIn("mean common-menu", trace.render(advice).lower())
        self.assertIn("Action used to advance the menu", trace.render(advice))
        self.assertFalse(any("final_costs" in t["after"] for t in advice["steps"]))

    def test_exact_ties(self):
        example_data = example(tie=True)
        for name in ("common", "active"):
            result = trace.trace(*example_data, name)
            for step in result["steps"]:
                self.assertEqual(step["before"]["action"], "keep")

    def test_changed_digest_or_cost(self):
        group, true, fit, history, seal, cell = example()
        for bad, changed in ((dict(seal, numerical="4"*64), cell), (dict(seal, rows=12), cell),
                             (seal, dict(cell, D=str(int(cell["D"])+1))), (seal, dict(cell, generation="6"))):
            self.assertRaises(ValueError, trace.trace, group, true, fit, history, bad, changed, "common")
        self.assertRaises(ValueError, trace.trace, group, true, fit, history, seal, cell, "unknown")

    def test_single_cell(self):
        raw = b"journal,block,arm,generation\n0,1,paired,1\n"
        self.assertEqual(trace.selected(raw, 0, 1, "paired", 1)["block"], "1")
        self.assertRaises(ValueError, trace.selected, raw+b"0,1,paired,1\n", 0, 1, "paired", 1)
        self.assertRaises(ValueError, trace.selected, raw, 0, 1, "paired", 2)
