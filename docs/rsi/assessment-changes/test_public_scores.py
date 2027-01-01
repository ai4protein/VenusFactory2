"""Public reproduction from synthetic aggregates and integrity checks."""
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import action_changes
import artificial_table
import editions as e
import monthly
import public_scores as summary
import report_scores as stats


def demo():
    sample,labels,_,skip,sizes,table = artificial_table.archive()
    stream = action_changes.Switches()
    for j,label in enumerate(labels):
        stream.accumulate(sample[j%4]["programs"],label)
    contents = monthly.parse(table)
    totals = monthly.total(contents[str(i)] for i in range(22))
    sample_info = dict(primary=230,first_months=sizes,excluded=sum(skip),retained=230-sum(skip))
    return table,stream.audit(totals),sample_info


class Reporting(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = demo()
        cls.values = summary.reproduce(*cls.source,draws=125)

    def test_exports(self):
        self.assertEqual(tuple(self.values),stats.DERIVED)
        for filename,n in (("estimates.csv",103),("actions.csv",27*9),("scores.csv",15)):
            rows = list(csv.DictReader(io.StringIO(self.values[filename].decode())))
            self.assertEqual(len(rows),n)
            self.assertTrue(all(None not in r.keys() and None not in r.values() for r in rows))
        self.assertEqual(rows[0]["history"],"shared")
        self.assertEqual([r["generation"] for r in rows if r["history"]=="swapped"],["4","5"])
        details = json.loads(self.values["statistics.json"])
        self.assertEqual(sum(details["months"]),230)
        self.assertEqual(details["verification"]["draws"],125)

    def test_redundant_counts(self):
        table,transitions,meta = deepcopy(self.source)
        transitions["changes"]["E.vs-N"][0][1]["n"] += 1
        self.assertRaises(ValueError,summary.reproduce,table,transitions,meta,draws=53)
        self.assertRaises(ValueError,summary.reproduce,*self.source[:2],{**meta,"excluded":0},draws=53)

    def test_private_ledger_link(self):
        with TemporaryDirectory() as folder:
            path = Path(folder).resolve()/"subset.local"
            raw = e.pack(dict(index=0,programs={}))
            e.put(path,raw)
            expected = dict(sha256=e.sha(raw),bytes=len(raw))
            with patch.object(action_changes.Switches,"accumulate") as update:
                for key in [expected,dict(expected,bytes=1),dict(expected,sha256="0"*64)]:
                    stream = stats.checked_rows(path,key,[1],action_changes.Switches())
                    if key == expected:
                        self.assertEqual(list(stream),[json.loads(raw)])
                    else:
                        with self.assertRaises(ValueError):
                            list(stream)
                self.assertEqual(update.call_count,3)

    def test_no_private_reader_in_aggregate_check(self):
        with (patch.object(e,"private",side_effect=AssertionError("private path")),
              patch.object(stats.gate,"accepted",side_effect=AssertionError("unrelated initialization"))):
            self.assertEqual(summary.reproduce(*self.source,draws=125),self.values)

    def test_numeric_precision(self):
        self.assertEqual(summary.stable([1,1/3,-1e-15]),[1,0.333333333333,0.0])
        self.assertRaises(ValueError,summary.stable,float("inf"))
