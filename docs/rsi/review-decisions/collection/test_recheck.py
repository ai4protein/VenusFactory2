import unittest,json
from test_lookup import xml,paper
import recheck as rc

class Tests(unittest.TestCase):
    def test_version(self):
        raw=paper().replace("<MedlineCitation>",'<MedlineCitation VersionID="A">')
        self.assertTrue(rc.decode("efetch",["42"],xml(raw))[0]["marked"])
        self.assertFalse(rc.decode("efetch",["42"],xml(paper()))[0]["marked"])
    def test_linked(self):
        raw=paper(42,links=True).replace("<CommentsCorrections/>","<CommentsCorrections><PMID>43</PMID></CommentsCorrections>")
        data=xml(raw,paper(43))
        a=rc.w.decode("efetch",["42","43"],data)
        b=rc.decode("efetch",["42","43"],data)
        self.assertEqual(b[0]["neighbors"],["43"])
        results,changed,links,impacted=rc.merged(a,b)
        self.assertEqual((changed,links,impacted),(set(),{"43"},{"42","43"}))
        self.assertTrue(all(r["links"] for r in results))
    def test_cannot_add(self):
        a=rc.w.decode("efetch",["42"],xml(paper()))
        b=rc.decode("efetch",["42"],xml(paper(year=2016)))
        rows,changed,*_=rc.merged(a,b)
        self.assertEqual(changed,{"42"})
        self.assertTrue(rows[0]["links"])
        with self.assertRaises(ValueError):rc.merged(a,[])
    def test_warnings(self):
        for w in ("warninglist","errorlist"):
            x={"count":"1","idlist":["1"],w:{"alert":["unknown"]}}
            obj=rc.decode("esearch",[],json.dumps({"esearchresult":x}))
            self.assertTrue(obj["warning"])
    def test_atomic(self):
        r={"total":1,"ids":["1"],"warning":False}
        parts=dict(panels=[(["a","b"],r)],flagged={"c"})
        q={"a":["b"],"b":["a"]}
        for snapshot,votes in [(r,({"c"},0,0)),(dict(r,warning=True),({"a","b","c"},0,1)),
                               (dict(r,ids=["2"]),({"a","b","c"},1,0))]:
            obs=rc.compare(parts,q,{"a":"1"},lambda _:snapshot)
            self.assertEqual(obs,votes)
if __name__=="__main__":unittest.main()
