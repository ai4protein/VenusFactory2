import copy
import unittest

import placement as p


def article(j,group="proteomics",n=4):
    return dict(slot=j,venue=str(j),group=group,history=bool(j%2),titles=list(range(17)),
                contexts=list(range(n)),authors=[f"name{j}"])


def sample():
    return [article(i,p.GROUPS[i%2],1+(i%8)) for i in range(120)]


class ReviewRoles(unittest.TestCase):
    def test_roles(self):
        rows=sample()
        a,z=p.allocate(rows)
        self.assertTrue(z["ready"])
        self.assertEqual((a,z),p.allocate(rows[::-1]))
        for label,section in a.items():
            self.assertEqual(len(section["held"]),20)
            self.assertTrue(all(1<=k<=4 for _,k in section["held"]))
            self.assertEqual(z["strata"][label]["held_reviews"],20)
            for series in section["histories"]:
                for key,width in (("audit",7),("delay",5)):
                    self.assertEqual(sum(n for _,n in series[key]),width)
                    self.assertTrue(all(1<=k<=5 for _,k in series[key]))

    def test_different_author(self):
        a,b,c,d=sample()[:4]
        a["authors"]=b["authors"]
        c["venue"]=d["venue"]
        selected,summary=p.unique([a,b,c,d])
        self.assertEqual(len(selected),2)
        self.assertEqual(summary["author_exclusions"],1)
        self.assertIn(d,selected)

    def test_no_extra(self):
        rows=[article(i,n=5) for i in range(3)]
        result,info=p.allocate(rows)
        self.assertFalse(info["ready"])
        self.assertEqual(len(result["proteomics"]["left"]),2)
        self.assertFalse(result["proteomics"]["histories"])

    def test_fit(self):
        rows=[article(1,n=4),article(2,n=2),article(3,n=5)]
        pool={r["slot"]:r for r in rows}
        result=p.fill(pool,7,"classes",1,"audit")
        self.assertEqual(result,[[3,5],[2,2]])
        self.assertEqual(p.fill(pool,3,"classes",1,"delay"),[[1,3]])

    def test_corruption(self):
        rows=sample()
        section=p.allocate(rows)[0]["proteomics"]
        series=copy.deepcopy(section)
        series["held"].append(series["histories"][0]["delay"][0])
        pool={r["slot"]:r for r in rows[::2]}
        with self.assertRaises(ValueError):
            p.examine(series,pool,set(),set(),set())
        for k,v in (("authors",[]),("contexts",[1,1]),("titles",[1]),("slot",False),("group","test")):
            with self.assertRaises(ValueError):
                p.unique([rows[0]|{k:v}])
