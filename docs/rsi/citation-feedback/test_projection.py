"""Masking, permutation invariance, feature units and opening boundaries."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from markup import extract
from transport import pack
from test_markup import example
from similarity import Library, FEATURES, SCALE
import projection as p


class NumericTests(unittest.TestCase):
    def setUp(self):
        xml,self.source=example()
        self.data=extract(ET.tostring(xml),self.source)

    def test_feature_units_and_known_order(self):
        docs=[('red','field','park'),('green','field','garden')]
        docs+=[('other','nearby','plants',str(j)) for j in range(10)]
        library=Library(docs,('other','plants'))
        matrix=library.score(('red','field','park','red','road','main'),('green','garden'))
        self.assertEqual(len(matrix),12)
        self.assertEqual(len(FEATURES),len(matrix[0]))
        self.assertTrue(all(type(x) is int and 0<=x<=SCALE for row in matrix for x in row))
        self.assertEqual(matrix[0][0],SCALE)
        self.assertEqual(matrix[1][2],SCALE)
        self.assertEqual(matrix[0][2],0)
        self.assertEqual(matrix[0][9],0)
        self.assertEqual(matrix[2][9],SCALE)
        self.assertEqual([*matrix[::-1]],[*Library(docs[::-1],('other','plants')).score(
            ('red','field','park','red','road','main'),('green','garden'))])

    def test_answer_cannot_change_matrix(self):
        meta,citing,refs,anchors=self.data
        x,y=p.numeric(self.source,*self.data)
        reverse=[replace(a,rid=b.rid) for a,b in zip(anchors,reversed(anchors))]
        u,v=p.numeric(self.source,meta,citing,dict(reversed(list(refs.items()))),reverse)
        self.assertEqual(x['matrix'],u['matrix'])
        self.assertEqual(x['markers'],u['markers'][::-1])
        self.assertEqual(y,v[::-1])
        self.assertNotIn(b'gates',pack(x))
        self.assertNotIn(b'Fictional',pack(x))
        self.assertNotIn(b'ref12',pack(x))

    def test_hidden_positions_sealed_separately(self):
        with tempfile.TemporaryDirectory() as base:
            root=Path(base)
            with patch.multiple(p,PRIVATE=root,DESIGN=root/'features',ANSWERS=root/'keys'):
                p.DESIGN.mkdir()
                p.ANSWERS.mkdir()
                receipt=p.save_projection(0,self.source,*self.data)
                self.assertNotEqual(receipt['seal'],receipt['projection'])
                with self.assertRaises(ValueError):
                    p.save_projection(0,self.source,*self.data)
                design,hidden=p.files(self.source)
                self.assertNotIn(b'positions',design.read_bytes())
                self.assertNotIn(b'matrix',hidden.read_bytes())
                self.assertEqual(p.read_design(self.source,receipt)['contexts'],14)
                with self.assertRaises(ValueError):
                    p.read_design(self.source,dict(receipt,projection='0'*64))

    def test_empty_and_out_of_range(self):
        with self.assertRaises(ValueError):
            Library([('one','two','three')],())
        _,citing,refs,_=self.data
        lib=Library([r.words for r in refs.values()],citing)
        with self.assertRaises(ValueError):
            lib.score(('ok',),())
        v=lib.score(('aaaaaa',)*6,())
        self.assertTrue(all(row[0]==row[1]==row[2]==row[3]==row[4]==0 for row in v))


if __name__=='__main__':
    unittest.main()
