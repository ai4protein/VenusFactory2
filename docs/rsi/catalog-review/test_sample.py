"""Synthetic controls. No requests."""
from collections import Counter
from itertools import product
from unittest import TestCase
from unittest.mock import patch

import sample as s


def synthetic(year, group, offset):
    out = []
    for i in range(12):
        key = str(1_000_000*year+offset+i)
        title = "outlet"+str(group)
        out.append(((key,key+"doi",key+"title",""),(str(group),title),
                   ("a"+key,"b"+key),f"{year}-01-{i+1:02d}",year,int(i%5==0)))
    return out


class Samples(TestCase):
    def test_split(self):
        earlier = synthetic(2008, 0, 0)
        records = synthetic(s.TRAIN[0],0,0) + synthetic(s.TRAIN[0],1,20) + synthetic(s.REVIEW[0],1,30)
        linked = synthetic(s.REVIEW[0],2,60)
        for i, r in enumerate(linked):
            linked[i] = (*r[:2], records[12+i][2], *r[3:])
        overlapping = synthetic(s.REVIEW[0],3,70)
        flow, _, _ = s.assign(earlier, records+linked+overlapping)
        self.assertEqual(flow["records"]["duplicate"], 4)
        extra = synthetic(s.REVIEW[0],3,90)
        _, checks, stages = s.assign(earlier, records+linked+extra)
        self.assertEqual([v["support"] for v in checks[:2]],[1,1])
        self.assertEqual(checks[0]["exclusions"]["previous_outlet"],1)
        self.assertEqual(checks[1]["exclusions"]["shared_team"],1)
        self.assertFalse(s.capacity(stages,checks)["advance"])

    def test_coverage(self):
        records = []
        for j,year in enumerate(s.YEARS):
            for i in range(45):
                records.extend(synthetic(year,1000*j+i,100*i))
        _, checks, stages = s.assign([],records)
        self.assertTrue(all(c["usable"] for c in checks[:-1]))
        self.assertFalse(checks[-1]["usable"])
        self.assertFalse(s.capacity(stages,checks)["advance"])
        self.assertFalse(s.exposure(stages[0]["rows"],2012)["totals_changed"])
        self.assertTrue(all(len(v["calibration"])==12 for v in stages))

    def test_rotation_preserves_forecasts(self):
        rows = [list(v) for v in product(range(4),repeat=4)]
        changed = s.paired(rows,2014)
        self.assertEqual([v[:2] for v in rows],[v[:2] for v in changed])
        for k in range(4):
            self.assertEqual(Counter(tuple(r[2:]) for r in rows if r[0]==k),
                             Counter(tuple(r[2:]) for r in changed if r[0]==k))
        self.assertEqual(s.paired(rows[:1],2014),rows[:1])

    def test_index_partition(self):
        self.assertIn("OPEN_ACCESS:N", s.QUERY)
        self.assertIn("OPEN_ACCESS:Y", s.a.QUERY)
        self.assertEqual(s.YEARS, (2011,2015,2016,2017,2022,2023,2024))
        with patch("sample.a.fetch", return_value=b'{"hitCount":1,"resultList":{"result":[{"source":"MED","id":"20","isOpenAccess":"Y","firstPublicationDate":"2022-01-01"}]}}'):
            with self.assertRaises(ValueError):
                s.pages((2022,1,3))

    def test_quarters(self):
        with patch("sample.a.fetch",return_value=b'{"hitCount":1,"resultList":{"result":[{"source":"MED","id":"19","isOpenAccess":"N","firstPublicationDate":"2019-04-17"}]}}'), patch("sample.log"),patch("intake.log"):
            with self.assertRaises(ValueError):
                s.pages((2019,1,3))
            self.assertEqual(s.pages((2019,4,6))[1]["returned"],1)
