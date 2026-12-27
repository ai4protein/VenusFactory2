"""Check exported units, shared starts, failed writes and paired controls."""
import csv
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import audit_tables as audit
import interpretation
import writing as w
import test_evidence as fixture
from test_numeric_replay import build, Buffer, TEMPLATE, digest


class Tables(TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(w, PROMPT=Buffer(TEMPLATE.encode()),
            BASE=Buffer(b"synthetic"), TEXT=digest(TEMPLATE.encode()), PLAN=digest(b"synthetic")))
        self.enterContext(patch.object(w.delivery,"invoke",side_effect=AssertionError("delivery")))

    def test_request_totals_and_assignment(self):
        tables = audit.study(build(5,empty=(3,)))
        calls = tables["requests"]
        self.assertEqual(len(calls),102)
        self.assertEqual(sum(row["arm"]=="shared" for row in calls),6)
        self.assertEqual(sum(row["error"] is not None for row in calls),2)
        for i, row in enumerate(tables["histories"]):
            if i in (1,2,3):
                self.assertEqual(row["assigned_hits"],28)
                self.assertEqual(row["change"],0)
            if row["g"]==3:
                self.assertIsNone(row["assigned_hits"])
                self.assertEqual(row["slots"],0)
            if row["status"]=="missing":
                self.assertIsNone(row["reviewed_hits"])
        first = tables["histories"][0]
        vote = next(r for r in tables["votes"] if r["level"]=="upper" and r["line"]==0
                    and r["policy"]=="actual" and r["g"]==1)
        self.assertEqual(first["change"],vote["realized"])
        self.assertEqual(vote["stage_slots"],20)
        self.assertEqual(len(tables["baselines"]),75)

    def test_write_once(self):
        with tempfile.TemporaryDirectory() as path:
            tables = audit.study(build(1))
            self.assertEqual(audit.write(Path(path),tables),audit.write(Path(path),tables))
            with (Path(path)/"requests.csv").open() as stream:
                self.assertEqual(len(list(csv.DictReader(stream))),6)
            tables["requests"][0]["seconds"] = 999
            with self.assertRaisesRegex(ValueError,"changed output"):
                audit.write(Path(path),tables)

    def test_diagnostic_tables(self):
        fixture.AnonymousQueries.setUpClass()
        panel = {k:interpretation.analyze(fixture.AnonymousQueries.direct,k) for k in ("submitted","installed")}
        data = audit.checkpoints(dict(conditions={"original":panel}))
        self.assertEqual(len(data["contrasts"]),56)
        self.assertEqual(len(data["factorial"]),16)
        common = [row for row in data["checkpoints"] if row["g"]==1 and row["variant"]=="profile"]
        self.assertEqual([row["arm"] for row in common],["shared","shared"])
