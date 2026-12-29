import unittest
from split import assign, describe


def row(i, day="1981-01-01", j="a", **kw):
    return dict(i=i, t="title"+i, p=day, ok=True, d="", c="", aliases=[j]) | kw


class Split(unittest.TestCase):
    def test_exclusions(self):
        old = [row("a", aliases=["z", "p"], d="hx")]
        windows = [[row("1", aliases=["a", "p"]), row("2", d="hx"),
                    row("3", ok=False, t="dup"), row("4", c="repeat"),
                    row("5", aliases=["b", "x"])],
                   [row("6", "2014-01-04", t="dup"),
                    row("7", "2011-01-01", c="repeat"),
                    row("8", "2012-02-01", aliases=["c", "x"]),
                    row("9", "2012-02-01")]]
        groups, seen, info = assign(old, windows)
        self.assertEqual(groups, [{"a": ["1"]}, {"a": ["9"]}])
        self.assertEqual(seen, {"a"})
        result = describe(groups, seen, info, windows)
        self.assertEqual(info[0]["matches"]["d"], 1)
        self.assertEqual(info[1]["excluded"]["duplicate"], 2)
        self.assertEqual(result["both"]["seen"]["1"], 1)

    def test_boundaries(self):
        windows = [[row(str(k)) for k in range(20)], []]
        groups, seen, info = assign([], windows)
        early, late = describe(groups, seen, info, windows)["periods"]
        self.assertEqual(early["ties"], [1] * 4)
        self.assertEqual(early["strict"], 0)
        self.assertEqual(early["capacity"]["unseen"]["20"], 1)
        self.assertEqual(late["ties"], [0] * 4)
