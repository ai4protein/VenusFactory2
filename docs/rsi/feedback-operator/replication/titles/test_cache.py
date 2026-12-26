"""Offline synthetic identities. No real accession or article fields."""
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs

import cache
import identity


def mock(group):
    return cache.pack(dict(hitCount=len(group),resultList=dict(result=[
        dict(id=p,source="MED",title="Test "+p,extra="discard") for p in group])))


class Metadata(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=cache.ROOT)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        (self.folder/"pages-private").mkdir()
        self.groups = [["1","2"],["3"]]
        self.lock = dict(at=cache.now(),plan="test")

    def run_cache(self, first, send):
        cache.fetch(self.folder,"post",self.groups,self.lock,first=first,send=send,pause=lambda _:None)

    def test_forms(self):
        ids = ["1","2"]
        post = cache.request("post",ids)
        self.assertEqual(post.get_method(),"POST")
        self.assertEqual(post.full_url,"https://www.ebi.ac.uk/europepmc/webservices/rest/searchPOST")
        self.assertEqual(parse_qs(post.data.decode()),dict(format=["json"],resultType=["lite"],
                         pageSize=["2"],query=["SRC:MED AND (EXT_ID:1 OR EXT_ID:2)"]))
        for bad in (["02"],["1","1"],["1 x"],["0"],list(map(str,range(1,1002)))):
            with self.assertRaises(ValueError):
                cache.request("post",bad)

    def test_projection(self):
        self.assertEqual(cache.project(mock(["1"]),["1","2"]),{"1":"Test 1"})
        for bad in (mock(["3"]), mock(["1","1"]), mock(["1"]).replace(b"MED",b"PMC"),
                    mock(["1"]).replace(b'"hitCount":1',b'"hitCount":2')):
            with self.assertRaises(ValueError):
                cache.project(bad,["1","2"])

    def test_exclusions(self):
        keys = list(map(str,range(1,8)))
        values = dict(zip(keys, ["Ａ_b", "a b", "c","  ","D","d"]))
        a = identity.title_key("a B")
        groups = {"A":{"1","3","4","5"},"B":{"2","6","7"}}
        summary, local = identity.classify(keys, values, {a}, {a}, {a}, groups)
        self.assertEqual(local["kept"],["3"])
        self.assertEqual(local["omitted"]["1"],["historical_title","mgi_title","upclass_title","duplicate_title"])
        self.assertEqual(summary["first_reason"],dict(historical_title=2,mgi_title=0,
                         upclass_title=0,empty_title=1,not_returned=1,duplicate_title=2))
        self.assertEqual(summary["duplicate_sets"],2)
        self.assertEqual(summary["sources"]["A"]["retained"],1)
        self.assertEqual(summary["sources"]["B"]["retained"],0)
        self.assertEqual(summary["sources"]["B"]["all_reasons"]["upclass_title"],1)
        self.assertEqual(summary["sources"]["B"]["all_reasons"]["duplicate_title"],2)

    def test_global_alias_and_history(self):
        ids = ["1","2","3","4"]
        values = {"1":"Sample","2":"ｓａｍｐｌｅ","3":"Prior","4":"Unique"}
        groups = {"A":{"1","3"}, "B":{"2","4"}}
        summary, doc = identity.classify(ids,values,set(),set(),{identity.title_key("prior")},groups)
        self.assertEqual(doc,dict(kept=["4"],omitted={"1":["duplicate_title"],
                         "2":["duplicate_title"],"3":["upclass_title"]}))
        self.assertEqual(summary["sources"]["A"]["first_reason"]["upclass_title"],1)
        with self.assertRaises(ValueError):
            identity.classify(ids,values,set(),set(),set(),dict(groups,C={"3"}))

    def test_retries_resume_and_tamper(self):
        attempts = []
        def send(_):
            attempts.append(1)
            if len(attempts)==1:
                raise TimeoutError()
            return mock(self.groups[len(attempts)-2])
        self.run_cache(True,send)
        self.run_cache(False,send)
        self.run_cache(False,send)
        self.assertEqual(len(attempts),3)
        values, count, _, _ = cache.replay(self.folder,"post",self.groups,self.lock,False)
        self.assertEqual((set(values),count),({"1","2","3"},2))
        file = self.folder/"pages-private"/"0000.json"
        file.write_bytes(file.read_bytes().replace(b"Test",b"Fake"))
        with self.assertRaises(ValueError):
            self.run_cache(False,send)

    def test_refusal_is_terminal(self):
        def refuse(_):
            raise HTTPError(cache.API,403,"blocked",{},None)
        with self.assertRaises(RuntimeError):
            self.run_cache(True,refuse)
        with self.assertRaises(ValueError):
            self.run_cache(True,lambda _:self.fail())
        self.assertEqual(len(cache.read_ledger(self.folder/"requests.jsonl")),2)

    def test_interruption(self):
        self.run_cache(True,lambda _:mock(self.groups[0]))
        ledger = self.folder/"requests.jsonl"
        # Simulate process termination after the durable page but before logging its final record.
        ledger.write_bytes(ledger.read_bytes().splitlines(keepends=True)[0])
        self.run_cache(True,lambda _:self.fail())
        self.assertEqual(len(cache.read_ledger(ledger)),2)

    def test_incomplete_first_batch_stops(self):
        with self.assertRaises(ValueError):
            self.run_cache(True,lambda _:mock(["1"]))
        with self.assertRaises(ValueError):
            self.run_cache(False,lambda _:self.fail())
