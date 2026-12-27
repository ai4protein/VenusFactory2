"""Full chronological dry run on constructed bibliographies with mocked delivery."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import json

import numpy as np

import bank
import direction
import episodes as e
import evaluation as ev
import learning as l
import protection
import release as rel
import trajectory as tr
import visible
import writing as w
from tally import digest, wire
from test_writing import receipt


def store(path,value):
    blob = wire(value)
    path.write_bytes(blob)
    return digest(blob)


def construct(public,vault):
    for part in ("visible","withheld","numeric"):
        (vault/part).mkdir()
    for p in (vault,public):
        p.mkdir(exist_ok=True)
    annual = {}
    manifest = {}
    panels = {}
    commitments = {}
    log = []
    counter = 0
    for year in rel.DEVELOPMENT:
        names = (["fit"] if year==2012 else [])+[str(year)]+(["diagnostic"] if year==2020 else [])
        numbers = []
        for name in names:
            blocks = []
            for index in range(2 if name=="fit" else 16):
                numbers.append(100000+counter)
                blocks.append([numbers[-1]])
                counter += 1
            panels[name] = blocks
            commitments[name] = dict(assignment=digest(wire(blocks)))
        annual[str(year)] = numbers
        records = [dict(number=i,year=year,status="covered",doi=None,title=digest(str(i).encode()),
                        links=list(range(1,21))) for i in numbers]
        shown,held,stats = visible.separate(records,(set(),set()))
        token = digest(direction.address(numbers).encode())
        (vault/"visible"/(token+".json")).write_bytes(shown)
        (vault/"withheld"/(token+".json")).write_bytes(held)
        for row in json.loads(shown):
            k = str(row["number"])
            items = tuple(i for i in range(1,31) if i not in row["seeds"])
            raw = np.array([[(j*i)%11 for i in range(1,13)] for j in items],dtype=np.int64)
            blob = bank.encode(bank.f.Table(items,raw))
            manifest[k] = digest(blob)
            (vault/"numeric"/(k+".bin")).write_bytes(blob)
        log.append(dict(plan=protection.PLAN,year=year,attempt=1,utc="2020-01-01T00:00:00+00:00",
                        status=200,size=10000,response=digest(b"test"),shown=digest(shown),
                        protected=digest(held),missing=0,request=token,count=len(records),**stats))
    mf = store(vault/"numeric"/"manifest.json",manifest)
    roster = store(vault/"first_pass.json",annual)
    first = store(public/"first_pass.json",dict(allocation=roster,protocol=rel.PLAN))
    req = store(public/"question_requests.json",dict(eligibility=first,protocol=rel.PLAN,attempts=log))
    assignment = store(vault/"assignment.json",dict(panels=panels))
    pin = store(public/"assignment.json",dict(protocol=rel.PLAN,schedule=commitments,assignment=assignment,
                                               first=first,questions=req))
    blind = store(public/"blind.json",dict(schedule=pin,manifest=mf))
    origin = store(public/"eligibility.json",{})
    bank_hash = store(vault/"masks.json",dict(excluded=[],probes=[]))
    mask = bank_hash
    (public/"MEASUREMENT.md").write_bytes((w.ROOT/"MEASUREMENT.md").read_bytes())
    return blind,mask,origin,log


def deliver(path,key,msg,fields,timeout):
    g,arm,i = key.split("-")
    j = (int(i)+3*int(g[1:])+w.ARMS.index(arm))%12
    rule = dict(l.START,base=[int(v==j)*100 for v in range(12)],update=["add","last","mean"])
    receipt(path,key,msg,fields,timeout,program=rule)


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.enterContext(redirect_stdout(StringIO()))
        self.vault = Path(tmp)/"vault"
        self.vault.mkdir()
        public = Path(tmp)/"public"
        blind,mask,origin,self.log = construct(public,self.vault)
        self.enterContext(patch.multiple(rel,ROOT=public,BLIND=blind,MASK=mask,ORIGIN=origin))
        self.enterContext(patch.object(tr,"BLIND",blind))
        self.calls = self.enterContext(patch.object(w.delivery,"invoke",side_effect=deliver))

    def test_chronological_process_contract(self):
        import rounds

        counts = []
        def worker(cmd,check,cwd):
            self.assertTrue(check)
            self.assertEqual(Path(cmd[-2]),self.vault)
            self.assertEqual(cwd,w.ROOT)
            phase = int(cmd[-1])
            script = Path(cmd[-3]).name
            counts.append((phase,script))
            if script=="release.py":
                rel.isolate(self.vault,phase,False)
            elif script=="evaluation.py":
                ev.evaluate(self.vault,phase)
            else:
                self.fail("unrecognized worker")
        with patch.object(rounds.subprocess,"run",side_effect=worker):
            rounds.run(self.vault,1,True)
            self.assertEqual(counts,[(1,"release.py"),(1,"evaluation.py")]*2)
            rounds.run(self.vault,1,True)
            self.assertEqual(len(counts),4)
            rounds.run(self.vault,1,False)
            self.assertEqual(len(counts),6)
            self.assertEqual(self.calls.call_count,6)
            (self.vault/"verified-1.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError,"acceptance drift"):
                rounds.run(self.vault,2,True)
            self.assertEqual(self.calls.call_count,6)

    def test_disk_conflict_before_open(self):
        w.conduct(self.vault,[],True)
        path = self.vault/"calls-1.json"
        path.write_bytes(path.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"calls changed"):
            rel.isolate(self.vault,1,False)
        self.assertFalse((self.vault/"scoring").exists())

    def test_entire_path(self):
        root = self.vault
        for g in range(1,6):
            with self.assertRaises(ValueError):
                rel.isolate(root,g,False)
            tr.advance(root,g-1,next_live=True)
            rel.isolate(root,g,False)
            with self.assertRaises(ValueError):
                rel.isolate(root,5,True)
            self.assertFalse((root/"scoring"/"diagnostic.json").exists())
            if g==5:
                names = set(json.loads((root/"scoring"/"2020.json").read_bytes()))
                self.assertEqual(len(names),16)
            ev.evaluate(root,g)
            ev.evaluate(root,g)
            with self.assertRaises(ValueError):
                tr.permissions(root,5,diagnostic=True)
            if g<5:
                before = self.calls.call_count
                with self.assertRaises(ValueError):
                    tr.advance(root,g,next_live=True)
                self.assertEqual(before,self.calls.call_count)
            store(root/f"verified-{g}.json",dict(stamp=digest((root/f"closed-{g}.json").read_bytes())))
        self.assertEqual(self.calls.call_count,102)
        rel.isolate(root,5,True)
        gate = tr.permissions(root,5,diagnostic=True)
        rows = list(ev.examples(root,"diagnostic",gate))
        self.assertEqual(len(rows),16)
        self.assertTrue(names.isdisjoint(json.loads((root/"scoring"/"diagnostic.json").read_bytes())))
        raw = tr.snapshot(root,2)
        data = json.loads(raw.read_bytes())
        data["decisions"]["linked"][1]["installed"] = "changed"
        store(raw,data)
        with self.assertRaisesRegex(ValueError,"replay checkpoint"):
            tr.advance(root,5)
        self.assertEqual(self.calls.call_count,102)

    def test_direct_call_before_delivery(self):
        original = rel.read
        def guard(p,*a):
            if p.parent.name=="withheld":
                raise AssertionError("unapproved read")
            return original(p,*a)
        with patch.object(rel,"read",guard):
            for g,d in ((1,False),(5,True),(5,False)):
                with self.assertRaises(ValueError):
                    rel.selected(self.vault,g,diagnostic=d)

    def test_no_later_read(self):
        w.conduct(self.vault,[],True)
        original = rel.read
        def guard(path,*args):
            if path.name==self.log[1]["request"]+".json":
                raise AssertionError("future batch")
            return original(path,*args)
        with patch.object(rel,"read",guard):
            self.assertEqual(set(rel.selected(self.vault,1)[1]),{"fit","2012"})
        f = self.vault/"withheld"/(self.log[0]["request"]+".json")
        f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"projection commitment"):
            rel.selected(self.vault,1)

    def test_failed_release_and_altered_inputs(self):
        root = self.vault
        w.conduct(root,[],True)
        rel.isolate(root,1,False)
        with self.assertRaisesRegex(ValueError,"release permission"):
            list(ev.examples(root,"fit","wrong"))
        p = root/"scoring"/"fit.json"
        p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"file commitment"):
            ev.evaluate(root,1)
        with self.assertRaisesRegex(ValueError,"changed output"):
            rel.isolate(root,1,False)
