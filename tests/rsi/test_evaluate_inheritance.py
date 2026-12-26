"""The second evaluation requires frozen input, donors and development receipts."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import evaluate_inheritance as e

r = e.run


class Replication(TestCase):
    def test_freeze_and_open(self):
        with TemporaryDirectory() as tmp, patch.object(e, "manifest", return_value={"m": "1"}), \
                patch.object(e.source, "build", return_value=dict(topics=60, reviews=360, candidates=9000)):
            root = Path(tmp)
            e.freeze(root, root)
            e.validate(root)
            with self.assertRaisesRegex(ValueError, "Already"):
                e.freeze(root, root)
            with self.assertRaisesRegex(ValueError, "Complete"):
                e.evaluate(root, cache=root, create=True)
            with patch.object(e, "manifest", return_value={"m": "2"}):
                with self.assertRaisesRegex(ValueError, "Changed"):
                    e.validate(root)

    def test_size(self):
        with TemporaryDirectory() as tmp, patch.object(e.source, "build", return_value={"topics": 59}):
            with self.assertRaisesRegex(ValueError, "Too few"):
                e.freeze(Path(tmp), Path(tmp))

    def test_exposure(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base/"calls").mkdir()
            rows = {c: [Counter({(0, 10, 10): 1})]*15 for c in r.CHAINS}
            paths = {}
            usage = {}
            gen = dict(seed=dict(gate=-1, carry=50, cuts=[0]*9), axis=[1]*11, window=1)
            for c in r.CHAINS:
                for arm in r.HISTORY:
                    path = []
                    for g in r.STEPS:
                        offset = 3*(g-1)
                        name = f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                        empirical = arm == "empirical"
                        if not empirical:
                            prompt = r.policy.question(c, g, arm, path, rows[c][:offset])
                            r.verify(base/"calls"/(name+".json"), dict(prompt=prompt), create=True)
                            usage[name] = dict(total_tokens=1, error=None)
                        result = r.policy.advance(path, None if empirical else gen, None,
                                                  rows[c][:offset], rows[c][offset:offset+3], empirical=empirical)
                        path.append(dict(result, slot=None if empirical else name))
                    paths[f"{c}-{arm}"] = path
            report = e.diagnosis(dict(usage=usage, histories=paths), rows, base)
            first, second, *_ = report["stages"]["active"]
            self.assertEqual(first["assignment_different"], 0)
            self.assertEqual(second["assignment_different"], 6)
            self.assertEqual(second["prompts_different_from_frozen"], 6)
            self.assertEqual(report["usage"]["all"]["attempts"], 78)
            self.assertIsNone(report["usage"]["state"]["usage"]["cost_usd"]["known_sum"])
