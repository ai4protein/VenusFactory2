"""Exclusion checks on invented, non-lexical records."""
import copy
import unittest

import prior_pool as h


def article(k, names, valid=True):
    return dict(key=k, venues=names, people=["person-" + k], keys=["tag-" + k],
                reason="eligible" if valid else "short")


class Exclusions(unittest.TestCase):
    def setUp(self):
        self.rows = [article("a", ["s", "s2"]), article("b", ["s2"]),
                     article("c", ["s", "bridge"], False), article("d", ["bridge", "echo"]),
                     article("e", ["old", "alternate"]), article("f", ["new"]),
                     article("g", [], False)]
        self.initial = {k: ["x"] for k in ("identities", "expanded", "additional", "web")}
        self.initial.update(venues=["old"], people=["former"])
        self.pairs = [dict(support="a", target="b")]

    def test_chains_include_links_from_ineligible_records(self):
        base = copy.deepcopy(self.initial)
        data, counts = h.extend(self.initial, self.rows, self.pairs)
        self.assertEqual(base, self.initial)
        self.assertEqual(data["venues"], sorted(["s", "s2", "old", "bridge", "echo", "alternate"]))
        self.assertEqual(counts["expanded_venue_keys"], 3)
        self.assertEqual(counts["assigned_groups"], 1)
        self.assertEqual(data["people"], ["former", "person-a", "person-b"])
        self.assertEqual(data["common_edit"], ["tag-" + x for x in "abcdefg"])
        self.assertEqual(data["additional"], ["x"])

    def test_order_does_not_change_sets(self):
        a = h.extend(self.initial, self.rows, self.pairs)
        b = h.extend(self.initial, self.rows[::-1], self.pairs)
        self.assertEqual(a, b)

    def test_repeated_or_ineligible_assignment_fails(self):
        for p in ("a", "c", "g"):
            with self.assertRaises(ValueError):
                h.extend(self.initial, self.rows, [dict(support="a", target=p)])

    def test_no_untracked_keys(self):
        self.initial["common_edit"] = ["x"]
        with self.assertRaises(ValueError):
            h.extend(self.initial, self.rows, self.pairs)

    def test_missing_record_fails(self):
        with self.assertRaises((KeyError, ValueError)):
            h.extend(self.initial, self.rows[1:], self.pairs)


if __name__ == "__main__":
    unittest.main()
