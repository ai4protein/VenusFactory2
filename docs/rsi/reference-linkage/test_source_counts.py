from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import source_counts as s


class PublicCounts(unittest.TestCase):
    def test_all(self):
        self.assertEqual(s.check()["contexts"],325)

    def test_first_reason(self):
        d=json.loads(s.data("exclusions.json"))["summary"]
        total=json.loads(s.data("corpus.json"))["total"]
        self.assertEqual(s.citations(d,total),(18022,292))
        for k in ("source","shared"):
            revised=deepcopy(d)
            revised["title_flow"][k]=revised["title_flags"][k]
            with self.assertRaises(ValueError):
                s.citations(revised,total)

    def test_ledger(self):
        old=s.data
        with patch.object(s,"data",side_effect=lambda name:old(name)+(b" " if name=="edition.jsonl" else b"")):
            with self.assertRaises(ValueError):
                s.inventory("edition")

    def test_challenges(self):
        p=json.loads(s.data("placement.json"))["summary"]["strata"]
        f=json.loads(s.data("overlap.json"))["flags"]
        for g in s.TOPICS:
            for k in f[g]:
                v=deepcopy(f[g])
                v[k][0]+=1
                with self.assertRaises(ValueError):
                    s.allocation(p[g],v)
