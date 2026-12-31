"""Reconstruct both margins of the diagnostic tables on a range of simulated menus."""
import copy
import json
import unittest

from alternative_audit import Counts
from index_inputs import pack
from sealed_routes import Block, p
from test_sealed_routes import random_trial
import verify_decisions as v


class Diagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        session, example, varied = random_trial()
        repeated = Block(((p.INITIAL,) * 6,) * 3)
        absent = Block(((p.INITIAL, None, None, None, None, None),) * 3)
        stats = Counts()
        for n, block in enumerate((varied, repeated, absent, varied)):
            state = session.evaluate(block, example.support, example.target.document)
            stats.before(state)
            stats.after(state, example.target.mask if n < 3 else 0)
        cls.pre = json.loads(pack(stats.export(True)))
        cls.post = json.loads(pack(stats.export(False)))

    def test_margins(self):
        stable, edges = v.stability(self.pre, 4)
        self.assertEqual(len(stable), 810)
        self.assertEqual(sum(edges.values()), 12)
        source = v.confirm(self.post, 4)
        packed = v.summary(source)
        self.assertEqual(sum(d["n"] for d in source.values()), 1566 * 4)
        self.assertEqual(sum(c["n"] for c in packed.values()), 1566 * 4)
        self.assertEqual(packed["rank", "F", "matched", 5, "delayed"]["n"], 4 * 3 * 5)
        self.assertEqual(packed["review", "S", "matched", 5, "target"]["n"], 4 * 3 * 4)
        self.assertEqual(packed["rank", "native", "matched", 3, "target"]["n"], 4)
        self.assertEqual(len(v.outcomes(next(iter(packed.values())))), 14)

    def test_lost_case(self):
        for field in ("decisions", "transitions", "phases"):
            table = copy.deepcopy(self.post)
            if field == "phases":
                table[field][0][-1] += 1
            else:
                table[field][0][-1]["n"] += 1
            with self.assertRaises(ValueError):
                v.confirm(table, 4)
        for field in ("stability", "boundary"):
            broken = copy.deepcopy(self.pre)
            broken[field].append(broken[field][0])
            with self.assertRaises(ValueError):
                v.stability(broken, 4)

    def test_wrong_action(self):
        table = copy.deepcopy(self.post)
        row = next(item[-1] for item in table["decisions"] if item[-1].get("keep", 0))
        row["keep"] -= 1
        row["install"] = row.get("install", 0) + 1
        with self.assertRaises(ValueError):
            v.confirm(table, 4)
        table = copy.deepcopy(self.post)
        table["transitions"][0][-1]["identical_menu"] = 999
        with self.assertRaises(ValueError):
            v.confirm(table, 4)


if __name__ == "__main__":
    unittest.main()
