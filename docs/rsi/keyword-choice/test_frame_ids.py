import unittest,json
from unittest.mock import patch
from datetime import date
import frame_ids as f

class Tests(unittest.TestCase):
    def test_lookup(self):
        for t in f.f.TERMS:
            for y in f.f.YEARS:
                link=f.url(t,y,date(y,1,1),date(y,12,31))
                self.assertEqual(link,next(k[-1] for k in f.f.requests() if k[0]==t[0] and k[1]==y).replace("retmax=0","retmax=9999"))
    def test_counts(self):
        x=dict(count="2",idlist=["1","2"],querytranslation="q")
        def read(**flags):
            return f.decode(json.dumps(dict(esearchresult=dict(x,**flags))))
        self.assertEqual(read()["ids"],x["idlist"])
        for edits in (dict(idlist=["1","1"]),dict(count="3"),dict(warninglist={"message":["a"]}),
                      dict(idlist=["1","b"]),dict(errorlist={"bad":"term"})):
            with self.assertRaises(ValueError):read(**edits)
    def test_overlap(self):
        with patch.object(f,"LIMIT",2):
            def resolve(ids):
                def fetch(a,b):
                    if a!=b:return dict(count=3,ids=ids)
                    return dict(count=2,ids=["1","2"] if a.day==1 else ["2","3"])
                return f.interval(date(2019,1,1),date(2019,1,2),fetch)
            self.assertEqual(resolve(["1","2"]),{"1","2","3"})
            with self.assertRaises(ValueError):resolve(["1","4"])
    def test_history(self):
        data={("enzyme",2017):{"1","2","3","4","5","6"},("antibody",2019):{"2","3"},
              ("peptide",2017):{"6","7"}}
        keep,r=f.screen(data,[{"1","7"}],{f.digest(b"4")})
        self.assertEqual(r["duplicates"],3)
        self.assertEqual(r["distinct"],7)
        self.assertEqual(keep[("enzyme",2017)],{"5"})
        self.assertFalse(r["permitted"])
    def test_limit(self):
        for n in [3999,4000]:
            data={(t[0],2018):{str(i*10000+k)for k in range(1,n+1)} for i,t in enumerate(f.f.TERMS)}
            self.assertEqual(f.screen(data,[],set())[1]["permitted"],n==4000)
if __name__=="__main__":unittest.main()
