"""The history join requires every input and only digest-shaped keys."""
import unittest
import prior_articles as p


def sample():
    return {key: [marker + "c" * 64] for key, marker in
            zip(("people", "venues", "identities", "expanded", "additional"), ("", "s", "r", "a", "t"))}


class History(unittest.TestCase):
    def test_disjoint(self):
        old, extra = sample(), ["d" + "a" * 64]
        full = p.combine(old, extra)
        self.assertNotIn("web", old)
        self.assertEqual(full["web"], extra)
        for key in old:
            with self.assertRaises(ValueError):
                p.combine({k: v for k, v in old.items() if k != key}, extra)

    def test_reject(self):
        old = sample()
        for examples in [[], ["word"], ["a" * 63], ["z" * 64], ["a" * 64, "a" * 64],
                         ["b" * 64, "a" * 64]]:
            with self.assertRaises(ValueError):
                p.combine(old, examples)

    def test_roster_pins(self):
        for name, pin in [("identities", p.FIRST), ("expanded", p.EXPANDED), ("additional", p.ADDED)]:
            entry = p.document(p.PREVIOUS / (name + ".json"), pin)
            self.assertEqual(len(entry["roster"]), 64)


if __name__ == "__main__":
    unittest.main()
