"""In-memory examples for the independent split check."""

import unittest

from check_split import check


def article(key, owner="J", day="1990-01-01", **fields):
    row = dict(i=key, t="title/" + key, d="", c="", aliases=[owner], p=day, ok=True)
    row.update(fields)
    return row


class SplitTests(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(check([], [[], []], [{}, {}], set()))

    def test_day_order_and_whole_groups(self):
        early = [article("c"), article("d"), article("e"),
                 article("first", day="1980-01-01"), article("last", day="1997-12-31")]
        late = [article("late", day="2017-12-31"), article("older", day="2011-01-01")]
        groups = [{"J": ["first", "d", "e", "c", "last"]}, {"J": ["older", "late"]}]
        self.assertIsNone(check([], [early, late], groups, set()))
        for bad in (groups[::-1], [{}, groups[1]], [groups[0], {"K": groups[1]["J"]}],
                    [groups[0], {"J": ["older", "late", "late"]}],
                    [{"J": ["first", "c", "d", "e", "last"]}, groups[1]]):
            with self.assertRaises(ValueError):
                check([], [early, late], bad, set())

    def test_all_nonempty_keys_across_windows_and_history(self):
        for key in ("i", "t", "d", "c"):
            with self.subTest(key=key):
                good = article("valid", **{key: "shared"})
                invalid = article("bad", "K", "2011-02-03", ok=False, **{key: "shared"})
                old = {k: invalid[k] for k in ("i", "t", "d", "c", "aliases")}
                for history, windows in (([], [[good], [invalid]]), ([old], [[good], []]),
                                         ([], [[good, invalid], []])):
                    check(history, windows, [{}, {}], set())
                    with self.assertRaises(ValueError):
                        check(history, windows, [{"J": [good["i"]]}, {}], set())

    def test_no_cross_field_block_or_missing_key_collision(self):
        old = dict(i="a", t="b", d="c", c="d", aliases=[])
        rows = [article("b", t="a", c="c", d="d"),
                article("z", day="1990-01-02"), article("u", owner="M")]
        check([old], [rows, []], [{"J": ["b", "z"], "M": ["u"]}, {}], set())
        with self.assertRaises(ValueError):
            check([old], [rows, []], [{"J": ["b", "z"], "M": ["u"]}, {}], {"J"})

    def test_duplicate_articles_have_no_first_survivor(self):
        early = [article("a", d="same"), article("b", d="same"),
                 article("c", aliases=["x", "M"])]
        late = [article("d", "M", "2013-10-02")]
        check([], [early, late], [{}, {}], set())

    def test_ambiguous_owners_propagate_to_other_rows(self):
        old = dict(i="", t="", d="", c="", aliases=["H", "shared"])
        early = [article("a", "J"), article("b", aliases=["J", "shared"])]
        late = [article("c", "K", "2013-09-12"),
                article("x", aliases=["K", "shared"], ok=False, day=""),
                article("z", "L", "2012-02-29")]
        groups = [{}, {"L": ["z"]}]
        check([old], [early, late], groups, {"J", "K"})
        with self.assertRaises(ValueError):
            check([old], [early, late], [{"J": ["a"]}, groups[1]], {"J", "K"})
        with self.assertRaises(ValueError):
            check([old], [early, late], groups, set())

    def test_exposure_from_invalid_rows_before_any_exclusions(self):
        old = dict(i="old", t="", d="", c="", aliases=["H", "Z"])
        early = [article("a"), article("b", aliases=["J", "Z"], ok=False)]
        late = [article("c", "J", "2016-02-01"), article("old", aliases=["K", "H"])]
        groups = [{"J": ["a"]}, {"J": ["c"]}]
        check([old], [early, late], groups, {"J", "K"})
        for wrong in ({"J"}, {"K"}, {"H", "Z"}, {"J", "K", "H"}):
            with self.assertRaises(ValueError):
                check([old], [early, late], groups, wrong)

    def test_eligibility_and_calendar(self):
        early = [article("a", day="1979-12-31"), article("b", day="1998-01-01"),
                 article("c", day="1993-02-29"), article("d", day="19800101"),
                 article("e", aliases=[]), article("f", t=""), article(""),
                 article("g", ok=False), article("h", day="1984-02-29")]
        late = [article("i", day="2010-12-31"), article("j", day="2018-01-01")]
        check([], [early, late], [{"J": ["h"]}, {}], set())

    def test_malformed(self):
        for bad in (article("a", ok=1), article("b", aliases=[""]),
                    article("c", d=None), article("d", day=None), {}, None):
            with self.assertRaises(ValueError):
                check([], [[bad], []], [{}, {}], set())
        for invalid in (([], [[]], [{}, {}], set()), ([], [[], []], [{}, {}], []),
                        ([], [[], []], [{}], set())):
            with self.assertRaises(ValueError):
                check(*invalid)


if __name__ == "__main__":
    unittest.main()
