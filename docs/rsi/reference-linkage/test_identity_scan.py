import unittest

import identity_scan as s
from reading import key,record_tags
from test_admission import paper


class WholeFrame(unittest.TestCase):
    def test_namespaces(self):
        r=paper(10)
        tags=record_tags(r)
        p=s.Matcher(tags)
        row=[r["i"],[r["c"]],r["t"],r["ascii"],[[r["d"],key("tag")]],[],None]
        self.assertEqual(p.stream([(0,row)],1),tags)
        self.assertEqual(p.lookup({s.prior.history.compact(v) for v in tags}),tags)
        with self.assertRaises(ValueError):
            p.stream([(1,row)],1)
        with self.assertRaises(ValueError):
            p.stream([(0,row)],2)

    def test_title_markers(self):
        title,doi=key("title"),key("doi")
        x=s.Matcher({"r"+title,"r"+doi})
        row=["8",[],None,None,[[key("d"),doi]],None,[0,0,0,0,title]]
        self.assertEqual(x.stream([(0,row)],1),{"r"+title,"r"+doi})

    def test_overlaps(self):
        rows=[paper(i)|dict(cluster=str(i)) for i in range(1,6)]
        found={reason:record_tags(r) for reason,r in zip(s.ROOTS[:4],rows)}
        found[s.ROOTS[1]].update(record_tags(rows[0]))
        kept,report=s.screen(rows,found,set())
        self.assertEqual(kept,[rows[-1]])
        self.assertEqual(report["flow"]["first_input"],1)
        self.assertEqual(report["marginal"]["first_input"],2)
        self.assertFalse(s.screen(rows,found,set(rows[-1]["serials"]))[0])
