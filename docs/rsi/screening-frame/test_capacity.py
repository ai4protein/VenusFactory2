from itertools import product
from unittest import TestCase

from capacity import capacity, scenario
from verify_capacity import verify


class TestResolution(TestCase):
    def test_all_cuts(self):
        for n in range(1, 7):
            for counts in product((1,3,7), repeat=n):
                series = list(enumerate(counts, 1990))
                brute = max((3*min(sum(counts[:a]), sum(counts[a:b]), sum(counts[b:]))
                             for a in range(1,n) for b in range(a+1,n)),default=0)
                self.assertEqual(capacity(series), brute)

    def test_calendar_and_verification(self):
        trial = [[[2000,30],[2001,8],[2002,12]], [[1980,128]], [[1989,100],[2002,92]]]
        groups = {k:trial for k in ("fit", "development","calibration","evaluation")}
        out = {k:scenario(v) for k,v in groups.items()}
        verify(groups, out)
        self.assertEqual(out["fit"]["strict"]["24"]["units"],1)
        self.assertEqual(out["fit"]["regular"]["24"]["units"],3)
        out["development"]["strict"]["24"]["units"] = 3
        with self.assertRaises(ValueError):
            verify(groups,out)

    def test_illegal_frames(self):
        for bad in ([[[2000,1],[1999,2]]], [[[2000,1],[2000,2]]], [[[2000,True]]],
                    [[[2000,0]]], [[]]):
            with self.assertRaises(ValueError):
                scenario(bad)
