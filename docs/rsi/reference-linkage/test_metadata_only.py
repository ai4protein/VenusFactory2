import unittest

import metadata_only as m


def one(label,venue,n):
    return dict(group=label,venue=venue,contexts=list(range(n)),titles=list(range(12)),history=False)


class MetadataCoverage(unittest.TestCase):
    def test_journals(self):
        a,b="proteomics","classes"
        rows=[one(a,"one",3),one(a,"two",6),one(a,"two",9),one(b,"one",5)]
        result=m.capacity(rows)
        self.assertEqual(result["mixed"],1)
        data=result["by_group"]["all"]
        self.assertEqual(data["components"],2)
        self.assertEqual(data["reviews"],4)
        self.assertEqual(data["references"],48)
        self.assertEqual(data["contexts"],23)
        self.assertEqual(data["components_by_minimum"]["5"],2)
        self.assertEqual(data["components_by_minimum"]["6"],1)
        self.assertEqual(data["components_by_minimum"]["12"],0)

    def test_unclassified(self):
        with self.assertRaises(ValueError):
            m.capacity([one("other","a",3)])

    def test_zero(self):
        self.assertEqual(m.capacity([])["by_group"]["all"]["contexts"],0)
