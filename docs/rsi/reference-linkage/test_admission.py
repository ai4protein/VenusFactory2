from collections import defaultdict
import unittest

import admission as a
from test_frame import record,projected


def paper(i,group="classes",**changes):
    return dict(projected(i,2026,firstPublicationDate="2026-08-01",**changes),stratum=group,issue=True)


def source(**changes):
    item=record(3,2026,**changes)
    return a.pack(dict(request=dict(resultType="lite",queryString=a.scope.query("classes"),pageSize=1000),
                       hitCount=1,resultList=dict(result=[item])))


class Selection(unittest.TestCase):
    def test_period(self):
        for t in ("2026-02-01","2026-07-31","2025-12-31"):
            with self.assertRaises(ValueError):
                a.parse(source(firstPublicationDate=t),"classes",1)
        for t in ("2026-08-01","2026-01-31"):
            data=a.parse(source(firstPublicationDate=t,pubYear="2026"),"classes",1)
            self.assertTrue(data["records"][0]["issue"])
            self.assertNotIn(b"Example",a.pack(data))

    def test_wrong_query(self):
        for k,n in (("proteomics",1),("residual",1),("classes",0),("classes",2)):
            with self.assertRaises(ValueError):
                a.parse(source(firstPublicationDate="2026-09-15"),k,n)

    def test_conflicts(self):
        pieces=[paper(k) for k in range(1,9)]
        pieces[0]["issue"]=False
        pieces[1]["c"]=pieces[2]["c"]
        index=defaultdict(set)
        index["all_probes"].add(pieces[6]["d"])
        initial=[paper(40,doi="10.1000/example.4")]
        past=[paper(50,title="Example 5")]
        kept,summary=a.disposition(pieces,initial,past,{"1","3","5","6"},index)
        self.assertEqual(kept[0]["i"],"8")
        detail=summary["groups"]["classes"]
        self.assertEqual(detail["flow"],dict(zip(a.ORDER,[1,2,1,1,1,1,1])))
        self.assertEqual(detail["marginal"]["structured"],4)

    def test_both_strata(self):
        example=[paper(1),paper(2,"proteomics")]
        index=defaultdict(set)
        kept,summary=a.disposition(example,[],[],set(),index)
        self.assertEqual(len(kept),2)
        self.assertEqual(summary["components"],1)
        example[1]["ascii"]=example[0]["ascii"]
        self.assertFalse(a.disposition(example,[],[],set(),index)[0])

    def test_extra_signatures(self):
        row=paper(12)
        for field,key in (("extra_med",a.frame.old.key(row["i"])),
                          ("extra_pmc",a.frame.old.key(row["c"].lower())),
                          ("extra_dois",row["d"]),("extra_ascii",row["ascii"])):
            index=defaultdict(set)
            index[field].add(key)
            self.assertEqual(a.catalogue_hits(row,index),[field])
