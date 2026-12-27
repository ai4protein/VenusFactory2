"""Local fixtures exercise ledger durability. No desktop or service is invoked."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from access import pack, sha
import adapter
from audit import metering
from procedure import FIELDS, decode


def simulated(path, name, prompt, fields, timeout):
    if prompt=="disconnect":
        raise OSError("simulated disconnect")
    values = dict(program='{"entry":0,"keep":1}',hypothesis="fixture",falsifier="fixture")
    if prompt=="bad":
        values["program"] = '{"entry":"trial_delta","keep":0}'
    raw = json.dumps(values)
    error = "model_mismatch" if prompt=="mismatch" else None
    row = dict(id=name,prompt=prompt,prompt_sha256=sha(prompt.encode()),raw=raw,
               error=error,problems=[error] if error else [],answer_sha256=sha(raw.encode()),
               requested="gpt-6.3-astra",effort="ultra",timeout_limit=timeout,
               actual_model=None,reconnections=1,seconds=1,input_tokens=7,output_tokens=5,
               total_tokens=12,reasoning_output_tokens=2,cached_input_tokens=1)
    with path.open("xb") as f:
        f.write(pack(row))
    return row


def lines(p):
    return [json.loads(r) for r in p.read_bytes().splitlines()]


class Dispatch(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.p = Path(folder.name)
        (self.p/"private").mkdir()
        self.ledger = self.p/"requests.jsonl"
        self.history = self.p/"attempts.jsonl"
        self.meter = SimpleNamespace(verify=lambda row: None,
                                     delivery=SimpleNamespace(invoke=simulated))

    def deliver(self,*cases):
        jobs = [(f"writer-{i}-g0",text,FIELDS,decode) for i,text in enumerate(cases)]
        with redirect_stdout(StringIO()):
            return adapter.wave(self.meter,jobs,self.ledger)

    def test_invalid_and_fatal_are_counted(self):
        with self.assertRaises(RuntimeError):
            self.deliver("ok","bad","mismatch")
        actual = lines(self.ledger)
        self.assertEqual([r["status"] for r in actual],
                         ["valid","invalid_expression","failed_delivery"])
        self.assertTrue(all("raw" not in r and "prompt" not in r for r in actual))
        info = metering(actual,lines(self.history))
        self.assertEqual(info["reconnections"],3)
        self.assertEqual(info["totals"]["total_tokens"],36)
        with self.assertRaises(ValueError):
            self.deliver("ok")
        self.assertEqual(len(lines(self.history)),6)

    def test_preserve_uncounted(self):
        with self.assertRaises(OSError):
            self.deliver("ok","disconnect","ok")
        self.assertEqual(len(lines(self.ledger)),2)
        failure, = [r for r in lines(self.history) if r["event"]=="failure"]
        self.assertEqual(failure["counters"],"unverified")
        self.assertEqual(failure["name"],"writer-1-g0")

    def test_no_duplicate_or_halted_submission(self):
        with self.assertRaises(ValueError):
            self.deliver("a","b","c","d")
        (self.p/"halted.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.deliver("a")
        self.assertFalse(self.history.exists())
