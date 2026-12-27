"""Synthetic markup. No downloads and no model calls."""
import unittest
from xml.etree.ElementTree import fromstring
from links import candidate, passage, nodes, parse, evaluate, authors, visible, words, numbers

def ref(s="Table 3",rid="z"):
    return f'<xref ref-type="table" rid="{rid}">{s}</xref>'


def probe(s,tail=" apples pears plums sweet round fruit 28"):
    return passage(fromstring("<p>"+s+tail+"</p>"),{"z":("3",)})


def table(n,s="yellow"):
    return f"""<table-wrap id="m{n}"><label>Table {n}.</label>
    <caption><p>{s} apple <xref>7</xref></p></caption>
    <table><thead><tr><th>Price 102</th></tr></thead>
    <tbody><tr><th>Group 502</th><td><p>market 28</p></td></tr></tbody></table></table-wrap>"""


def document(s):
    return ("""<article article-type="research-article" xmlns:xlink="http://www.w3.org/1999/xlink">
    <front><article-meta><article-id pub-id-type="pmc">456</article-id>
    <contrib-group><contrib contrib-type="author"><name><surname>Example</surname>
    <given-names>Tester</given-names></name></contrib></contrib-group>
    <permissions><license xlink:href="https://creativecommons.org/licenses/by/4.0/"/></permissions>
    </article-meta></front><body><sec><title>Results</title>"""+s+
    "</sec></body></article>").encode()


class Markup(unittest.TestCase):
    def test_complete_and_split(self):
        for variant in [ref(),ref("Tab. 3"),"Table "+ref("3"),"Table"+ref("3"),
                        "<italic>Table</italic> <bold>"+ref("3")+"</bold>",
                        "Tbl. No. "+ref("3")]:
            with self.subTest(variant=variant):
                mode,(name,w,n)=probe(variant)
                self.assertEqual(mode,"prefix" if ">3<" in variant else "whole")
                self.assertEqual((name,n),("z",{"28"}))
                self.assertEqual(w,words("apples pears plums sweet round fruit"))
        self.assertEqual(probe("Table "+ref("3")," apples pears plums sweet round fruit")[0],"short")
        self.assertEqual(probe("3 tasty fruit "+ref())[1][2],{"3","28"})

    def test_ambiguous(self):
        for variant in [ref("Table 7"),ref("3"),ref("Tables 3-4"),ref("Table 3A"),ref()+" and "+ref(),
                        ref(rid="z m"),ref(rid="other"),ref()+", <italic>4</italic>",
                        "2 and "+ref(),"<bold>"+ref()+"</bold> and 4",ref()+"-4",
                        ref()+" (b)",ref()+" to 5",ref()+"A",ref()+" and Fig. 2",
                        "Tabs. "+ref("3"),ref()+" and Table 4",ref()+" and (2)",ref()+" <i>2</i>",
                        ref()+" or IV",ref()+" versus <xref rid='z'>3</xref>",
                        ref()+" versus <xref rid='other'>Table 4</xref>"]:
            with self.subTest(variant=variant):
                self.assertIsNone(probe(variant)[1])

    def test_hidden(self):
        for name in ("fn","fig","caption","inline-formula","table-wrap","supplementary-material","sup"):
            hidden=f"<{name}>96{ref()}</{name}>"
            self.assertEqual(probe(hidden)[0],"references")
            self.assertEqual(probe(hidden+" "+ref())[1][2],{"28"})
        self.assertEqual(visible(fromstring("<p>cl<i>oc</i>k<sup>33</sup>sun</p>")),"clock sun")
        self.assertEqual(numbers(visible(fromstring("<p>2<xref>65</xref>4</p>"))),{"2","4"})

    def test_scope(self):
        doc=fromstring(document("<fig><caption><p>bad</p></caption></fig><sec sec-type='methods'><p>skip</p></sec><sec><title>Methods</title><p>bad</p></sec><p>ok</p>"))
        self.assertEqual([p.text for p in nodes(doc.find("body"),"p")],["ok"])

    def test_cells(self):
        lab,head,num,body=candidate(fromstring(table(1)))
        self.assertEqual((lab,num),("1",{"28"}))
        self.assertEqual(head,words("yellow apple price"))
        self.assertEqual(body-head,{"group","market"})
        self.assertIsNone(candidate(fromstring(table(1).replace("market 28",""))))

    def test_tied(self):
        q=("m2",words("fruit price"),{"28"})
        cs={f"m{n}":candidate(fromstring(table(n))) for n in range(1,5)}
        scores=evaluate("unit",q,cs)
        self.assertEqual([s[1:] for s in scores],[[4,1]]*4+[[1,0]]*2)
        self.assertEqual(evaluate("unit",q,cs),scores)

    def test_full(self):
        raw=document(table(1)+table(2)+"<p>Some pears are round and other fruits cost 28 in Table "+ref("2","m2")+".</p>")
        reason,counts,(row,names)=parse(raw,"PMC456")
        self.assertEqual((reason,counts,row["split"],row["partial"]),("used",{"prefix":1},1,0))
        self.assertEqual(names,{("name","example","tester")})
        for before,after,reason in [(b"/by/",b"/by-nc/","license"),(b"456",b"457","identity"),
                                    (b"Table 1.",b"Table 2.","table_format"),
                                    (b'author"',b'editor"',"author"),
                                    (b"Results",b"Other","no_query")]:
            self.assertEqual(parse(raw.replace(before,after),"PMC456")[0],reason)
        self.assertEqual(parse(b"<!ENTITY","PMC456")[0],"entity")

    def test_partial(self):
        a=fromstring('<article-meta><contrib-group><contrib contrib-type="author">'
                     '<contrib-id contrib-id-type="orcid">0000-0000-0000-000X</contrib-id>'
                     '</contrib></contrib-group></article-meta>')
        self.assertEqual(authors(a),({("id","000000000000000x")},True))
