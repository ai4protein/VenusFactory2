"""Check matched errors, descriptive transitions, extreme outcomes and all final contrasts."""
import json
import unittest

import decision_quality as q
import read_quality as alt
from test_edit_choices import make
from literature_http import pack


class Criterion(unittest.TestCase):
    def test_typology(self):
        options = (1, 2, 0)
        for action, expected in enumerate(["missed", "optimal", "harmful_return"]):
            self.assertEqual(q.Decision(action, options).error, expected)
        self.assertEqual(q.Decision(2, (0, 2, 1)).error, "other")
        self.assertEqual(q.Decision(1, (1, 0, None)).error, "harmful_install")
        self.assertEqual(q.Decision(0, (0, None, None)).error, "optimal")
        self.assertEqual(q.Decision(0, (2, 2, 2)).error, "optimal")
        with self.assertRaises(ValueError):
            q.Decision(1, (0, None, None))
        with self.assertRaises(ValueError):
            q.Decision(3, (1, 2, None))

    def test_changes(self):
        calls = [(1, 0, 2), (1, 2, 3), (0, None, 1), (2, 3, None)]
        left = [q.Decision(j, row) for j, row in zip((1, 1, 2, 0), calls)]
        right = [q.Decision(j, row) for j, row in zip((2, 0, 0, 1), calls)]
        result = q.compare(left, right)
        self.assertEqual([result[k] for k in ("total", "different", "repaired", "introduced")], [4, 4, 2, 1])
        self.assertEqual(result["change"], 1)
        self.assertEqual(result["better"], 2)
        with self.assertRaises(ValueError):
            q.compare(left, right[::-1])

    def test_all(self):
        data, blocks, scorer, other = make()
        for i, block in enumerate(blocks):
            row = data["second"][i][1]
            observation = scorer.evaluate(block, row.support, row.target.document)
            panel = json.loads(pack(observation))
            for mask in (0, row.target.mask, q.ALL, q.ALL ^ row.target.mask):
                record = q.score(panel, mask)
                mirror = alt.tally(panel, mask)
                self.assertEqual(record["values"], mirror)
                self.assertEqual(alt.test_values(mirror), record["contrasts"])
                if mask in (0, q.ALL):
                    self.assertEqual(set(record["contrasts"]), {0})
                for name, tables in record["errors"].items():
                    self.assertEqual(tables["target_active"]["turns"], 5)
                    self.assertEqual(tables["target_authority"]["turns"], 4)
                    self.assertEqual(tables["target_J2"]["turns"], 5)
                    self.assertLessEqual(tables["target_J2"]["harmful_return"],
                                         tables["target_J2"]["return_loss_possible"])


if __name__ == "__main__":
    unittest.main()
