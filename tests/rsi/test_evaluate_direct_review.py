"""Local fake delivery and synthetic documents exercise both locks end to end."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import random

from scripts.evidence_lab import evaluate_direct_review as study
from scripts.evidence_lab import check_direct_delivery as equal, direct_lag


def deliver(row, prompt, fields, evidence):
    state = json.loads(prompt.splitlines()[-1])
    c, g = state["path"], state["generation"]
    row.update(exit=0, input_tokens=103, output_tokens=55, total_tokens=158)
    if c == 3 and g == 2:
        return "incomplete proposal"
    spec = dict(seed=[100*c, -10*g, -200, 30, 50*g, 2, 100],
                axis=[100, 50, 7, 8, 13, -23, -30], judge=[(c-4)*g, 10*c, 4-g])
    return json.dumps(dict(hypothesis="a", rationale="b", falsifier="c", program=json.dumps(spec)))


def example(year, groups):
    rng = random.Random(int(year))
    return [dict(topic=t, reviews=[[[1000*rng.randrange(11) for _ in range(16)]
                                    for _ in range(9)] for _ in range(6)]) for t in range(1,groups+1)]


class FrozenTransfer(TestCase):
    def test_replay_is_complete_and_fail_closed(self):
        run = study.run
        inventory = {"2023": dict(groups=60), "2022": dict(groups=61)}
        def simulated(folder, score=False):
            if not score:
                return inventory
            self.assertTrue((folder/"frozen.json").is_file())
            return {yr:dict(meta=data, rows=example(yr, data["groups"])) for yr,data in inventory.items()}

        with TemporaryDirectory() as t:
            folder = Path(t)
            with (patch.object(study, "BASE", folder), patch.object(run, "BASE", folder),
                  patch.object(run, "inputs", return_value={"synthetic":"v1"}),
                  patch.object(study, "methods", return_value={"synthetic":"v1"}),
                  patch.object(study.direct_panels, "build", side_effect=simulated) as sources,
                  patch.object(study.check_direct_sources, "verify", return_value={"synthetic":True})):
                run.collect(complete=deliver, workers=2)
                study.seal(folder)
                with self.assertRaises((ValueError, FileNotFoundError, RuntimeError)):
                    study.evaluate(folder, create=True)
                self.assertFalse((folder/"panel.json").exists())
                study.prepare(True)
                (folder/"DELIVERY.md").write_text("Synthetic")
                equal.compute(freeze=True)
                self.assertEqual(sources.call_count, 1)
                study.evaluate(folder, create=True)
                self.assertTrue((folder/"evaluation.json").is_file())
                self.assertEqual(sources.call_count, 3)
                equal.compute(create=True)
                equal.compute()
                report = direct_lag.assess()
                self.assertIn("2023", report["external"])
                self.assertEqual(len(report["external"]["2022"]["nonzero"]), 6)
                study.evaluate()
                self.assertEqual(sources.call_count, 3)
                with self.assertRaises(ValueError):
                    study.evaluate(folder, create=True)
                with self.assertRaises(ValueError):
                    equal.compute(freeze=True)
                (folder/"frozen.json").write_bytes(b"{}")
                with self.assertRaises((ValueError, RuntimeError)):
                    study.evaluate()
