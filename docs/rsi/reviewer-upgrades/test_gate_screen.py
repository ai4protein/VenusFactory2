from unittest import TestCase
from gate_screen import count, inspect


class Opportunity(TestCase):
    def test_material_and_missed(self):
        self.assertEqual(count((4, 2, 3), (4, 2, 2), 0, 10000), ({1}, {0}, True))
        self.assertEqual(count((4, 2, 3), (4, 2, 2), 2, 10000), ({1}, set(), True))
        self.assertEqual(count((0, 1, 1), (0, 1, 1), 2, 10000), ({0}, {2}, False))
        self.assertEqual(count((0, 1, 1), (0, 1, 1), 2, 10001), (set(), set(), False))
        self.assertEqual(count((0, 0, 3), (0, 0, 0), 2, 10000), (set(), {2}, True))

    def test_whole_journals(self):
        row = (10000, [None, ((), 0, (4, 0, 3), (4, 4, 4)), ((), 1, (0, 2, 4), (0, 2, 4)),
                       ((), 2, (0, 2, 4), (0, 2, 4)), ((), 0, (2, 4, 0), (4, 2, 0))]*15)
        first = inspect([[row]*7])
        self.assertEqual(first["win"], [7, 7, 7])
        self.assertEqual(first["error"], [7, 7, 7])
        self.assertFalse(first["advance"])
        self.assertTrue(inspect([[row]*8])["advance"])
