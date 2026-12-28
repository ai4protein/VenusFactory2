from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from supplement import digest,pack
import recheck as c
import capacity


class Audit(unittest.TestCase):
    def test_resume_matches(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)
            chunk = p/"chunk0000.json"
            ids = ["41","51"]
            values = [None,[2000,"1"*64,"f"*64,""]]
            pin = digest(pack(values))
            chunk.write_bytes(pack(dict(request=digest(pack(ids)), response=pin, values=values)))
            expected = {"51":tuple(values[-1])}
            self.assertEqual(c.check_chunks(p,ids,{0:(2,pin)}),expected)
            for identifiers, info in ((ids[::-1],{0:(2,pin)}),(ids,{0:(2,"bad")}),
                                      (ids[:1],{0:(2,pin)}), (ids,{})):
                with self.assertRaises(ValueError):
                    c.check_chunks(p,identifiers,info)
            values[1][0] = 2001
            chunk.write_bytes(pack(dict(request=digest(pack(ids)), response=pin, values=values)))
            with self.assertRaises(ValueError):
                c.check_chunks(p,ids,{0:(2,pin)})

    def test_title(self):
        self.assertEqual(c.title_key("A b,c.    8"),c.title_key("a b c-8"))
        self.assertNotEqual(c.title_key("a b"),c.title_key("ab"))

    def test_progress(self):
        with tempfile.TemporaryDirectory() as root, patch.object(capacity,"HERE",Path(root)):
            p = Path(root)/"retrieval.jsonl"
            events = [dict(stage="metadata",state="failed",batch=0),
                      dict(stage="metadata",state="ok",batch=0,requested=5,returned=4),
                      dict(stage="progress",batch=0,response="a"),
                      dict(stage="resume",batch=0,response="a"),
                      dict(stage="complete",groups_pin="b")]
            p.write_bytes(b"\n".join(map(pack,events)))
            flow = dict(groups_pin="b",queried=5,returned=4)
            self.assertEqual(capacity.ledger(flow)["failed"],1)
            events[3]["response"] = "c"
            p.write_bytes(b"\n".join(map(pack,events)))
            with self.assertRaises(ValueError):
                capacity.ledger(flow)
