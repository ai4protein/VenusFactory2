"""Check the boundary between registration, lock, and first external access."""
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import evaluate_operator_forks as study
from test_operator_fork_scores import inputs


class Endpoints(TestCase):
    def test_end_to_end(self):
        data, adaptation, groups=inputs()
        with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
            root=Path(tmp)
            base=root/"forks"
            base.mkdir()
            def save(f,value):
                f.write_text(json.dumps(value),encoding="utf-8")
            def files(items):
                return {p.relative_to(root).as_posix():study.forks.run.digest(p) for p in items}
            save(root/"frozen.json",{})
            save(base/"plan.json",{})
            with (patch.object(study,"BASE",base),patch.object(study.forks,"BASE",base),
                  patch.object(study.primary,"BASE",root),patch.object(study.forks.run,"BASE",root),
                  patch.object(study.primary,"files",side_effect=files),
                  patch.object(study.forks,"allocation"),patch.object(study.forks,"collect",return_value=data),
                  patch.object(study,"methods",return_value={"methods":"digest"}),
                  patch.object(study.forks.run.episodes,"external",return_value=({},adaptation,groups))):
                study.seal()
                with self.assertRaises(ValueError):
                    study.seal()
                save(base/"locked.json",{})
                study.freeze()
                for n in study.primary.OUTPUTS:
                    save(root/(n+".json"),{})
                save(root/"panel.json",{"rows":[]})
                save(root/"summary.json",{"plan":{},"criteria":{"support":True}})
                refs=[root/(n+".json") for n in ("frozen",*study.primary.OUTPUTS)]
                save(root/"evaluation.json",files(refs))
                study.evaluate(True)
                study.evaluate()
                result=json.loads((base/"summary.json").read_bytes())
                self.assertEqual(result["checks"]["verified_losses"],60000)
                self.assertEqual(result["checks"]["complete_triples"],47)
                with self.assertRaises(ValueError):
                    study.evaluate(True)
                save(root/"panel.json",{"rows":["changed"]})
                with self.assertRaises(ValueError):
                    study.evaluate()
                save(root/"panel.json",{"rows":[]})
                save(base/"locked.json",{"changed":True})
                with self.assertRaises(ValueError):
                    study.evaluate()
