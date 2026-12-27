"""Offline campaign tests with only synthetic results."""
from unittest import TestCase
from unittest.mock import patch
import campaign as c
import support as s


def article(sign):
    return {"scores":[[int(sign==x),1,int(sign==x)] for x in (1,-1)]}


def group(a,b):
    return [article(0),article(a),article(b)]


def study():
    rows=[group(i,j) for i in (-1,1) for j in (-1,1)]*10
    return dict(groups=rows,component=list(range(40)),selected=40,status={"complete":40},
                documents={"used":120},events={"xml":{"success":120}})


class Campaign(TestCase):
    def test_selection(self):
        data={("abc","abc"):{y:[str(i) for i in range(9)] for y in c.YEARS}}
        original=c.select(data)
        self.assertEqual(len(original),1)
        self.assertEqual(len(original[0]),3)
        self.assertEqual(len(original[0][0]),c.DEPTH)
        for v in data[("abc","abc")].values():
            v.reverse()
        self.assertEqual(original,c.select(data))
        data[("abc","abc")][c.YEARS[1]]=[]
        self.assertFalse(c.select(data))

    def test_component(self):
        self.assertEqual(c.components([{1,2},{3},{2,4},{3,4},{7}]),[0,0,0,0,4])

    @patch("campaign.log")
    @patch("campaign.fetch")
    @patch("campaign.links.parse")
    def test_first(self,parse,fetch,log):
        parse.side_effect=[("no_query",{},None)]+[("used",{},(i,{i})) for i in range(3)]
        outcome,why,_,(rows,people)=c.screen((0,[["a","b","c"]]*3))
        self.assertEqual((outcome,rows,people),("complete",[0,1,2],{0,1,2}))
        self.assertEqual([v.args[1] for v in fetch.mock_calls],["xml-0-0-0","xml-0-0-1","xml-0-1-0","xml-0-2-0"])

    @patch("campaign.log")
    @patch("campaign.fetch")
    @patch("campaign.links.parse")
    def test_losses(self,parse,fetch,log):
        parse.return_value=("used",{},(1,{1}))
        job=(0,[["a","b","c"]]*3)
        self.assertEqual(c.screen(job)[0],"overlap")
        self.assertEqual(fetch.call_count,2)
        fetch.side_effect=TimeoutError()
        self.assertEqual(c.screen(job)[0],"incomplete0")
        self.assertEqual(fetch.call_count,3)

    def test_requests(self):
        with self.assertRaises(ValueError):
            c.request_counts([dict(event="start",label="xml-1")])
        result=c.request_counts([dict(event=e,label="xml-1",kind="HTTPError",code=500)
                                 for e in ("start","failed","start","success")])
        self.assertEqual(result["failures"],[["xml","HTTPError",500,1]])


class Checks(TestCase):
    def test_boundary(self):
        d=study()
        self.assertTrue(s.support(d)["advance"])
        d["component"][:9]=[0]*9
        self.assertFalse(s.support(d)["checks"]["largest"])
        d=study()
        d["documents"]["unavailable"]=7
        self.assertFalse(s.support(d)["checks"]["coverage"])

    def test_one_sided_rollback(self):
        d=study()
        d["groups"]=[group(-1,-1)]*12+[group(1,-1)]*8+[group(0,1)]*8+[group(0,0)]*12
        checks=s.support(d)["checks"]
        self.assertEqual([k for k,v in checks.items() if not v],["rollback_sign"])

    def test_no_success(self):
        d=dict(groups=[],component=[],selected=1,status={"incomplete0":1},
               documents={"unavailable":1},events={"xml":{"failed":3}})
        self.assertFalse(s.support(d)["checks"]["coverage"])

    def test_contrast(self):
        actual=s.opportunity([(-1,-1),(-1,1),(1,-1),(1,0),(0,-1)])
        self.assertEqual([actual[key] for key in ("keep_vs_follow_w1","keep_vs_follow_w1_reversed",
                                                "flip","repeat","informative_both","w2_different")],
                         [2,1,2,1,3,4])

    def test_tie(self):
        row={"scores":[[1,3,1],[0,2,1]]}
        self.assertEqual([s.sign(row,m) for m in ("fixed","unique","uniform")],[1,0,-1])
        d=study()
        for g in d["groups"]:
            for w in g:
                for r in w["scores"]:
                    r[1:]=[2,1]
        self.assertFalse(s.support(d)["checks"]["tie_resistance"])
        self.assertTrue(s.support(d)["checks"]["repeat"])
