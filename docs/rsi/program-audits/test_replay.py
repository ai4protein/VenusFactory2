"""Synthetic tests never use article metadata or performance data."""
import unittest
from random import Random

from project_blocks import encode
from replay import menus, one, subset, perturb, study


def fake(k):
    rng = Random(k)
    return [[[rng.sample(range(8),8) for _ in range(4)],[rng.randrange(2) for _ in range(8)]]
            for _ in range(3)]


class Replay(unittest.TestCase):
    def test_real_archive_and_stacks(self):
        library = menus()
        self.assertEqual([sum(v[1]==a for v in library) for a in range(3)],[6,19,2])
        self.assertEqual(len({v[0] for v in library}),26)
        self.assertEqual(len({p for v in library for p in v[0]}),36)
        self.assertTrue(all(set(v[0]) and len(set(v[0]))==3 for v in library))

    def test_terminal_labels_change_no_pair_or_assignment(self):
        lib = menus()
        task = fake(4)
        task[-1][1] = [0]*8
        first = one(task,lib,True)
        task[-1][1] = [1]*8
        last = one(task,lib,True)
        for a,b in zip(first,last):
            self.assertEqual(a["v"],(0,0,0))
            self.assertEqual(b["v"],(2,2,2))
            for k in ("m","pairs","a","features"):
                self.assertEqual(a[k],b[k])
        for mode in (False,True):
            self.assertEqual(subset(first,6,2,mode)["m"],subset(last,6,2,mode)["m"])

    def test_unweighted_conditional_reassignment(self):
        base = dict(m=0,a=0,pairs=((0,1),(0,2),(0,1)))
        rows = [[dict(base,v=(0,1,0),features=(0.5,0,0.5,0,0,0,0))],
                [dict(base,v=(1,0,1),features=(0.5,0,0.5,0.5,0,0,0))]]
        r = perturb(rows,True)
        self.assertEqual(r["optimal"]["n"],2)
        self.assertEqual(r["changed_bins"],2)
        self.assertEqual(r["changed_menus"],0)
        rows[1][0]["features"] = rows[0][0]["features"]
        self.assertEqual(perturb(rows,True)["changed_bins"],0)

    def test_same_journal_change_is_not_an_effective_treatment(self):
        def row(k):
            return dict(m=0,a=0,pairs=((0,1),(0,2),(0,1)),
                        v=(0,int(k==1),0),features=(0.5,0,0.5,int(k==1),0,0,0))
        p = perturb([[row(k) for k in range(4)],[row(4)]],True)
        self.assertEqual(p["changed_bins"],0)
        self.assertEqual(p["displayed_bins"],2)
        self.assertEqual(p["optimal"]["n"],0)
        self.assertEqual(p["possible_journals"],2)

    def test_group_weighting_and_closed_criteria(self):
        lo = fake(9)
        hi = fake(11)
        lo[2][1],hi[2][1] = [0]*8,[1]*8
        results = study([[lo,lo,lo],[hi]])
        for k in ("full","ordinary","diverse"):
            self.assertEqual(results[k]["oracle"],1)
            self.assertEqual(results[k]["constant"],[1,1,1])
        self.assertFalse(results["criteria"]["advance"])
        self.assertEqual(results["full"]["rows"],108)

    def test_capacity_and_target_guard(self):
        vect = [[1],[2],[3]]
        data = [(dict(i=i,p="same-day"),(vect,i%2)) for i in range(31)]
        train,dev = [0,1],{"j":list(range(2,31))}
        with self.assertRaises(ValueError):
            encode(data,train,dict(dev,overlap=[0]))
        with self.assertRaises(ValueError):
            encode(data,train,dict(dev,duplicate=[3]))
        raw,flow = encode(data,train,dev)
        self.assertEqual(len(raw[0]),1)
        self.assertEqual(flow["ties"],[1,1])
        self.assertEqual(flow["tail"],5)
        for label in (None,True,2):
            data[-1] = ({"i":30},(vect,label))
            with self.assertRaises(ValueError):
                encode(data,train,dev)

    def test_all_methods_on_unequal_groups(self):
        results = study([[fake(0),fake(1)], [fake(2)], [fake(3),fake(4)]])
        self.assertEqual(results["full"]["rows"],135)
        self.assertEqual(len(results["full"]["comparators"]),10)
        for key in ("ordinary","diverse"):
            summary = results[key]
            self.assertEqual(summary["rows"],5)
            self.assertGreaterEqual(summary["same"]["max_cross"],summary["same"]["optimal"]["n"])
            self.assertLessEqual(summary["ceiling"]["by_menu"],summary["ceiling"]["role"])
