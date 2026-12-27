"""Synthetic metadata only. No file, provider or source access."""
from unittest import TestCase

from census_check import verify_population


def article(number, publication=1990, **changes):
    row = dict(id=str(number), journal="j", title=f"{number:064x}", doi=[],
               year=publication, manual=True, complete=True, protein=True,
               topics=[["one"], ["two"]])
    row.update(changes)
    return publication, row


def prior():
    return set(), set(), set(), set(), set()


class Population(TestCase):
    def test_excluded_rows_still_generate_collisions(self):
        # The second article matches the first's title and the third's DOI.
        rows = [article(1), article(2, 1991, title=f"{1:064x}", manual=False, doi=["x"]),
                article(3, doi=["x", "y"]), article(4, doi=["y"]),
                article(5, doi=["", "z", "z"]), article(6), article(6, 2007),
                article(7, 2007, year=2009)]
        expected = {1990: {"5"}, 1991: set(), 2007: {"7"}}
        for order in (rows, rows[::-1]):
            result = verify_population(lambda: iter(order), prior(), expected)
            self.assertEqual(result["train"], 2)

    def test_metadata_and_history_exclusions(self):
        rows = [article(1), article(2), article(3, doi=["free", "used"]),
                article(4, journal="banned"), article(5, title=""), article(6, journal=""),
                article(7, year=1989), article(8, year=1993), article(9, manual=False),
                article(10, complete=False), article(11, topics=[["a"], ["a"]]),
                article(12, protein=False), article(13, year=1992), article(14, year=1991)]
        history = ({"1"}, {bytes.fromhex(f"{2:064x}")}, {"used"}, {"banned"}, {"banned", "j"})
        stats = verify_population(lambda: iter(rows), history, {1990: {"13", "14"}})
        self.assertEqual(stats, dict(journals=1, capable=0, train=2, eligible=False,
                                     fresh_capable=0, blocks=0))

    def test_matched_counts_with_swapped_members_fail(self):
        with self.assertRaisesRegex(ValueError, "membership"):
            verify_population(lambda: iter([article(1), article(2, 1991)]),
                              prior(), {1990: {"2"}, 1991: {"1"}})
        with self.assertRaisesRegex(ValueError, "Missing"):
            verify_population(lambda: iter([article(1)]), prior(), {1990: {"1"}, 1991: set()})
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            verify_population(lambda: iter([article(1, 2008)]), prior(), {2008: {"1"}})

    def test_both_floors_and_journal_weighting(self):
        for sites, small, passes in [(564, 2500, True), (563, 2500, False), (564, 2499, False)]:
            def rows():
                for i in range(24*sites):
                    yield article(i, journal=f"large{i//24}")
                for i in range(26):
                    yield article(24*sites+i, journal="large0")
                for i in range(small):
                    yield article(24*sites+26+i, journal=f"small{i//23}")

            history = prior()
            history[-1].update({"large0", "small0"})
            expected = {1990: set(map(str, range(24*sites+26+small)))}
            summary = verify_population(rows, history, expected)
            self.assertEqual(summary, dict(journals=sites+(small+22)//23, capable=sites,
                                           train=small, eligible=passes, fresh_capable=sites-1,
                                           blocks=sites+1))
