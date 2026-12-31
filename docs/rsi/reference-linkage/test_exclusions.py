from collections import defaultdict
import unittest

import exclusions as x
from test_admission import paper
from reading import key,record_tags


def records(n):
    rows=[]
    data=[]
    for k in range(1,n+1):
        r=paper(k)|dict(cluster=str(k),serials=[str(k)])
        rows.append(r)
        v=dict(state="parsed",source=dict(keys=sorted(record_tags(r)),authors=[str(k)],serials=[str(k)]),
               refs=[dict(keys=["t"+key(f"work/{k}/{i}")],numbers=[]) for i in range(14)],
               links=[[i,i] for i in range(4)])
        data.append(v)
    return rows,data


def apply(rows,data,hits=None,additional=(),authors=(),pilot_serials=(),pilot_names=(),prior=()):
    return x.filter_records(rows,data,hits or {},set(authors),
                            (set(prior),set(pilot_serials),set(pilot_names)),rows+list(additional))


class DisjointWork(unittest.TestCase):
    def test_transitive(self):
        a=x.Union()
        a.join(("x","y"))
        a.join(("p","q"))
        a.join(("y","p"))
        self.assertEqual(a.root("q"),a.root("x"))
        self.assertFalse(a.touched(["never"]))

    def test_probes(self):
        terms={"t"+key("x"),"d"+key("y"),"a"+key("z")}
        items=x.probes(terms,{"555","444"})
        self.assertEqual({v["i"] for v in items},{"555","444"})
        self.assertEqual({v["d"] for v in items if v["d"]},{key("y")})
        self.assertEqual({v["t"] for v in items if v["t"]},{key("x")})
        with self.assertRaises(ValueError):
            x.probes(terms,set())

    def test_catalogues(self):
        keys={"a"+key("alpha"),"r"+key("med/44"),"t"+key("title"),"p"+key("pmc12"),
              "d"+key("doi"),"r"+key("med/41")}
        table=defaultdict(set)
        for label,value in [("extra_med","44"),("extra_pmc","pmc12"),("titles","title"),
                            ("all_probes","alpha"),("dois","doi")]:
            table[label].add(key(value))
        self.assertEqual(x.earlier_hits(keys,{"41","44"},table,{"41"}),keys)

    def test_sharing(self):
        rows,data=records(4)
        a="t"+key("bridge")
        b="r"+key("oldmark")
        data[0]["refs"][0]["keys"].append(a)
        data[1]["refs"][1]["keys"].extend([a,b])
        data[2]["refs"][2]["keys"].append(b)
        data[3]["refs"][3]["keys"].append("r"+key("med/1"))
        keep,report=apply(rows,data)
        self.assertEqual(report["title_flow"]["shared"],3)
        self.assertEqual(report["title_flow"]["source"],1)
        self.assertEqual([len(d["contexts"]) for d in keep],[3]*4)
        keep,report=apply(rows,data,hits={"old":{b}})
        self.assertEqual(report["title_flow"]["prior"],3)
        self.assertEqual(report["title_flags"]["shared"],3)

    def test_strict(self):
        rows,data=records(7)
        data[0]["source"]["serials"].append("21")
        data[1]["source"]["serials"].extend(["1","20"])
        data[2]["source"]["serials"].append("20")
        data[4]["source"]["keys"].extend(data[5]["source"]["keys"])
        keep,report=apply(rows,data,pilot_serials=["21"],pilot_names=["4"],authors=["7"])
        self.assertEqual(len(keep),1)
        self.assertTrue(keep[0]["history"])
        self.assertEqual(report["source_flow"],dict(pilot_venue=3,pilot_author=1,
                                                     source_duplicate=2,retained=1))

    def test_insufficient(self):
        rows,data=records(4)
        for a,b in ((0,2),(1,3)):
            for j in range(3):
                data[a]["refs"][j]["keys"].extend(data[b]["refs"][j]["keys"])
        keep,report=apply(rows,data)
        self.assertFalse(keep)
        self.assertEqual(report["source_flow"],{"short":4})

    def test_earlier_source(self):
        rows,data=records(4)
        old=paper(222)
        data[0]["refs"][0]["keys"].extend(record_tags(old))
        data[2]=dict(state="type")
        eligible,report=apply(rows,data,additional=[old],prior=record_tags(rows[-1]))
        self.assertEqual(report["source_flow"],dict(retained=2,not_parsed=1,prior=1))
        self.assertEqual(eligible[0]["contexts"],[1,2,3])
