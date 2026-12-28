import json
import unittest
from copy import deepcopy
import sample
import check_groups


class Ranges(unittest.TestCase):
    def test_count(self):
        items=list(sample.quarters())
        self.assertEqual((items[0][0],items[-1][-1]),(sample.LO,sample.HI))
        for x,y in zip(items,items[1:]):
            self.assertEqual((y[0]-x[1]).days,1)
        self.assertEqual(sample.traverse(lambda _,n:753 if n<=13 else 752),48)

    def test_receipt(self):
        log=[dict(stage="request",state="failed",page=1,request="r",attempt=i,http=503)
             for i in range(1,5)]
        log.append(dict(stage="divide",state="ok",page=1,request="r",total=None))
        self.assertEqual(sample.verified(log),log[-1:])
        for k,v in (("http",200),("page",2),("attempt",4),("request","x")):
            bad=deepcopy(log)
            bad[0][k]=v
            with self.assertRaises(ValueError):
                sample.verified(bad)

    def test_projection(self):
        span=next(sample.quarters())
        row=dict(source="MED",id="18",title="A title",journalIssn="1234-6789;1111-2222;",
                 firstPublicationDate=str(span[0]),hasLabsLinks="N",hasDbCrossReferences="Y")
        records=sample.parse(json.dumps(dict(hitCount=1,resultList=dict(result=[row]))),span)
        a,y=records["rows"][0]
        self.assertEqual(y[1],[0,1])
        self.assertEqual(a["aliases"][0],sample.hashed("judge-issn/11112222"))
        b,_=sample.normalize(dict(row,id="19",hasLabsLinks="x"),span)
        self.assertFalse(b["ok"])
        t,g,n=sample.assign([a,b])
        self.assertEqual((t,g,n),([],{},0))
        check_groups.check([a,b],t,g)
