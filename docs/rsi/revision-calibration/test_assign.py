import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import sys

from assign import (ALLOWED,BASE, FLOW, LEDGER, checked, episodes, flatten, guard, read_part)
from collect import paper
from gather import features


class Assignment(unittest.TestCase):
    def setUp(self):
        self.rows = {str(i):(2000+i//20,format(10*(i+1)+i%3*2,"064x"),paper(str(i)),"")
                     for i in range(6)}
        self.selected = {p:[str(k),str(k+3)] for k,p in enumerate(ALLOWED)}
        self.index = {str(i):i+1 for i in range(6)}

    def test_access(self):
        seen = []
        def only(raw,indices):
            seen.append(indices)
            return "name",{i:"x" for i in indices}
        with patch.dict(sys.modules, {"cells":SimpleNamespace(project=only)}):
            for k,p in enumerate(ALLOWED):
                read_part(None,self.index,self.rows,self.selected,p)
                self.assertEqual(seen[-1],{k+1,k+4})
            with self.assertRaises(ValueError):
                read_part(None,self.index,self.rows,self.selected,"evaluation")
            self.rows["5"] = (2000,format(7,"064x"),"x","")
            with self.assertRaises(ValueError):
                read_part(None,self.index,self.rows,self.selected,"calibration")
            self.assertEqual(len(seen),3)

    def test_no_reuse(self):
        for bad in (["0","0"],["0","1"],[]):
            self.selected["fit"] = bad
            with self.assertRaises(ValueError):
                guard(self.selected,self.rows)

    def test_time(self):
        rows = {str(i):(1980+i//17,"x","","") for i in range(51)}
        journals = episodes(rows)
        chosen = flatten(journals)
        self.assertEqual(len(set(chosen)),48)
        self.assertEqual(len(journals[0]),2)
        self.assertEqual(episodes(dict(reversed(list(rows.items())))),journals)
        self.assertFalse(episodes(dict(list(rows.items())[:34])))

    def test_features(self):
        data = [{"id":i, "title":i, "source":"MED", "journalTitle":"J"} for i in ("0","1")]
        from collect import bibliographic
        rows = {v["id"]:bibliographic(v) for v in data}
        def read(batch):
            raw = json.dumps({"hitCount":len(data),"resultList":{"result":data}}).encode()
            return features(raw,batch,rows)
        self.assertEqual(read(["0","1"]),list(reversed(read(["1","0"]))))
        with self.assertRaises(ValueError):
            read(["0","1","2"])
        data[0]["title"] = "changed"
        with self.assertRaises(ValueError):
            read(["0","1"])

    def test_pins(self):
        checked(BASE/"flow.json",FLOW)
        checked(BASE/"retrieval.jsonl",LEDGER)
