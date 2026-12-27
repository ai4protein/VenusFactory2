from unittest import TestCase,main
from unittest.mock import patch
import json
import frame_counts as f
from word_syntax import check

def make(term,period):
    forms,= [p for p in f.TERMS if p[0]==term]
    names=' OR '.join('"'+s+'"[Title]' for s in forms)
    dates=' OR '.join('"'+str(y)+'"[Date - Publication]' for y in (f.YEARS if period=="union" else [period]))
    text=f'(({names}) AND "english"[Language] AND "journal article"[Publication Type] AND "hasabstract"[Filter] AND "haskeyword"[Filter] AND ({dates})) NOT ("protein"[Title] OR "proteins"[Title])'
    return dict(topic=term,year=period,translation=text,flags={},total=11)

class Checks(TestCase):
    def test_queries(self):
        cases=list(f.requests())
        self.assertEqual(len({q[-1] for q in cases}),15)
        for name,year,q,address in cases:
            self.assertNotIn("[tiab]",q.lower())
            self.assertIn("NOT",q)
            self.assertIn("retmax=0",address)
            self.assertEqual(f.audit(make(name,year)),11)
    def test_translation(self):
        x=make("enzyme",2019)
        for group in ('2019/01/01:2019/12/31[Date - Publication]','2019/01/01[Date - Publication] : 2019/12/31[Date - Publication]'):
            check(dict(x,translation=x["translation"].replace('"2019"[Date - Publication]',group)))
    def test_non_equivalent(self):
        x=make("peptide","union")
        for a,b in (("NOT","OR"),("2021","2020"),("peptide","enzyme"),("[Title]","[All Fields]"),
                    ("haskeyword","missing"),("AND","OR"),(" OR "," AND ")):
            with self.assertRaises(ValueError):
                check(dict(x,translation=x["translation"].replace(a,b)))
        with self.assertRaises(ValueError):f.audit(dict(x,flags={"errorlist":1}))
    def test_count_only(self):
        result=dict(count="10",retmax="0",idlist=[],querytranslation="sample")
        def decode(**d):
            return f.project(json.dumps(dict(esearchresult=dict(result,**d))))
        self.assertEqual(decode()["total"],10)
        with self.assertRaises(ValueError):decode(idlist=["1"])
        with self.assertRaises(ValueError):decode(retmax=1)

if __name__=="__main__":main()
