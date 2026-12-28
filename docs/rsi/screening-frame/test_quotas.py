import unittest
from quotas import sensitivity, envelope, slots


class TestQuotas(unittest.TestCase):
    def test_eight(self):
        self.assertEqual(sensitivity(7,50)["power"],0)
        self.assertEqual(sensitivity(8,50)["power"],1)
        self.assertEqual(sensitivity(8,25)["power"],1/256)
        self.assertIsNone(sensitivity(8,51))
        self.assertEqual(sensitivity(0,1)["power"],0)
        self.assertFalse(sensitivity(510,1)["reaches"])
        self.assertTrue(sensitivity(511,1)["reaches"])

    def test_split(self):
        a=[[2000,8],[2001,40],[2002,8]]
        b=[[2000,16],[2001,16],[2002,16]]
        self.assertEqual(slots(a),(2,1))
        self.assertEqual(slots(b),(2,2))
        result=envelope([a,b,[[2000,25]]])
        self.assertEqual([q["journals"] for q in result["regular"]],[3,2])
        self.assertEqual([q["journals"] for q in result["strict"]],[2,1])
        self.assertEqual(envelope([]),dict(regular=[],strict=[]))
