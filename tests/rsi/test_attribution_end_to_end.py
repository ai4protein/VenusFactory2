"""Cross-implementation integration with known delays, failures and sample attrition."""
from pathlib import Path
import json
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import run_attribution as run
from scripts.evidence_lab import attribute_upgrades, check_attribution, stress_attribution
from scripts.evidence_lab.replay_screening import preflight_attribution


class Integration(unittest.TestCase):
    def test_cross_check_without_cli_or_external_files(self):
        rng = random.Random(19)
        rows = [dict(family=str(i), topic=str(i), year=2015 if i < 150 else 2024, gold=12,
                     hits=[rng.randrange(13) for _ in range(9)]) for i in range(243)]
        meta = dict(methods=list("abcdefghi"))

        def complete(row, question, fields, evidence):
            if row["id"] == "g1-c3-shared":
                raise TimeoutError()
            row.update(input_tokens=98, output_tokens=2, total_tokens=100,
                       cached_input_tokens=16, reasoning_output_tokens=1)
            if row["id"] == "g4-c2-state":
                return "not JSON"
            algorithm = dict(gate=-10001, carry=sum(question.encode()) % 101,
                             cuts=[i*165-550 for i in range(9)])
            return json.dumps(dict(hypothesis="x", rationale="y", falsifier="z", program=json.dumps(algorithm)))

        with TemporaryDirectory() as temp:
            root = Path(temp)
            base = root/check_attribution.STUDY
            base.mkdir(parents=True)
            run.save(base/"cohort.json", dict(rows=rows, meta=meta))
            filtered = [dict(r, hits=[max(0, n-1) for n in r["hits"]]) for r in rows if r["year"] == 2024]
            run.save(base/"purged.json", dict(meta=meta, rows=filtered))
            for file in check_attribution.INPUTS:
                p = root/file
                p.parent.mkdir(parents=True, exist_ok=True)
                if not p.exists():
                    p.write_bytes(b"fixture\n")
            real_plan = run.plan

            def local(folder, design):
                # Production plan hashes code in the checkout. Use an isolated copy of the manifest.
                with (patch.object(run.runner, "ROOT", root),
                      patch.object(run, "__file__", str(root/"scripts/evidence_lab/run_attribution.py")),
                        patch.object(run.policy, "__file__", str(root/"src/agent/scientist/evidence_lab/feedback_attribution.py")),
                      patch.object(run.runner, "__file__", str(root/"scripts/evidence_lab/run_feedback.py")),
                      patch.object(run.runner.desktop, "__file__", str(root/"src/agent/scientist/literature_fallback/desktop.py"))):
                    return real_plan(folder, design)

            with patch.object(run, "plan", local):
                run.run(base, complete=complete, workers=3)
                run.run(base, open_test=True)
                run.run(base)
            result = check_attribution.verify(root)
            self.assertEqual(result["verified_upgrades"], 96)
            self.assertLess(result["max_abs_error"], 1e-10)
            attribute_upgrades.run(base, write=True)
            stress_attribution.execute(base, write=True)
            preflight_attribution(base)
            attribute_upgrades.run(base)
            stress_attribution.execute(base)
            totals = run.read(base/"sensitivity.json")["usage"]["all"]
            self.assertEqual(totals["known"]["total_tokens"], 5900)
            self.assertEqual(totals["missing"]["total_tokens"], 1)
            # Score validation is required even when the input receipts are intact.
            with (base/"results.json").open("w") as stream:
                stream.write("{}")
            with self.assertRaises(ValueError):
                check_attribution.verify(root)
