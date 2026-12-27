"""Check preservation of assignments and the full audit on the archived offers."""
from copy import deepcopy
from fractions import Fraction as Q
import json
import unittest

from check_permutations import verify
from permutations import allocations, run
from replay import HERE


class AllocationChecks(unittest.TestCase):
    def test_empty_wave_has_one_assignment(self):
        missing = (None,)*4
        self.assertEqual(allocations(missing,missing), {missing:1})

    def test_tied_outcomes_are_counted_by_path(self):
        signals = ((Q(1),Q(1)),)*3 + ((Q(-1),Q(1)),)
        values = (Q(1),Q(2),Q(1),Q(-2))
        choices = allocations(signals,values)
        self.assertEqual(len(choices),3)
        self.assertEqual(set(choices.values()), {2})
        self.assertTrue(all(x[-1]==Q(-2) for x in choices))

    def test_missing_path_neither_receives_nor_donates(self):
        one = (Q(1),Q(1))
        choices = allocations((one, None, one, one), (Q(),None,Q(1),Q(2)))
        self.assertEqual(len(choices), 6)
        self.assertTrue(all(x[1] is None for x in choices))

    def test_archive_totals_and_independent_multiset(self):
        result = run()
        self.assertEqual(result,json.loads((HERE/"permutations.json").read_bytes()))
        audit = verify(result)
        for name, data in result["arms"].items():
            n = data["assignments"]
            self.assertEqual(n, audit[name]["assignments"])
            self.assertEqual(n, data["below_linked"]+data["above_linked"]+data["tied"])
            self.assertEqual(data["action_sequences"],audit[name]["action_traces"])
            self.assertEqual(sum(Q(t["mean"])*t["count"] for t in data["traces"])/n,
                             Q(data["average"]))
            for column in ("actions","entry","forced"):
                info = data[column]
                self.assertEqual(Q(info["fraction"]), Q(info["identical"], n))
                self.assertTrue(all(0<=k<=n-info["identical"] for row in info["changes"] for k in row))
        bad = deepcopy(result)
        bad["arms"]["inherit"]["traces"][0]["count"] += 1
        with self.assertRaises(ValueError):
            verify(bad)
