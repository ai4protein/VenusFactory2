from copy import deepcopy
import json
from unittest import TestCase

from access import ROOT, pack
from collection import check, summarize


class Collection(TestCase):
    def test_failed_frame(self):
        first = json.loads((ROOT/"open_flow.json").read_bytes())
        report = json.loads((ROOT/"open_access.json").read_bytes())
        self.assertEqual(check(report,first),271792)
        self.assertFalse(first["capacity"]["advance"])
        self.assertEqual(report["events"]["error"],1)
        self.assertEqual(sum(x["exact_repeats"] for x in report["repetitions"]),14)
        for k in range(3):
            flow = deepcopy(first)
            if k==0:
                flow["search"][0]["reported"] += 1
            elif k==1:
                flow["capacity"]["advance"] = True
            else:
                flow["panels"][-1]["usable"] = True
            with self.assertRaises(ValueError):
                check(report,flow)

    def test_retry(self):
        def record(kind,i):
            return pack(dict(event=kind,label="trial-2025-1",attempt=i))
        start = record("start",1)
        failed = record("failed",1)
        retry = record("start",2)
        success = record("success",2)
        summary = summarize(start+failed+retry+success)
        self.assertEqual(summary["errors"],[json.loads(failed)])
        for bad in (start,failed,start+success,start+failed+retry,success+retry):
            with self.assertRaises(ValueError):
                summarize(bad)
