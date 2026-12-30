import unittest

import reading as r


def sample():
    return dict(i="1",c="PMC1000",d=r.key("10.1000/x"),serials=["00280836"],t=r.key("title"),
                ascii=r.key("title"))


def review(n=17,custom="",link=None):
    link=link or r.PUBLIC
    start=f"""<article article-type="review-article">
    <front><journal-meta><issn>0028-0836</issn></journal-meta><article-meta>
    <article-id pub-id-type="pmcid">PMC1000</article-id><article-id pub-id-type="pmid">1</article-id>
    <article-id pub-id-type="doi">10.1000/X</article-id>
    <title-group><article-title>General overview annual report</article-title></title-group>
    <pub-date><year>2026</year></pub-date>
    <contrib-group><contrib contrib-type="author"><name><surname>Editorial</surname>
    <given-names>Office</given-names></name></contrib></contrib-group>
    <permissions><license href="{link}"/></permissions><abstract>Review of archives</abstract>
    </article-meta></front><body>
    <sec><title>Methods</title><p>Text containing many items in the far north city library
    <xref ref-type="bibr" rid="x0">zero</xref></p></sec>
    <sec><title>Introduction</title>{custom}"""
    paragraphs="".join(f'<p>County museum Editorial directory north district history archive letter '
                       f'<xref ref-type="bibr" rid="x{i}">label</xref> town branch</p>' for i in range(1,n))
    refs="".join(f'<ref id="x{i}"><surname>Editorial</surname><article-title>'
                 f'Inventory regional ledger {i}</article-title><pub-id pub-id-type="pmid">'
                 f'{i+500}</pub-id></ref>' for i in range(n))
    return (start+paragraphs+"</sec></body><back><ref-list>"+refs+"</ref-list></back></article>").encode()


class Source(unittest.TestCase):
    def test_projection(self):
        data=r.read_article(review(),sample())
        self.assertEqual(len(data["references"]),17)
        self.assertEqual(len(data["anchors"]),16)
        self.assertEqual(data["anchors"][0]["target"],1)
        self.assertNotIn("editorial",str(data))
        self.assertNotIn("label",str(data))
        self.assertNotIn("library",str(data))
        public=r.structure(review(),sample())
        self.assertEqual((public["titles"],public["contexts"]),(17,16))
        for value in ("words","target","paragraph","ledger","letter","Inventory","Office"):
            self.assertNotIn(value,str(public))

    def test_sections_and_grouped_citations(self):
        one='<p>Archive category edition entry source header location <xref ref-type="bibr" rid="x0">X</xref></p>'
        for text in (one.replace("x0","x1 x0"),"<table-wrap>"+one+"</table-wrap>",
                     "<sec><title>Protocols</title>"+one+"</sec>"):
            self.assertEqual(r.structure(review(custom=text),sample())["contexts"],16)
        self.assertEqual(r.structure(review(custom=one+one),sample())["contexts"],17)

    def test_permissions(self):
        for v in ("by-nc/4.0/","by/3.0/","by/4.0/bad","by/4.0/?ok=1"):
            state=r.structure(review(link="https://creativecommons.org/licenses/"+v),sample())["state"]
            self.assertIn(state,("license","version"))
        self.assertEqual(r.structure(review(link="http://creativecommons.org/licenses/by/4.0"),sample())
                         ["state"],"parsed")
        x=review().replace(b"</permissions>",b'<license href="https://creativecommons.org/licenses/by/3.0/"/></permissions>')
        self.assertEqual(r.structure(x,sample())["state"],"version")

    def test_front(self):
        for before,after,reason in ((b"PMC1000",b"PMC1001","pmc"),(b"10.1000/X",b"10.1000/a","doi"),
                (b"2026",b"2025","year"),(b"0028-0836",b"0036-8075","serial"),
                (b"review-article",b"research-article","type"),(b"author",b"other","authors"),
                (b"of archives",b"of PROTEINS.","history_term"),(b"General",b"Protein","history_term")):
            self.assertEqual(r.structure(review().replace(before,after),sample()),dict(state=reason))
        self.assertEqual(r.structure(review(),sample()|dict(i="999")),dict(state="med"))

    def test_format(self):
        for raw in (b"<",b"<!ENTITY a SYSTEM 'file://bad' >"+review(),b"<!DOCTYPE a [ ]>"+review(),
                    b"<article>"+b"<a>"*100+b"</a>"*100+b"</article>"):
            self.assertTrue(r.structure(raw,sample())["state"].startswith("xml_"))

    def test_duplicates(self):
        doc=review().replace(b">501</pub-id>",b">502</pub-id>")
        self.assertEqual(r.structure(doc,sample())["titles"],15)
        self.assertEqual(r.structure(review(11),sample()),dict(state="short_list"))
        self.assertEqual(r.structure(review(201),sample()),dict(state="long_list"))

    def test_tags(self):
        keys=r.tags("Report",["https://doi.org/10.1000/X"],["0123"],["PMC1200"])
        self.assertTrue(keys.issuperset({"r"+r.key("med/123"),"r"+r.key("doi/10.1000/x"),
                         "p"+r.key("pmc1200"),"d"+r.key("10.1000/x"),"t"+r.key("report")}))
