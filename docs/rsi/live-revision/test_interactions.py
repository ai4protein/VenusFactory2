"""Synthetic operational gains and hybrid-specific prediction histories."""
from copy import deepcopy
from fractions import Fraction as Q
import json
import unittest

import interactions
import lag_score
import lag_transfer
from reader import digest, wire


_OLD = dict(entry=0, keep=0)
_NEW = dict(entry=1, keep=1)


def _pilot(new):
    paths = {}
    for s in range(3):
        for arm in ("linked", "masked", "reassigned"):
            retained = new if arm == "linked" and s != 1 else _OLD
            paths[f"{s}-{arm}"] = dict(path=[dict(installed=r)
                                             for r in (_OLD, _OLD, retained, retained, retained)])
    return dict(stopped=False, paths=paths)


def _window(q, candidates, label, n=2):
    return lag_score.aggregate((((q, *candidates, q, q), label),) * n)


def _panel(final_label):
    # The combined probability is .75 versus q=.5. Record counts deliberately
    # differ between b and c. Neither record weights nor single-offer gains
    # recover the registered operational estimand.
    candidates = (1_000_000, 1_000_000, 500_000, 500_000)
    trial = _window(500_000, candidates, 1, n=11)
    audit = _window(500_000, candidates, final_label)
    return dict(windows=[trial, trial, trial, audit]*5)


class Swaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = dict(panels=[_panel(1), _panel(0)])
        cls.pilot = _pilot(_NEW)
        cls.transfer = lag_transfer.rollout(cls.bank, cls.pilot)
        cls.output = interactions.run(cls.bank, cls.pilot, cls.transfer)

    def test_joint_forecasts_not_single_proposal_values(self):
        result = self.output["comparisons"]["1-3"]
        self.assertEqual(result["rows"][0][0],
                         dict(old_old="0", old_new="0", new_old="1875/2", new_new="1875",
                              total="1875", entry="5625/4", keep="1875/4", interaction="1875/2"))
        self.assertEqual(result["rows"][1][2],
                         dict(old_old="0", old_new="0", new_old="1875/2", new_new="-625",
                              total="-625", entry="625/4", keep="-3125/4", interaction="-3125/2"))
        self.assertEqual(result["mean"]["total"], "1250/3")
        self.assertEqual(result["signs"]["total"], dict(positive=1, negative=1, zero=0))
        self.assertEqual(result["signs"]["entry"], dict(positive=2, negative=0, zero=0))

    def test_drop_whole_panels_and_sequences(self):
        result = self.output["comparisons"]["1-3"]
        drop = result["deletion"]
        self.assertEqual([v["total"] for v in drop["panels"]["without"]], ["-1250/3", "1250"])
        self.assertEqual([v["total"] for v in drop["sequences"]["without"]],
                         ["625/2", "625", "625/2"])
        self.assertEqual(drop["sequences"]["min"]["total"], "625/2")
        self.assertEqual(drop["sequences"]["max"]["total"], "625")
        self.assertEqual(result["sequences"][1]["total"], "0")
        self.assertEqual(self.output["comparisons"]["3-5"]["signs"]["total"]["zero"], 2)

    def test_endpoints_and_additivity(self):
        self.assertEqual(set(self.output["comparisons"]), {"1-3", "3-5", "0-5"})
        self.assertEqual(self.output["transfer"], digest(wire(self.transfer)))
        self.assertEqual(json.loads(json.dumps(self.output)), self.output)
        for pair, comparison in self.output["comparisons"].items():
            a, b = map(int, pair.split("-"))
            for panel, row in zip(self.transfer["panels"], comparison["rows"], strict=True):
                for s, cell in enumerate(row):
                    chain = self.transfer["paths"][f"{s}-linked"]
                    for name, g in (("old_old", a), ("new_new", b)):
                        expected = panel["rules"][chain[g]]["results"]["full"]["value"]
                        self.assertEqual(cell[name], expected)
                    self.assertEqual(Q(cell["entry"])+Q(cell["keep"]), Q(cell["total"]))

    def test_forced_continuation_changes_future_entry(self):
        # Warm-up refuses everything. A keep vote makes the entry target
        # positive despite the negative trial, altering future admissions.
        success = _window(500_000, (1_000_000,)*4, 1)
        trial = _window(0, (250_000,)*4, 0)
        bank = dict(panels=[dict(windows=[success, success, trial, success]*5)])
        pilot = _pilot(dict(entry="avg", keep=1))
        data = interactions.run(bank, pilot, lag_transfer.rollout(bank, pilot))
        result = data["comparisons"]["1-3"]
        self.assertEqual(result["rows"][0][0],
                         dict(old_old="0", old_new="0", new_old="0", new_new="1875/2",
                              entry="1875/4", keep="1875/4", total="1875/2", interaction="1875/2"))
        self.assertEqual(result["deletion"]["panels"], dict(without=[], min={}, max={}))

    def test_both_endpoints_are_checked(self):
        for checkpoint in (1, 3):
            modified = deepcopy(self.transfer)
            key = modified["paths"]["0-linked"][checkpoint]
            modified["panels"][0]["rules"][key]["results"]["full"]["value"] = "987"
            with self.assertRaisesRegex(ValueError, "checkpoint score mismatch"):
                interactions.run(self.bank, self.pilot, modified)

    def test_source_and_path_binding(self):
        for key in ("pilot", "panel_source", "paths"):
            modified = deepcopy(self.transfer)
            modified[key] = "unrelated"
            with self.assertRaises(ValueError):
                interactions.run(self.bank, self.pilot, modified)


if __name__ == "__main__":
    unittest.main()
