"""Independent dense checks and recovery tests with invented records only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from hashlib import sha256
from random import Random
from unittest import TestCase, mock
from urllib.error import HTTPError

import numpy as np

import features as f
import visible


def direct(year, docs, seeds, question):
    seed = set(seeds)
    pool = [set(d) for _, d in docs]
    matches = [(year-y,set(d),len(set(d)&seed)) for y,d in docs if set(d)&seed]

    def freq(i):
        return sum(i in d for d in pool)

    def calc(i):
        hits = [(age,d,h) for age,d,h in matches if i in d]
        overlap = [int(Decimal(10**6*h)/Decimal(len(seed)*len(d)).sqrt()) for _,d,h in hits]
        return [len(hits),sum(h for _,_,h in hits),len(set.union(*(d&seed for _,d,_ in hits))),
                max(h for _,_,h in hits),freq(i),sum(overlap),
                sum(10**6*h//len(seed|d) for _,d,h in hits),
                sum(10**6*h//len(d) for _,d,h in hits),
                sum(10**6*h//age for age,_,h in hits),max(overlap),10**6*len(hits)//freq(i),
                sum(10**6//freq(z) for _,d,_ in hits for z in seed&d)]

    def priority(i):
        return sha256(f"review-tie-v1/{question}/{i}".encode()).hexdigest(),i

    items = sorted(set().union(*(d for _,d,_ in matches))-seed,key=priority)
    return tuple(items),[calc(i) for i in items]


def example(docs):
    roster, bg = {}, {}
    for k,(year,refs) in enumerate(docs,1000):
        roster.setdefault(str(year),[]).append(k)
        bg[k] = (year, dict(number=k,year=year,status="covered",links=refs))
    return roster,bg


class Tests(TestCase):
    def test_small_graphs(self):
        rng = Random(7814)
        for number in range(1,71):
            n = rng.randint(1,34)
            docs = [(rng.randint(1,9),rng.sample(range(1,n+1),rng.randint(0,n)))
                    for _ in range(rng.randint(0,25))]
            seeds = rng.sample(range(1,n+1),rng.randint(0,n))
            expected,rows = direct(10,docs,seeds,number)
            table = f.Graph(10,*example(docs),set(),set()).table(number,seeds)
            self.assertEqual(table.items,expected)
            self.assertEqual(table.raw.tolist(),rows)
            self.assertEqual(table.normalized().tolist(),
                             [[1000*v//max(1,max(r[j] for r in rows)) for j,v in enumerate(row)]
                              for row in rows])
            ranks = [sorted(range(len(rows)),key=lambda i:-rows[i][j])[:5] for j in range(12)]
            self.assertEqual([list(s) for s in table.leaders()],ranks)
            self.assertEqual(f.differences(ranks),
                             [sum(i not in b for i in a) for j,a in enumerate(ranks) for b in ranks[j+1:]])

    def test_order_and_time(self):
        docs = [(1,[6,8,9]),(4,[1,2,6,8,9]),(4,[1,5,6]),(1,[2,3,7,8])]
        base = f.Graph(6,*example(docs),{3},{f.digest(b"5")}).table(301,[6,7])
        self.assertEqual(set(base.items),{1,2,8,9})
        roster,graph = example([(y,d[::-1]) for y,d in docs[::-1]]+
                               [(6,[6,7,18]),(7,[1,7]),(1,[6,7,19])])
        roster["1"].pop()
        for _ in range(2):
            test = f.Graph(6,roster,graph,{3},{f.digest(b"5")}).table(301,[7,6])
            self.assertEqual(test.items,base.items)
            np.testing.assert_array_equal(test.raw,base.raw)
            del graph[1005]
            graph[1005] = (7,None)
        roster["1"].append(1002)
        with self.assertRaises(ValueError):
            f.Graph(6,roster,graph,set(),set())

    def test_fifth_place(self):
        rng = Random(111)
        for n in range(70):
            x = np.array([rng.randint(-3,2) for _ in range(n)],dtype=np.int64)
            self.assertEqual(list(f.take(x)),sorted(range(n),key=lambda i:-x[i])[:5])

    def test_bad_request_is_terminal(self):
        ledger = []
        failure = HTTPError("test",400,"",{},None)
        self.addCleanup(failure.close)
        with TemporaryDirectory() as d, mock.patch.multiple(visible,CACHE=Path(d),PROTECTED=Path(d)/"b"), \
             mock.patch.object(visible.bg,"retrieve",side_effect=failure) as call, \
             mock.patch.object(visible.time,"sleep"),mock.patch.object(visible,"LOG"):
            with self.assertRaises(HTTPError):
                visible.acquire(2012,[999999],ledger,(set(),set()),True)
            with self.assertRaisesRegex(ValueError,"unresolved transfer"):
                visible.acquire(2012,[999999],ledger,(set(),set()),True)
            self.assertEqual(call.call_count,1)
