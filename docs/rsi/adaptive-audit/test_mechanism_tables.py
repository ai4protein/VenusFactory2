import unittest

import mechanism_tables as tables
from test_attribution import simulated
from test_outcome_data import parse


class Mechanisms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed = tables.m.measure(*simulated(4))
        cls.files = tables.tables([cls.observed]*12, 4)

    def test_shapes(self):
        self.assertEqual([len(parse(v)) for v in self.files.values()], [72, 45, 45, 120, 540])
        for data in self.files.values():
            self.assertNotIn(b"\r", data)
        self.assertEqual(sum(int(r["decisions"]) for r in parse(self.files[tables.TABLES[0]])), 4320)
        self.assertEqual(sum(int(r["decisions"]) for r in parse(self.files[tables.TABLES[2]])), 720)

    def test_block_sums(self):
        components = parse(self.files[tables.TABLES[1]])
        blocks = parse(self.files[tables.TABLES[-1]])
        for c in components:
            chosen = [b for b in blocks if all(c[k] == b[k] for k in ("history", "component", "generation"))]
            self.assertEqual(len(chosen), 12)
            self.assertEqual(int(c["net"]), sum(int(v["net"]) for v in chosen))
            self.assertEqual(int(c["changed_blocks"]), sum(int(v["changed"]) for v in chosen))
            self.assertEqual(int(c["cells"]), sum(int(c[k]) for k in ("gain", "loss", "tie")))
            self.assertAlmostEqual(float(c["mean_net"]), int(c["net"])/(6*48*tables.m.SCALE))

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            tables.tables([self.observed]*11, 4)
        with self.assertRaises(ValueError):
            tables.tables([self.observed]*12, 5)


if __name__ == "__main__":
    unittest.main()
