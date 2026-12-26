"""No credentials or source caches. Exercise the complete acquisition and replay."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import evaluate_feedback_operator as study


def development():
    cases=[(100,0,1000,0),(-300,1000,-1000,1000),(100,1000,0,-1000),
           (100,0,-1000,0),(-100,1000,1000,1000),(200,1000,-2000,-2000)]
    return {"samples":1},cases*960,{c:[cases*384]*15 for c in range(1,13)}


def answer(row, prompt, fields, evidence):
    path = json.loads(prompt.splitlines()[-1])["path"]
    if row["id"] in ("g5-p3", "g1-p7"):
        row.update(error="timeout")
        return None
    spec = {k:[path%4,100,1000,path,20,0] for k in study.run.policy.ACTIONS}
    row.update(exit=0,input_tokens=10,output_tokens=11,total_tokens=21)
    return json.dumps(dict(hypothesis="x",rationale="y",falsifier="z",program=json.dumps(spec)))


class SealedRun(TestCase):
    def test_proposals_freeze_transfer_and_replay(self):
        inventory=dict(groups=300)
        def panel(folder,score=False):
            if not score:
                return inventory
            self.assertTrue((folder/"frozen.json").exists())
            rng=Random(14)
            pool=[[[rng.randrange(5)*1000 for _ in range(16)] for _ in range(3)]
                  for _ in range(10)]
            return dict(meta=inventory,rows=[dict(topic=t,reviews=pool) for t in range(1,301)])

        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            folder=Path(tmp)
            with (patch.object(study,"BASE",folder), patch.object(study,"ROOT",folder),
                  patch.object(study.run,"BASE",folder),
                  patch.object(study.run,"inputs",return_value={}),
                  patch.object(study,"methods",return_value={}),
                  patch.object(study,"sources",return_value=None),
                  patch.object(study.run.episodes,"development",side_effect=development),
                  patch.object(study.operator_panel,"build",side_effect=panel) as built,
                  patch.object(study.check_operator_panel,"verify",return_value={"synthetic":True})):
                study.run.collect(answer,workers=2)
                study.seal(folder)
                self.assertEqual(built.call_count,1)
                with self.assertRaises((ValueError,FileNotFoundError)):
                    study.evaluate(folder,create=True)
                self.assertFalse((folder/"panel.json").exists())
                study.prepare(True)
                self.assertEqual(built.call_count,1)
                study.evaluate(folder,create=True)
                self.assertEqual(built.call_count,2)
                study.evaluate()
                self.assertEqual(built.call_count,2)
                self.assertEqual(len(study.read("summary")["contrasts"]),12)
                self.assertFalse(study.read("summary")["criteria"]["sustained"])
                with self.assertRaises(ValueError):
                    study.evaluate(folder,create=True)
                (folder/"inventory.json").write_text("{}")
                with self.assertRaises(ValueError):
                    study.prepare()
