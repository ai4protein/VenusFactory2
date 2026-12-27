"""End-to-end offline tests with deterministic dummy replies in temporary files."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import bank
import evaluation as ev
import pilot as p


def dummy(row, text, fields, *, evidence):
    if set(fields) != p.FIELDS or not evidence or "Prior updater" not in text:
        raise ValueError("Missing test input")
    if row["id"] == "g1-p0-common":
        row["error"] = "timeout"
        return None
    row.update(exit=0, input_tokens=10, output_tokens=13, total_tokens=23)
    if row["id"] == "g2-p2-sham":
        return "malformed"
    return p.wire(dict(program=p.ac.IDENTITY, hypothesis="a", rationale="b", falsifier="c"))


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fn, cls.report = bank.load()
        cls.batch = staticmethod(fn)
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        p.runner.save(cls.root/"registration.json", {})
        with redirect_stdout(io.StringIO()):
            cls.result = p.collect(cls.root, fn, "a"*64, dummy)
            cls.scores = ev.evaluate(fn, cls.result)

    def test_cost(self):
        self.assertEqual(sum(v["count"] for v in self.report["attribution"].values()), 14100)
        self.assertEqual(self.report["attribution"]["R"]["trial_disagrees"], 3232)
        self.assertEqual(sum(v["total"] for v in self.report["attribution"].values()), 8532280440)

    def test_replay_and_failures(self):
        self.assertEqual(self.result, p.collect(self.root, self.batch, "a"*64))
        self.assertRaises(ValueError, p.collect, self.root, self.batch, "a"*64, dummy)
        counts = self.scores["usage"]
        self.assertEqual(counts["physical"]["requests"], 60)
        self.assertEqual(counts["physical"]["total_tokens"], {"known":59*23, "unknown":1})
        self.assertEqual(counts["physical"]["errors"], {"timeout":1, "invalid_formula":1})
        self.assertEqual(sum(v["requests"] for v in counts["attributed"].values()), 68)
        for key, line in self.result["lines"].items():
            for row in line:
                if row["submitted"] is None or key.split("-")[1] in p.EXTRA:
                    self.assertEqual(row["installed"], row["parent"])
                    self.assertIsNone(row["vote"])
            if key.endswith("-restart"):
                self.assertEqual(len({r["parent"] for r in line}), 1)

    def test_review(self):
        self.assertEqual([r["summary_changed"] for r in self.result["changes"]],
                         [False, True, True, True, True])
        for j in range(4):
            def message(arm):
                return p.read(self.root/"calls"/f"g5-p{j}-{arm}.json")["prompt"]
            self.assertEqual(message("repeat"), message("inherit"))
            self.assertEqual(message("resetdraw"), message("restart"))
            self.assertNotEqual(message("sham"), message("inherit"))

    def test_identity(self):
        for key in ("first", "second"):
            panel = self.scores[key]
            for k in p.ac.PARENTS:
                row = panel["scores"][k][str(self.scores["controls"]["identity"])]
                self.assertFalse(any(ev.returns(row)))
                self.assertFalse(any(r["changed"] for r in row.values()))
            for arm in p.MAIN:
                self.assertEqual(panel["submitted"]["trajectory"][arm]["overall"], [[0]*5]*5)
            self.assertEqual(panel["submitted"]["comparisons"]["vs_restart"]["overall"], [[0]*5]*2)

    def test_cannot_repeat_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"job.json"
            path.with_suffix(".pending").touch()
            self.assertRaises(ValueError, p.request, "x", "job", path, dummy)

    def test_invalid_accounting(self):
        def invalid(row, *args, **kwargs):
            raw = dummy(row, *args, **kwargs)
            row["total_tokens"] = 90
            return raw
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"job.json"
            self.assertRaises(ValueError, p.request, "Prior updater", "job", path, invalid)

    def test_desktop_evidence(self):
        events = (b'{"type":"error","message":"Reconnecting... now"}\n'
                  b'{"type":"turn.started","turn":{"model":"other"}}')
        row = {}
        self.assertIsNone(p.instrument.decode(row, events, b"model_not_found", timeout=True))
        self.assertEqual((row["error"], row["reconnections"], row["actual_model"],
                          row["model_unavailable"]), ("timeout", 1, "other", True))
        row = {}
        p.instrument.decode(row, events, b"")
        self.assertEqual(row["error"], "model_mismatch")
        row = {}
        p.instrument.decode(row, b'{"type":"error","message":"model not supported"}', b"")
        self.assertEqual(row["error"], "model_unavailable")

    def test_corrupt_partial_wave_never_retried(self):
        import shutil
        for kind in ("partial", "lost"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root/"calls"
                folder.mkdir()
                count = []
                if kind == "partial":
                    p.runner.save(folder/"g1-p0-common.json", {})
                else:
                    shutil.copyfile(self.root/"ledger.json", root/"ledger.json")
                    for path in (self.root/"calls").iterdir():
                        if path.stem != self.result["orders"][-1][-1]:
                            shutil.copyfile(path, folder/path.name)
                with redirect_stdout(io.StringIO()), self.assertRaises((KeyError, ValueError)):
                    p.collect(root, self.batch, "a"*64, lambda *a, **k: count.append(a))
                self.assertFalse(count)

    def test_missing_or_crossed(self):
        self.assertRaises(ValueError, self.batch, 1, [42])
        self.assertRaises(ValueError, self.batch, 3, [40, 40])
        self.assertRaises(ValueError, self.batch, 2, [])
        self.assertRaises(ValueError, bank.evidence, "original", self.batch(2,[30]), "bogus")
