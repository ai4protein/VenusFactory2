"""Check that future labels cannot be requested through a partial or altered evaluation."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import editions as e
import evaluation_gate as gate
import fictional as fake
import forecast_ledger as ledger
import target_changes as reveal


class Commitment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dates,cls.roles,cls.initial,cls.episodes = fake.new_cases()
        cls.registry = fake.rules()

    def test_partial(self):
        rows = self.registry[:-1]
        self.assertRaises(ValueError,ledger.check_keys,rows)
        self.assertRaises(ValueError,ledger.check_keys,[*rows,rows[0]])
        self.assertRaises(ValueError,ledger.check_keys,self.registry[::-1])
        other = deepcopy(self.registry)
        other[0].update(status="invalid_expression",rule={"rank":"0"})
        self.assertRaises(ValueError,ledger.check_keys,other)

    def test_incomplete_delivery(self):
        with (patch.object(gate.plan,"locked",return_value={}),
              patch.object(gate.consumption,"earlier",return_value=([],None)),
              patch.object(gate.observed,"acquire") as read):
            self.assertRaises(ValueError,gate.accepted,"9"*64)
            read.assert_not_called()

    def test_replay(self):
        small = self.episodes[:2]
        with TemporaryDirectory() as folder:
            f = Path(folder).resolve()/"data.local"
            proof = ledger.create(f,small,self.registry)
            self.assertEqual(ledger.replay(f,small,self.registry,proof),proof)
            self.assertEqual(proof["counts"]["targets"],2)
            self.assertRaises(FileExistsError,ledger.create,f,small,self.registry)
            self.assertRaises(ValueError,ledger.replay,f,small,self.registry,{**proof,"sha256":"0"*64})
            self.assertRaises(ValueError,ledger.replay,f,small[:1],self.registry,proof)
            damaged = f.with_name("changed.local")
            data = f.read_bytes()
            edited = data.replace(b'"index":0',b'"index":1',1)
            self.assertNotEqual(data,edited)
            e.put(damaged,edited)
            self.assertRaises(ValueError,ledger.replay,damaged,small,self.registry,proof)

    def test_no_early_access(self):
        with (patch.object(gate,"certified",side_effect=ValueError("no certificate")),
              patch.object(reveal.intake,"archive") as source):
            self.assertRaisesRegex(ValueError,"no certificate",reveal.obtain,"a"*64)
            source.assert_not_called()

    def test_disk_error_before_access(self):
        example = {"observations":"1"*64,"projection":{}}
        with (patch.object(gate,"certified",return_value=example),
              patch.object(gate,"files",return_value=(1,2,3)),
              patch.object(gate,"released",return_value=(self.registry,self.dates,self.roles,
                                                          self.episodes,None,None)),
              patch.object(ledger,"replay",side_effect=ValueError("replay stopped")),
              patch.object(reveal.intake,"archive") as source):
            self.assertRaisesRegex(ValueError,"replay stopped",reveal.obtain,"b"*64)
            source.assert_not_called()

    def test_allowed_final_read(self):
        requests = []
        def read(i,v):
            requests.append([i,v])
            return fake.synthetic(i,v)
        labels = reveal.targets(self.dates,self.roles,self.initial,read)
        self.assertEqual(requests,[[i,2] for i in self.roles["test"]])
        self.assertEqual(labels,[int(i%7<2) for i in self.roles["test"]])
        summary = reveal.outcome_details("9"*64,labels)
        self.assertEqual(summary["stable"]+summary["changed"],230)
        self.assertEqual(summary["ordered"],e.sha(e.pack(labels)))
        self.assertRaises(ValueError,reveal.outcome_details,"9"*64,[False]*230)

    def test_stages(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            public = ["PLAN","INPUT","SEALED","CHECKED","REVEALED"]
            state = {name:root/name for name in public}
            priv = [root/f"private{n}" for n in range(3)]
            with patch.multiple(gate,**state), patch.object(gate,"files",return_value=priv):
                for j,name in enumerate(public):
                    gate.ensure_closed(j)
                    e.put(state[name],b"synthetic\n")
                    self.assertRaises(ValueError,gate.ensure_closed,j)
                self.assertRaises(ValueError,gate.ensure_closed,False)
                self.assertRaises(ValueError,gate.ensure_closed,5)
