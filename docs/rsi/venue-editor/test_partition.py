"""Synthetic fixtures only. Never access a private cache."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import partition as p


def panel():
    for journal in range(625):
        n = 10 if journal>=375 else 24*(1+journal%3)+2
        for k in range(n):
            yield {"journal":str(journal), "id":f"{journal}-{k}", "doi":[],
                   "title":f"{journal}-{k}", "index":[f"{2010+k%3}-0000.json",k],
                   "topics":[["x",0],[str(journal),1]]}


def fixture():
    # 375 large and 250 small source journals. Add 125 large journals.
    rows = list(panel())
    for j in range(625,750):
        for k in range(24):
            rows.append(dict(rows[k],journal=str(j),id=f"{j}-{k}",title=f"{j}-{k}"))
    return rows


class JournalTests(unittest.TestCase):
    def test_capacity_never_rounded_up(self):
        for total,target in ((500,300),(559,300),(560,360),(619,360),(620,420),(851,420)):
            self.assertEqual(p.capacity([24]*total+[1]*2500),target)
        for sizes in ([24]*499+[1]*8000,[24]*1120+[1]*2499):
            with self.assertRaises(ValueError):
                p.capacity(sizes)

    def test_order_is_independent_of_input(self):
        rows = fixture()
        old = set(map(str,range(340)))
        folds = p.allocate(rows,old)
        signature = p.signature(folds,old)
        self.assertEqual(folds,p.allocate(reversed(rows),old))
        self.assertEqual(signature["train"]["n"],2500)
        self.assertEqual(signature["dev"]["prior_training"],300)
        for k in ("one","two"):
            self.assertEqual(signature[k]["journals"],100)
            self.assertEqual(signature[k]["prior_training"],20)
        ids = [r["id"] for group in folds.values() for r in group]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(len(rows)-len(ids),375*2)
        folds["one"][0] = dict(folds["one"][0],title=folds["dev"][-1]["title"])
        with self.assertRaisesRegex(ValueError,"publication overlap"):
            p.signature(folds,old)

    def test_cannot_move_or_substitute_outcomes(self):
        with TemporaryDirectory() as tmp,patch.object(p,"YEARS",(2012,)):
            path = Path(tmp)
            name = "2012-0000.json"
            a = [dict(id=str(i),topics=[["x"]]) for i in range(8)]
            b = [[[i%2==0,False]] for i in range(8)]
            def write(file,data):
                raw = p.source.encoded(data)
                file.parent.mkdir(exist_ok=True)
                file.write_bytes(raw)
                return p.records.digest(raw)
            receipt = dict(inputs=write(path/"inputs"/name,a),sealed=write(path/"sealed"/name,b),
                           projected=p.records.digest(p.source.encoded([a,b])))
            digest = write(path/"receipts"/name,receipt)
            m = write(path/"2012-pages.json",{name:digest})
            inv = dict(yearly={"2012":{"manifest":m}})
            folds = {key:[dict(a[i],index=[name,i])] for key,i in zip(p.FOLDS,(2,5,6,3))}
            checks = p.route(folds,inv,path)
            self.assertEqual(len(checks),4)
            self.assertEqual(p.source.read(path/"dev-outcomes.json"),[b[5]])
            folds["one"][0]["id"] = "1"
            with self.assertRaisesRegex(ValueError,"row binding"):
                p.route(folds,inv,path)
            write(path/"sealed"/name,b[::-1])
            with self.assertRaisesRegex(ValueError,"mismatched page"):
                p.route(folds,inv,path)


if __name__=="__main__":
    unittest.main()
