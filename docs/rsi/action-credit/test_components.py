"""Joint exclusions across a document graph. Synthetic identifiers only."""
from io import BytesIO
import unittest
import components as c


class Components(unittest.TestCase):
    def test_components(self):
        ids, links = c.groups(BytesIO(b"unused\tPubMed_ID\tunused\n"
                                b"-\t4,3\tnone\n-\t1,2\tnone\n-\t8\tnone\n"
                                b"-\t3,1,3\tnone\n-\t7,7\tnone\n"))
        self.assertEqual(ids,set("123478"))
        self.assertEqual(links,[list("1234")])

    def test_disjoint(self):
        values = c.evaluate(set("123456789"),[list("123"),list("45"),list("67")],
                            set("14"),set("2"))
        self.assertEqual(values["additional"],2)
        self.assertEqual(values["remaining"],4)
        self.assertEqual(values["retained_groups"],3)
        self.assertEqual(values["components"]["both"]["numbers"],3)
        self.assertEqual(values["components"]["unexposed"]["numbers"],2)
        self.assertEqual(values["retained_isolated"],2)

    def test_fail_closed(self):
        for broken in ([["1"]],[list("12"),list("23")],[list("14")]):
            self.assertRaises(ValueError,c.evaluate,set("123"),broken,set(),set())
        for broken in [b"", b"PubMed_ID\tx\n1,x\tx\n",b"PubMed_ID\tx\n1\n"]:
            self.assertRaises(ValueError,c.groups,BytesIO(broken))
