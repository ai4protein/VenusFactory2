"""Failure-inclusive randomized proposal collection without network or credentials."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import run_operator_forks as study


def fixtures():
    prompts = {i:{k:f"prompt {i} {k}" for k in study.ARMS} for i in study.PACKETS}
    hashes = {study.name(i,k):sha256(s.encode()).hexdigest() for i,r in prompts.items() for k,s in r.items()}
    return prompts, {}, hashes


def answer(row,prompt,fields,evidence):
    if row["id"]=="p07-mixed":
        row["error"]="timeout"
        return None
    if row["id"]=="p40-paired":
        row.update(exit=0)
        return "{}"
    p = {k:[0,25,1000,15,0,0] for k in study.run.policy.ACTIONS}
    row.update(exit=0,input_tokens=10,output_tokens=11,total_tokens=21)
    return json.dumps(dict(hypothesis="a",rationale="b",falsifier="c",program=json.dumps(p)))


class Assignment(TestCase):
    def test_schedule(self):
        order=study.schedule("23"*32)
        self.assertNotEqual(order,study.schedule("32"*32))
        self.assertEqual(len(order),30)
        for wave in order:
            self.assertEqual(len(wave),6)
            for index in [0,3]:
                part=wave[index:index+3]
                self.assertEqual({k for _,k in part},set(study.ARMS))
                self.assertEqual(len({i for i,_ in part}),1)
        self.assertEqual(sorted(i for wave in order for i,k in wave if k=="paired"),list(study.PACKETS))

    def test_lock_and_receipts(self):
        with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
            root=Path(tmp)
            folder=root/"forks"
            folder.mkdir()
            with (patch.object(study,"BASE",folder),patch.object(study.run,"BASE",root),
                  patch.object(study.run,"collect"),patch.object(study,"inputs",side_effect=fixtures),
                  patch.object(study,"sources",return_value={"example":"digest"})):
                study.register()
                with self.assertRaises(ValueError):
                    study.register()
                with self.assertRaises(ValueError):
                    with patch.object(study,"sources",return_value={}):
                        study.allocation()
                (root/"panel.json").touch()
                with self.assertRaises(ValueError):
                    study.collect(answer)
                (root/"panel.json").unlink()
                data=study.collect(answer)
                self.assertEqual(data["results"]["p07-mixed"]["error"],"timeout")
                self.assertEqual(data["results"]["p40-paired"]["error"],"invalid_program")
                self.assertEqual(len(data["results"]),180)
                with self.assertRaises(ValueError):
                    study.collect(answer)
                self.assertEqual(study.collect(),data)
                (folder/"calls"/"p01-mixed.pending").touch()
                with self.assertRaises(ValueError):
                    study.collect()
                (folder/"calls"/"p01-mixed.pending").unlink()
                (folder/"calls"/"p01-mixed.json").unlink()
                with self.assertRaises(ValueError):
                    study.collect()
