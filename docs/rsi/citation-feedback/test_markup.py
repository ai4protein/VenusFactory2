"""Artificial documents only. Neither article metadata nor labels are required."""
import unittest
from xml.etree import ElementTree as ET

from identity import key
from markup import document, pieces, paragraphs, extract, Exclude, terms


def example(n=14):
    source=dict(i='116', c='PMC110', d=key('10.0000/example'), serials=['12345679'])
    root=ET.fromstring("""<article article-type="research-article" xmlns:xlink="http://www.w3.org/1999/xlink">
        <front><journal-meta><issn>1234-5679</issn><publisher><publisher-name>Mock</publisher-name></publisher></journal-meta>
        <article-meta><article-id pub-id-type="pmcid">110</article-id><article-id pub-id-type="doi">10.0000/Example</article-id>
        <article-id pub-id-type="pmid">116</article-id><pub-date><year>2020</year></pub-date>
        <title-group><article-title>Testing city park news retrieval</article-title></title-group>
        <contrib-group><contrib contrib-type="author"><name><surname>Sample</surname><given-names>Fictional</given-names></name></contrib></contrib-group>
        <permissions><license xlink:href="https://creativecommons.org/licenses/by/4.0/"/></permissions>
        </article-meta></front><body><sec><title>Introduction</title></sec>
        <sec><title>Methods</title><sec><title>Background</title><p>Discard this text</p></sec></sec></body>
        <back><ref-list/></back></article>""")
    for i in range(n):
        name = 'ref'+str(i)
        ref=ET.SubElement(root.find('back/ref-list'),'ref',id=name)
        label=ET.SubElement(ref,'label')
        label.text=str(i+1)
        parent=ET.SubElement(ref,'mixed-citation')
        ET.SubElement(parent,'article-title').text='Early town census region'+str(i)
        ET.SubElement(parent,'surname').text='Surname'
        para=ET.SubElement(root.find('body/sec'),'p')
        para.text='Surname et al. counted streets along town park gates in 1990 '
        child=ET.SubElement(para,'xref',{'rid':name,'ref-type':'bibr'})
        child.text='CITATION-'+str(i+1)
        child.tail=' in district records.'
    return root,source


class MarkupTests(unittest.TestCase):
    def test_success_without_copying_markers(self):
        article,source=example()
        info,citing,refs,anchors=extract(ET.tostring(article),source)
        self.assertEqual((len(anchors),len(refs)),(14,14))
        self.assertEqual(len(info['authors']),1)
        self.assertEqual(len(list(paragraphs(article.find('body')))),14)
        self.assertEqual(len({x.rid for x in anchors}),14)
        self.assertEqual(anchors[0].left,('counted','streets','along','town','park','gates'))
        self.assertEqual(anchors[0].right,('district','records'))

    def test_front_checks(self):
        for what,modify in (
            ('med',lambda r,s:s.update(i='445')),
            ('doi',lambda r,s:s.update(d=key('other'))),
            ('serial',lambda r,s:s.update(serials=['00000000'])),
            ('pmc',lambda r,s:s.update(c='PMC2244')),
            ('type',lambda r,s:r.set('article-type','correction')),
            ('year',lambda r,s:setattr(r.find('.//year'),'text','2025')),
            ('authors',lambda r,s:r.find('.//contrib-group').clear()),
            ('license',lambda r,s:r.find('.//license').clear()),
            ('license',lambda r,s:r.find('.//license').set('href','https://creativecommons.org/licenses/by-nc/4.0/')),
        ):
            a,record=example()
            modify(a,record)
            with self.assertRaisesRegex(Exclude,what):
                extract(ET.tostring(a),record)

    def test_duplicates_excluded_together(self):
        a,record=example(15)
        for r in a.findall('back/ref-list/ref')[:2]:
            ET.SubElement(r,'pub-id',{'pub-id-type':'doi'}).text='10.0000/same'
        meta,_,refs,anchors=extract(ET.tostring(a),record)
        self.assertEqual((len(refs),len(anchors)),(13,13))
        a.find('.//xref').set('rid','ref2')
        meta,_,_,anchors=extract(ET.tostring(a),record)
        self.assertEqual(len(anchors),13)
        self.assertEqual(anchors[0].paragraph,0)

    def test_mixed_or_adjacent_markers(self):
        unit='<xref ref-type="bibr" rid="ref1">[1]</xref>'
        s='Sample town district homes recorded along green plots '
        for mark in (unit+', '+unit,unit.replace('ref1','ref1 ref2'),unit.replace('bibr','fig')):
            p=ET.fromstring('<p>'+s+mark+' here '+s+'</p>')
            self.assertEqual(list(pieces(p,set())),[])
        p=ET.fromstring('<p>'+s+'<sup>'+unit+'</sup> in cities</p>')
        self.assertEqual(len(list(pieces(p,set()))),1)

    def test_safety_and_limits(self):
        for raw in (b'<!DOCTYPE x [<!ENTITY t "hello">]><x/>',b'<x>',b'<x>\x00</x>',
                    b'<article>'+b'<p>'*100+b'</p>'*100+b'</article>'):
            with self.assertRaises(Exclude):
                document(raw)
        self.assertEqual(terms('http://example.com/f 1994 2021a doi:10.1234/ident street 14'), ('street',))
        a,record=example(11)
        with self.assertRaisesRegex(Exclude,'short_list'):
            extract(ET.tostring(a),record)


if __name__=='__main__':
    unittest.main()
