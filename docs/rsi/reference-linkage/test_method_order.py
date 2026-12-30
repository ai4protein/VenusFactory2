import unittest
import sys

import method_order as m

before=sys.path[:]
try:
    sys.path.insert(0,str(m.STUDY))
    from test_reference_walk import questions, path, revised
finally:
    sys.path[:]=before


def offers():
    out={}
    for arm in m.t.book.ARMS:
        chain=path()
        if arm=="rotated":
            chain[2]=revised(install="7",restore="1")
        if arm=="withheld":
            chain[2]=chain[0]
            chain[-1]=None
        out[0,arm]=tuple(chain)
    return out


class Placements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref=m.d.Reference(questions(89,2))
        cls.bank=m.d.Support(questions(314,2,7))
        cls.drafts=offers()
        cls.z=m.runs(0,cls.drafts,cls.ref,cls.bank)

    def test_reconstruction(self):
        scalar=m.runs(0,self.drafts,self.ref,self.bank,scalar=True)
        self.assertTrue(m.np.array_equal(scalar,self.z))
        self.assertTrue(m.np.array_equal(self.z[0],m.t.generate(0,self.drafts,self.ref,self.bank)))
        self.assertEqual(self.ref.fixed[0],m.d.p.INITIAL.rank)
        self.assertEqual(set(self.z[:,0,0,4,2]),set(range(6)))
        for k in m.OFFSETS:
            ref=m.rotate(self.ref,k)
            for rule in ref.fixed:
                self.assertEqual(self.ref.prior(rule),ref.prior(rule))

    def test_record(self):
        record=m.encode("classes",0,self.z,"a"*64)
        z=m.decode(record,"classes",0,2,"a"*64)
        self.assertTrue(m.np.array_equal(z,self.z))
        with self.assertRaises(ValueError):
            m.decode(record,"proteomics",0,2,"a"*64)
        record["series"]=list(reversed(record["series"]))
        with self.assertRaises(ValueError):
            m.decode(record,"classes",0,2,"a"*64)

    def test_ids(self):
        source=self.z[0]
        z=m.original_ids(source,3)
        self.assertTrue(m.np.all(z[m.MASK,:,0,3]==-1))
        self.assertTrue(m.np.array_equal(z[~m.MASK],source[~m.MASK]))
        self.assertTrue(m.np.array_equal(z[...,4:],source[...,4:]))
        self.assertTrue(m.np.array_equal(z[...,0],source[...,0]))
        with self.assertRaises(ValueError):
            m.original_ids(source,6)
        with self.assertRaises(ValueError):
            m.rotate(self.ref,True)

    def test_corruption(self):
        copy=self.z.copy()
        copy[0]=copy[3]
        with self.assertRaises(ValueError):
            m.verify(copy,2)
        copy=self.z.copy()
        copy[2,~m.MASK,:,4,13]=913
        with self.assertRaises(ValueError):
            m.verify(copy,2)
