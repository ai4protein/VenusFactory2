"""Constructed cases only. No parameter is selected from these checks."""
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.scientist.evidence_lab.review_adaptation import Packet, Window, choices, expected, fit
import bench
import corpus
import readout
import run_review


def packet(key, phase):
    # All unordered comparison types are deliberately identical in this unit test.
    rows = tuple((Window(5*i, 5, 1),)+(Window(phase*i, 5, 1),)*3 for i in (-1, -1, 1, 1))
    return Packet(key, (rows,)*12, 5)


class Tests(unittest.TestCase):
    def test_random_assignment_at_each_next_gate(self):
        panel = packet(8,1).strata[0]*2
        for gate, n in enumerate((4, 2, 1)):
            prefixes = tuple(row[:gate+1] for row in panel[:2*n])
            for policy in ((1,0,0), (-1,0,0), (0,1,-1), (0,0,0)):
                options = choices(prefixes,gate,policy)
                # Keep the allocation to inactive positions exchangeable too.
                # Of eight future offers, exactly three are assigned +1.
                gains = [sum(1 if i in positive else -1 for i in option)
                         for positive in combinations(range(8),3) for option in options]
                self.assertEqual(Fraction(sum(gains),len(gains)), Fraction(-n,4))

    def test_persistent_offers(self):
        panel = packet(8,1).strata[0]*2
        self.assertEqual(expected(panel, ((1,0,0),)*3), 7)
        self.assertEqual(expected(panel, ((0,0,0),)*3), 0)
        self.assertEqual(expected(panel, ((-1,0,0),)*3), -7)

    def test_map_learns_when_to_invert_new_feedback(self):
        history = tuple(packet(j,(-1)**j) for j in range(5))
        h = packet(5,-1)
        query = packet(6,1).strata[0]*2
        u = fit(history)
        unchanged = u.unchanged_gain()
        self.assertEqual(unchanged.prior,u.prior)
        self.assertEqual(expected(query,(fit(history[:1]).adapt(h),)*3),-7)
        self.assertEqual(expected(query,(unchanged.adapt(h),)*3),-7)
        self.assertEqual(expected(query,(u.adapt(h),)*3),7)
        # The same frozen update fails if the alternation ends.
        other = packet(7,-1).strata[0]*2
        self.assertEqual(expected(other,(u.adapt(h),)*3),-7)

    def test_table_reconstruction(self):
        point = dict(full=[Fraction(0)]*24, constant=[Fraction(0)]*24, origin=Fraction(0),
                     pooled=Fraction(0), inner=Fraction(0), lead=Fraction(0),
                     blind=Fraction(0), uniform=Fraction(0))
        stages = [dict(point, full=[Fraction(2*j)]+[Fraction(j)]*23,
                       constant=[Fraction(j)]+[Fraction(0)]*23) for j in range(5)]
        report = dict(path=stages, forward=[Fraction(4),Fraction(3),Fraction(1)],
                      backward=[Fraction(0),Fraction(5),Fraction(3)])
        folds = {n+suffix:[report]*4 for n in corpus.LAYOUTS for suffix in ("","_reverse")}
        summary = run_review.scaled(bench.summarize(folds))
        self.assertFalse(summary["signal"])
        payload = run_review.wire(dict(zip=corpus.ZIP, sources=run_review.inputs(),
                                       per100=summary,folds=folds))
        with TemporaryDirectory() as tmp:
            dst = Path(tmp)/"tables"
            blob = readout.export(payload,dst)
            self.assertEqual(blob,corpus.digest((dst/"manifest.json").read_bytes()))
            self.assertEqual(len(list(dst.glob("*.csv"))),5)
            with self.assertRaises(FileExistsError):
                readout.export(payload,dst)


if __name__=="__main__":
    unittest.main()
