from copy import deepcopy
from collections import Counter
import unittest
from xml.etree import ElementTree as ET
import passages as p
import report as r


def sample():
    tables=[]
    fragments=[]
    for i,k in enumerate(("neutral","social","regional"),1):
        tables.append(f'<table-wrap id="X{i}"><label>Table {i}</label><caption><title>{k} inventory</title></caption>'
                      f'<table><thead><tr><th>{k}</th></tr></thead><tbody><tr><td>{i+20}</td></tr></tbody></table></table-wrap>')
        fragments.append(f'<p>{k} district totals increased several points reaching {i+20} '
                         f'<xref ref-type="table" rid="X{i}">Table {i}</xref></p>')
    return ('<article article-type="research-article" xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<front><article-meta><article-id pub-id-type="pmc">7</article-id>'
            '<permissions><license xlink:href="https://creativecommons.org/licenses/by/4.0/"/></permissions>'
            '</article-meta></front><body><sec><title>Results</title>'+
            "".join(tables+fragments)+'</sec></body></article>').encode()


class Screen(unittest.TestCase):
    def test_sample(self):
        reason,counts,row=p.parse(sample(),"PMC7")
        self.assertEqual(reason,"used")
        self.assertEqual(counts,Counter(ok=3,distinct=3))
        self.assertEqual(sum(w[4][0] for w in row["windows"]),1)
        self.assertTrue(all(all(q==[1,1] for q in w[:4]) for w in row["windows"]))
        self.assertEqual(p.parse(sample(),"PMC8")[0],"identity")

    def test_mask(self):
        node=ET.fromstring('<p>text <xref rid="X22" ref-type="table">Table 22</xref> counted 18.8% '
                           '<sup>77</sup> <ext-link>Table 9</ext-link></p>')
        self.assertEqual(p.numbers(p.scrub(node)),{"18.8"})
        self.assertFalse(p.RESIDUAL.search(p.scrub(node)))
        self.assertFalse(p.numbers("group23 67fold X22"))
        self.assertNotIn("group",p.words("group43"))
        self.assertEqual(p.parse(sample().replace(b"Table 1</xref>",b"Table 12</xref>"),"PMC7"),
                         p.parse(sample(),"PMC7"))

    def test_exclusions(self):
        for before,after,reason in (
            (b"licenses/by/",b"licenses/by-nc/","license"),(b"Results",b"Methods","too_few_targets"),
            (b'reaching 21',b'reaching 21 see Table 1',"too_few_targets"),
            (b'rid="X1"',b'rid="X1 X2"',"too_few_targets"),
            (b'reaching 21',b'reaching <xref ref-type="table" rid="X2">Table 2</xref>21',"too_few_targets"),
            (b'id="X1"',b'id="X3"',"table_format")):
            self.assertEqual(p.parse(sample().replace(before,after),"PMC7")[0],reason)
        self.assertEqual(p.parse(b"<!ENTITY", "PMC7")[0],"entity")

    def test_support(self):
        row=p.parse(sample(),"PMC7")[2]
        rows=[dict(j=i%8,**deepcopy(row)) for i in range(40)]
        def readings():
            return r.report(dict(documents=rows,articles=dict(used=40,table_count=216)))
        self.assertFalse(readings()["advance"])
        for i in range(16):
            rows[i]["windows"][2][i%2][0]=0
        self.assertTrue(readings()["advance"])
        rows[1]["windows"][2][1][0]=1
        self.assertFalse(readings()["advance"])

    def test_tie(self):
        left=(set(),set(),set())
        c={"red":left,"blue":left,"black":left}
        query=("red",{"other"},{"12"})
        a=p.evaluate("paper",query,c)
        b=p.evaluate("paper",query,dict(reversed(list(c.items()))))
        self.assertEqual(a[:4],b[:4])
        self.assertEqual(a[0][1],3)
        self.assertNotEqual(a[4],b[4])
