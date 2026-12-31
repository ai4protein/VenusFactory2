import unittest

import pooled_screen as p
from test_screening import row as fake


class CombinedScreen(unittest.TestCase):
    def test_registration(self):
        d = p.method()
        self.assertEqual(d["boundaries"], [0, 2520000, 7560000])
        self.assertEqual(d["historical"], p.base.HISTORY)
        self.assertEqual(d["ordered_exclusions"][-1], "eligible")
        self.assertNotEqual(p.REPORT, p.base.REPORT)
        self.assertNotEqual(p.CACHE, p.base.IDENTITIES)

    def test_removed_original(self):
        old = [["x", False, [[0], [4], [7]]]]
        combined = {"v": [[4], [7], [10]], "w": [[13]]}
        self.assertEqual(p.original_survival(old, combined, 10),
                         dict(initial=3, retained=2, removed=1, added=2))
        for added in ([-1], [1], [7], [p.ext.N]):
            with self.assertRaises(ValueError):
                p.original_survival(old, {**combined, "invalid": [added]}, 10)

    def test_cross_frame_collision(self):
        row = fake(7, "a", "title")
        duplicates = p.base.old.Multiplicity()
        duplicates.add(0, row)
        duplicates.scan(0, row)
        self.assertFalse(duplicates.taken)
        duplicates.scan(2520000, row)
        self.assertEqual(set(duplicates.taken), {0})


if __name__ == "__main__":
    unittest.main()
