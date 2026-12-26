"""Test alternate accounting and opening safeguards without any study data."""
from collections import Counter
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import trial_diagnostics as d, trial_transfer as t


class Decomposition(unittest.TestCase):
    def test_jackknife(self):
        suppliers = {(c, j): float(j) for c in d.CHAINS for j in d.CHAINS if c != j}
        check = d.deletion(suppliers)
        self.assertEqual(check["pp"], 3.5)
        self.assertAlmostEqual(check["omit_judge"][0], 3.4)
        self.assertEqual(check["omit_node"], check["omit_supplier"])
        self.assertEqual(check["omit_node"][0], 4.0)
        self.assertAlmostEqual(check["node_jackknife_se"], (3.5/6)**.5)
        suppliers.pop((1, 2))
        with self.assertRaises(ValueError):
            d.deletion(suppliers)

    def test_gate_and_withdraw(self):
        cases = Counter({(1, -5, 7): 2, (0, 4, -3): 1})
        check = d.report(d.parts(t.ZERO, t.FIXED["keep"], cases))
        self.assertEqual(check["counts"]["changed_offer"], 2)
        self.assertEqual(check["counts"]["record_n"], 2)
        self.assertEqual(check["pp"]["gate"], 4/600)
        self.assertEqual(check["pp"]["withdraw"], -14/600)
        self.assertEqual(check["pp"]["gain"], -10/600)
        self.assertEqual(check["pp"]["record_observed_y_vs_y0"], -14/600)
        self.assertIsNone(d.report(Counter()))
        items = Counter(product((-1, 0, 100), repeat=3))
        for a, k in product(t.FIXED.values(), repeat=2):
            check = d.report(d.parts(a, k, items))
            expected = [sum(v for key, v in t._audit(r, items).items() if key in [e+"_bp" for e in t.ERRORS])
                        for r in (k, a)]
            self.assertEqual(check["pp"]["gain"], (expected[0]-expected[1])/5400)

    def test_nonzero_bank(self):
        histories = {}
        for c in d.CHAINS:
            for arm in t.HISTORY:
                entries = []
                before = t.ZERO
                for g in range(1, 6):
                    slot = None if arm == "empirical" else f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                    after = t.FIXED["trial_all"] if g >= 3 and arm == "record" and c < 4 else t.ZERO
                    entries.append(dict(before=before, proposal=after, after=after, error=None, slot=slot))
                    before = after
                histories[f"{c}-{arm}"] = entries
        review = [[5000]+[5000+x]*15 for x in [100, -100, -100]*2+[0, 100, 100]]
        data = [dict(topic=i, reviews=[review]*6) for i in (1, 2)]
        scored = t.analyse(histories, data)
        report = d.external(histories, data, scored)
        self.assertEqual(len(report["offers"]), 78)
        v = report["contrasts"]["state"]
        self.assertEqual(v["subgroups"]["all"]["counts"]["n"], 2*6*6*6*65)
        self.assertLess(v["subgroups"]["nonzero"]["counts"]["n"], 2*6*6*6*65)
        self.assertAlmostEqual(v["subgroups"]["all"]["pp"]["gain"], v["pp"])
        self.assertEqual(len(v["by_pair"]), 30)
        scored["statistics"]["contrasts"]["end_state"]["pp"] += .01
        with self.assertRaisesRegex(ValueError, "Supplier"):
            d.external(histories, data, scored)


class Opening(unittest.TestCase):
    def test_no_open_without_complete_receipts(self):
        from scripts.evidence_lab import evaluate_trial_learning as e
        with TemporaryDirectory() as tmp, patch.object(e.trial_citations, "build", side_effect=AssertionError):
            base = Path(tmp)
            with self.assertRaisesRegex(ValueError, "seal"):
                e.evaluate(base, cache=base, create=True)
            (base/"panel.json").touch()
            with self.assertRaisesRegex(ValueError, "outcomes"):
                e.freeze(base)

    def test_evaluation(self):
        from scripts.evidence_lab import evaluate_trial_learning as e
        meta = dict(topics=30, reviews=180)
        def build(_, score=False):
            return dict(meta=meta, rows=[1]*30) if score else meta
        with TemporaryDirectory() as tmp, patch.object(e, "manifest", return_value={"x": "2"}), \
                patch.object(e.trial_citations, "build", side_effect=build), \
                patch.object(e.run, "collect", return_value=dict(usage={}, histories={})), \
                patch.object(e.run, "design", return_value=({}, {})), \
                patch.object(e.trial_transfer, "analyse", return_value=dict(completed=True)), \
                patch.object(e.trial_diagnostics, "development", return_value={}), \
                patch.object(e.trial_diagnostics, "external", return_value={}), \
                patch.object(e.trial_generators, "analyse", return_value={}):
            root = Path(tmp)
            e.run.verify(root/"inventory.json", meta, create=True)
            e.freeze(root)
            for p in ("decisions.json", "locked.json"):
                (root/p).write_bytes(b"{}")
            with patch.object(e.trial_citations, "build", return_value=dict(meta, topics=31)):
                with self.assertRaisesRegex(ValueError, "Changed citation"):
                    e.evaluate(root, cache=root, create=True)
            self.assertFalse((root/"panel.json").exists())
            expected = e.evaluate(root, cache=root, create=True)
            with self.assertRaisesRegex(ValueError, "Opening"):
                e.evaluate(root, cache=root, create=True)
            with patch.object(e.trial_citations, "build", side_effect=AssertionError):
                self.assertEqual(e.evaluate(root), expected)
            (root/"panel.json").write_bytes((root/"panel.json").read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError, "Mismatch"):
                e.evaluate(root)
