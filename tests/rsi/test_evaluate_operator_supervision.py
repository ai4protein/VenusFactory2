"""Pre-opening controls for the transfer of ranking learners to upgrade decisions."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import evaluate_operator_supervision as study
from test_check_operator_supervision import costs, histories


class Transfer(TestCase):
    def test_standard_errors(self):
        observed=study.pair([[float(p+j) for j in range(50)] for p in range(12)])
        self.assertEqual(observed["pp"],30.)
        self.assertAlmostEqual(observed["parent_se"],(13/12)**.5)
        self.assertAlmostEqual(observed["triple_se"],(51/12)**.5)
        self.assertAlmostEqual(observed["adjusted"][0],30-4*(64/12)**.5)
        self.assertEqual(observed["omit_parent"],[29.5,30.5])
        self.assertEqual(observed["omit_triple"],[29.5,30.5])
        with self.assertRaises(ValueError):
            study.pair([[0.]*49 for _ in range(12)])

    def test_freeze_and_scoring(self):
        with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
            root=Path(tmp)
            base=root/"supervision"
            base.mkdir()
            groups=root/"transfer"
            groups.mkdir()
            forks=root/"forks"
            forks.mkdir()
            (groups/"methods.json").write_bytes(b"{}")
            values=costs()
            deliveries={str(i):dict(arm=k,error="timeout" if i<39 else None)
                        for i,k in enumerate(list(study.forks.ARMS)*60)}
            with (patch.object(study,"BASE",base),patch.object(study.primary,"ROOT",root),
                  patch.object(study.run,"BASE",root),patch.object(study.forks,"BASE",forks),
                  patch.object(study.extension,"BASE",groups),patch.object(study.extension,"check_record"),
                  patch.object(study,"methods",return_value={"study":"test"}),
                  patch.object(study,"parents",return_value=[]),
                  patch.object(study.primary,"prepare",return_value=histories()),
                  patch.object(study.forks,"collect",return_value={"results":deliveries})):
                study.seal()
                with self.assertRaises((ValueError,FileNotFoundError)):
                    study.evaluate(True)
                self.assertFalse((base/"topics_choices.json").exists())
                (groups/"frozen.json").write_bytes(b"{}")
                study.frozen(True)
                for path in (groups/"fork_losses.json",forks/"losses.json"):
                    path.write_text(json.dumps(values),encoding="utf-8")
                study.evaluate(True)
                study.evaluate(False)
                result=study.run.read(base/"summary.json")
                for k in study.CORPORA:
                    self.assertEqual(len(result[k]["contrasts"]),13)
                    self.assertEqual(result[k]["checks"]["verified_choices"],324000)
                    self.assertFalse(result[k]["criteria"]["delivery"])
                    self.assertFalse(result[k]["criteria"]["sustained_transfer"])
                    self.assertEqual(result[k]["contrasts"]["g1"]["pp"],0)
                with self.assertRaises(ValueError):
                    study.evaluate(True)
                (groups/"frozen.json").write_bytes(b"{ }")
                with self.assertRaises(ValueError):
                    study.evaluate()
