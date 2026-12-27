from copy import deepcopy
import unittest
import loop
from test_loop import fake
import writer_check


class Writer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = loop.run(loop.data(),fake)

    def test_rank_vs_report(self):
        rows = writer_check.inspect(self.report)
        self.assertEqual([item["crossing"] for item in rows],[0,10,6,2])
        self.assertTrue(all(v["changed"]==20 for v in rows))
        self.assertTrue(all(not v["signal"] and v["same_prompt"] for v in rows[0]["sequences"]))
        self.assertTrue(any(v["signal"] and not v["same_prompt"]
                            for row in rows for v in row["sequences"]))

    def test_corruption(self):
        changed = deepcopy(self.report)
        changed["paths"]["0-reassigned"]["reports"][1][0][0] = -1
        with self.assertRaises(ValueError):
            writer_check.inspect(changed)
