"""Check additional-source isolation, without network or input files."""
import unittest

import additional_history as h
import additional_links as d
import screen_index as earlier


def example(index=0, group="training", why=""):
    return dict(index=index, group=d.NAME, origin=group, keys=["paper" + str(index)], failure=why)


def history():
    return {k: set() for k in earlier.ORDER[1:]}


class Scope(unittest.TestCase):
    def test_never_test_or_background(self):
        for partition in ("test", "background", "test-background", "training/.."):
            self.assertRaises(ValueError, d.path, partition, "abstracs")

    def test_no_relations(self):
        self.assertRaises(ValueError, d.path, "training", "relations")
        self.assertTrue(d.path("training", "abstracs").endswith("training_abstracs.tsv"))

    def test_own_limits(self):
        for n in (0, 4, True, 1.1):
            self.assertRaises(ValueError, d.data_path, {"name": ""}, n)

    def test_reversed_section(self):
        self.assertRaises(ValueError, d.parse, {"service": "test"}, b"")


class Matching(unittest.TestCase):
    def test_previous_full_intake(self):
        records = [example(n) for n in range(3)]
        kept = h.compare(records, {"paper1"}, history())
        self.assertEqual([r["reason"] for r in kept], ["retained", "previous_intake", "retained"])

    def test_within_and_across(self):
        samples = [example(), dict(example(1, "development", "title"), keys=["paper0"])]
        rows = h.compare(samples, set(), history())
        self.assertEqual(rows[0]["reason"], "duplicate")
        self.assertEqual(rows[1]["reasons"], ["title", "duplicate"])

    def test_overlaps(self):
        previous = history()
        for k in previous:
            previous[k].add("paper0")
        out = h.compare([example()], {"paper0"}, previous)[0]
        self.assertEqual(out["reasons"], ["previous_intake", *earlier.ORDER[1:]])

    def test_missing_source(self):
        self.assertRaises(ValueError, h.compare, [example()], set(), {})

    def test_reject_invalid(self):
        for sample in (example(group="other"), example(why="nonmatch"), dict(example(), keys=[]),
                       dict(example(), group="Genia"), dict(example(), keys=["a", "a"])):
            self.assertRaises(ValueError, h.compare, [sample], set(), history())


if __name__ == "__main__":
    unittest.main()
