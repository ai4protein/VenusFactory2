from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json, unittest

import assignment as module
import visible as v
from test_chronology import fake


def row(k):
    return dict(number=k,status="covered",year=2015,links=[1,2,3,4,5,6,7,8],title="x",doi="y")


class Blinding(unittest.TestCase):
    def test_mask(self):
        mask = {2,8}, {v.digest(b"5")}
        data = [row(31), dict(row(32),links=[]),dict(number=30,status="absent")]
        a, b, _ = v.separate(data,mask)
        opened = json.loads(a)
        outcomes = json.loads(b)
        known = set(opened[0]["seeds"])
        target = set(outcomes["hold"][0])
        self.assertEqual(v.validate(opened,[31,32,30],2015,mask),None)
        self.assertEqual(len(known), 2)
        self.assertEqual(len(target), 3)
        self.assertTrue(known.isdisjoint(target))
        self.assertEqual(known|target,{1,3,4,6,7})
        self.assertEqual(outcomes["hold"][1:], [[],None])
        self.assertNotIn("hold",opened[0])
        second, sealed, _ = v.separate(data,mask)
        self.assertEqual(a,second)
        self.assertNotEqual(b,sealed)

    def test_no_reference_order(self):
        data = row(31)
        a, b, _ = v.separate([data],(set(),set()))
        data["links"].reverse()
        x, y, _ = v.separate([data],(set(),set()))
        self.assertEqual(a,x)
        self.assertEqual(json.loads(b)["hold"],json.loads(y)["hold"])

    def test_no_outcome_read_on_replay(self):
        with TemporaryDirectory() as root:
            top = Path(root)
            cache, other = top/"a", top/"b"
            payload = v.wire({"data":[dict(pmid=123,title="X",doi=None,pubYear=2012,citedPmids=[4,6])]})
            def guard(path,*args,**kwargs):
                if other in path.parents:
                    raise AssertionError("Opened protected outcomes")
                return original(path,*args,**kwargs)
            original = Path.open
            with patch.multiple(v,CACHE=cache,PROTECTED=other,PUBLIC=top/"attempts",LOG=cache/"requests"), \
                 patch.object(v,"batches",return_value=[(2012,[123])]), \
                 patch.object(v.ch,"FIRST",top/"initial"),patch.object(v.time,"sleep"), \
                 patch.object(v.bg,"retrieve",return_value=payload) as send:
                v.ch.FIRST.write_bytes(b"first")
                specimen = v.project({},(set(),set()),True)
                with patch.object(Path,"open",guard):
                    self.assertEqual(specimen, v.project({},(set(),set()),False))
                    self.assertEqual(send.call_count,1)
                shown, = cache.glob("*.json")
                shown.write_bytes(shown.read_bytes()+b" ")
                with self.assertRaises(ValueError):
                    v.project({},(set(),set()),False)

    def test_incomplete_panel(self):
        for n in (0,1,15,16,17,32,79,80,100):
            clusters = {str(i):[i+1] for i in range(n)}
            blocks, use = module.block(clusters)
            self.assertEqual(use["repetitions"],min(n//16,5))
            self.assertEqual(use["used"]+use["excess"],n)
            self.assertEqual(len(blocks),16*min(n//16,5))

    def test_schedule_and_integrity(self):
        data = {y:[fake(10000*y+i,y,j=f"j{y}.{i//4}") for i in range(801)]
                for y in module.DEVELOPMENT}
        panels, report = module.schedule(data)
        audit = module.verify(data,panels)
        self.assertEqual(audit["used"],sum(k["used"] for k in report.values()))
        self.assertEqual(report["fit"]["journals"],50)
        self.assertEqual(report["diagnostic"]["journals"],67)
        flipped = {k:list(reversed(v)) for k,v in data.items()}
        self.assertEqual(module.schedule(flipped),(panels,report))
        panels["diagnostic"][0][0] = panels["2020"][0][0]
        with self.assertRaises(ValueError):
            module.verify(data,panels)


if __name__=="__main__":
    unittest.main()
