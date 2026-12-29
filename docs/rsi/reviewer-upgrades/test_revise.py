"""Exercise the real development feedback paths with a wholly offline test double."""
import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import revise
from revise import ARMS, FIELDS, adapter, digest, dispatch, pack, parse, signature, verify


class Authoring(TestCase):
    def test_grammars(self):
        valid = dict(zip(FIELDS, ("a", "r", "a", "r", "missed"), strict=True))
        self.assertEqual(parse(valid)["pair"]["gate"], {"install":"a", "restore":"r"})
        for bad in ({"prediction":"unknown"}, {"gate_install":"u"}, {"other":"0"},
                    {"review_restore":'["mul","s",9]'}):
            with self.assertRaises(ValueError):
                parse(valid | bad)

    def test_offline_rehearsal(self):
        captured = {}
        meter = adapter.runtime()

        def mock(path, case, text, fields, timeout):
            self.assertEqual(timeout, 720)
            a, arm, g = case.split("-")[1:]
            g = int(g)
            journal = json.loads(text.splitlines()[-1])
            self.assertEqual(len(journal["reports"]), g)
            self.assertTrue(all((v is None) == (arm == "absent") for v in journal["reports"]))
            for r in journal["reports"]:
                if r is not None:
                    self.assertEqual(sum(r["gate"]["chosen"]), 36*27)
                    self.assertEqual(sum(r["review"]["chosen"]), 18*27)
            if g > 1:
                self.assertEqual(captured[(a,arm,g-1)], journal["reports"][:-1])
            captured[(a,arm,g)] = journal["reports"]
            self.assertEqual(fields, FIELDS)
            # This deliberately invalid expression consumes one slot per arm.
            expr = "unknown" if a == "0" and g == 2 else (
                '["sub","a","s"]' if g % 2 else "a")
            raw = json.dumps(dict(zip(FIELDS, (expr, "r", "1", "0", "loss"), strict=True)))
            usage = dict(input_tokens=21, output_tokens=9, total_tokens=30,
                         cached_input_tokens=1, reasoning_output_tokens=2)
            row = dict(id=case, prompt=text, prompt_sha256=digest(text.encode()),
                       requested="gpt-6.3-astra", effort="ultra", timeout_limit=timeout,
                       reconnections=0, raw=raw, version="synthetic", seconds=1.5,
                       actual_model=None, observed_effort=None, explicit_total=True,
                       error=None, problems=[], answer_sha256=digest(raw.encode()),
                       usage_events=[usage], **usage)
            with path.open("xb") as f:
                f.write(pack(row))
            return row

        with TemporaryDirectory() as temp:
            location = Path(temp).resolve()/"run"
            with patch.object(revise, "PUBLISHED", location/"archive.lock"), \
                    patch.object(revise, "RESERVED", location), patch.object(
                    meter.delivery, "invoke", mock), patch.object(adapter, "runtime", return_value=meter), \
                    contextlib.redirect_stdout(io.StringIO()):
                dispatch(signature())
            self.assertEqual(len(captured), 96)
            for r in ARMS:
                self.assertEqual([len(captured["0",r,g]) for g in range(1, 5)], [1, 2, 3, 4])
            self.assertNotEqual(captured["0","matched",1], captured["0","reassigned",1])
            with patch.object(revise, "qualified", return_value=revise.environment()):
                result = verify(location)
            a = result["accounting"]
            self.assertTrue(a["advance"])
            self.assertEqual(a["counts"]["all"]["valid"], 93)
            self.assertEqual(a["counts"]["all"]["usage"]["total_tokens"], 96*30)
