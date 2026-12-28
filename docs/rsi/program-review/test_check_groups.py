"""Synthetic checks of the independent publication roster verifier."""

from copy import deepcopy
from hashlib import sha256
import unittest

from check_groups import check


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def journal(residue):
    for i in range(10000):
        key = digest("synthetic-journal-" + str(i))
        if int(key[-1], 16) % 8 == residue:
            return key
    raise AssertionError("No synthetic key")


FIT, A, B, C = map(journal, range(4))


def paper(name, *aliases, day="2012-01-01", valid=True):
    return dict(i=digest("id/" + name), t=digest("title/" + name), d="", c="",
                p=day, aliases=list(aliases), ok=valid)


class Groups(unittest.TestCase):
    def test_order_assignment_and_short_groups(self):
        fit = [paper("fit" + str(i), FIT) for i in range(7)]
        tied = [paper("tie" + str(i), A) for i in range(6)]
        early = paper("early", A, day="2011-12-31")
        short = paper("short", B)
        rows = [short] + fit + tied + [early]
        training = sorted([r["i"] for r in fit], key=lambda i: digest("judge-train/" + i))
        same_day = sorted([r["i"] for r in tied], key=lambda i: digest("judge-day/" + i))
        ids = [early["i"], *same_day]
        groups = {B: [short["i"]], A: ids}
        before = deepcopy((rows, training, groups))
        self.assertIsNone(check(rows, training, groups))
        self.assertIsNone(check(rows[::-1], training, groups))
        self.assertEqual(before, (rows, training, groups))
        for train, other in (
            (training[::-1], groups),
            (training + training[:1], groups),
            (training, {A: ids}),
            (training, groups | {A: ids[1:] + ids[:1]}),
            (training, groups | {A: [ids[0], *same_day[::-1]]}),
            (training, groups | {C: []}),
            (training + [short["i"]], {A: ids}),
        ):
            with self.subTest(train=train), self.assertRaises(ValueError):
                check(rows, train, other)

    def test_repeated_nonempty_field_removes_all_copies(self):
        for field in ("i", "t", "d", "c"):
            first, second, third = paper("a", A), paper("b", FIT), paper("c", B)
            first[field] = second[field] = third[field] = digest("duplicate")
            clean = paper("new", A)
            rows = [first, second, third, clean]
            self.assertIsNone(check(rows, [], {A: [clean["i"]]}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                check(rows, [second["i"]], {A: [clean["i"]]})

    def test_exclusions_precede_eligibility(self):
        for field in ("i", "t", "d", "c"):
            a = paper("valid", A)
            b = paper("bad", valid=False)
            a[field] = b[field] = digest("same")
            self.assertIsNone(check([a, b], [], {}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                check([a, b], [], {A: [a["i"]]})
        invalid = [paper("none"), paper("bad", B, valid=False), paper("miss", C, day=""),
                   paper("no-title", A) | {"t": ""}, paper("no-id", FIT) | {"i": ""}]
        self.assertIsNone(check(invalid, [], {}))

    def test_shared_alias_excludes_whole_canonicals(self):
        shared = digest("shared")
        a, b, c = paper("a", A), paper("b", B), paper("c", C)
        f = paper("f", FIT)
        rows = [a, b, c, f, paper("a2", A, shared), paper("b2", B, shared, valid=False),
                paper("f2", FIT, shared)]
        self.assertIsNone(check(rows, [], {C: [c["i"]]}))
        self.assertIsNone(check(rows[::-1], [], {C: [c["i"]]}))
        with self.assertRaises(ValueError):
            check(rows, [f["i"]], {C: [c["i"]]})
        with self.assertRaises(ValueError):
            check(rows, [], {B: [b["i"]], C: [c["i"]]})
        # A canonical can itself be someone else's secondary identifier.
        self.assertIsNone(check([a, b, paper("bridge", B, A)], [], {}))

    def test_hash_order_and_empty_identifiers(self):
        secondary = "0" * 64
        one = paper("one", A, secondary, day="2011-01-01")
        two = paper("two", A, secondary)
        two["d"] = one["t"]  # Namespaces are separate.
        self.assertIsNone(check([one, two], [], {A: [one["i"], two["i"]]}))
        self.assertIsNone(check([], [], {}))
        bad = one | {"ok": 1}
        with self.assertRaises(ValueError):
            check([bad], [], {A: [bad["i"]]})


if __name__ == "__main__":
    unittest.main()
