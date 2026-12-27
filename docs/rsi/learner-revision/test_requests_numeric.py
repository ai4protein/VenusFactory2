"""Offline tests of numerical writer receipts, using only temporary synthetic data.

Run python -B -S test_requests_numeric.py. The optional --legacy switch exercises only the
older two-expression transport for comparison. No call uses a live mode.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


def _deny_external(event, args):
    if event.startswith(("subprocess.", "socket.")) or event in ("os.system", "os.exec", "os.spawn"):
        raise RuntimeError("External operations forbidden in this test")


if __name__ == "__main__":
    sys.addaudithook(_deny_external)

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "learner-revision"), str(ROOT / "version-links")]
import delivery
import delivery_bank


LEGACY = "--legacy" in sys.argv
if LEGACY:
    sys.argv.remove("--legacy")

PRIVATE = "SYNTHETIC_PRIVATE_SENTINEL"
SLOTS = ("g2-s0-linked", "g2-s1-masked", "g2-s2-reassigned")
PROMPTS = {k: f"{PRIVATE} prompt {i}\n" for i, k in enumerate(SLOTS)}
USAGE = dict(input_tokens=127, output_tokens=73, total_tokens=200, cached_input_tokens=83,
             reasoning_output_tokens=59)
TREE = dict(entry=["add", "u", ["mul", "n", "avg"]], keep=["sub", "u", "over"])
if not LEGACY:
    TREE["update"] = ["ifpos", "spread", ["mul", 0.75, "step"], "strong"]


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(value):
    return sha256(value if type(value) is bytes else value.encode()).hexdigest()


def _answer(program=TREE):
    return dict(hypothesis=PRIVATE+" hypothesis", rationale=PRIVATE+" rationale",
                falsifier=PRIVATE+" falsifier",
                program=program if isinstance(program, str) else _json(program))


def _set_raw(row, raw):
    row.update(raw=raw, response_characters=len(raw), answer_sha256=_hash(raw))
    return row


def _row(slot=SLOTS[0]):
    prompt = PROMPTS[slot]
    item = dict(id=slot, prompt=prompt, prompt_sha256=_hash(prompt), requested="gpt-6.3-astra",
                effort="ultra", timeout_limit=720, actual_model="gpt-6.3-astra", cost_usd=None,
                started="2025-01-01T00:00:00+00:00", finished="2025-01-01T00:00:12+00:00",
                version="codex-cli 0.0.0-synthetic", seconds=12.0, exit=0, error=None, problems=[],
                reconnections=1, https_retry=True, turn_completed_seconds=11.5, completed_by_360s=True,
                model_unavailable=False, events=[["thread.started", 0.25], ["turn.started", 1.0],
                  ["reconnect", 2.0], ["https_retry", 3.0], ["item.started.reasoning", 3.2],
                  ["item.completed.reasoning", 9.7], ["item.completed.agent_message", 10.1],
                  ["turn.completed", 11.5]], **USAGE)
    return _set_raw(item, _json(_answer()))


class WriterReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Install guards before importing the code under test, including aliases.
        cls.block = patch.object(delivery, "invoke", side_effect=AssertionError("Forbidden dispatch"))
        cls.invoker = cls.block.start()
        cls.addClassCleanup(cls.block.stop)
        if not LEGACY:
            import requests_numeric
            cls.module = requests_numeric

    def setUp(self):
        tmp = TemporaryDirectory(prefix="synthetic-writer-check-")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.slot = SLOTS[0]
        self.path = self.folder / (self.slot+".json")

    def tearDown(self):
        self.invoker.assert_not_called()

    def _write(self, row, filename=None):
        path = self.folder / ((filename or self.slot) + ".json")
        path.write_bytes((_json(row)+"\n").encode())
        return path

    def _run(self, prompts=None):
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        if prompts is None:
            prompts = {self.slot: PROMPTS[self.slot]}
        try:
            if LEGACY:
                result = delivery_bank.run(self.folder, prompts, live=False,
                                           parse=lambda s: json.loads(s, object_pairs_hook=delivery._unique))
            else:
                result = self.module.run(self.folder, prompts, live=False)
        finally:
            self.assertEqual(before, {p.name: p.read_bytes() for p in self.folder.iterdir()})
        self.assertEqual(set(result), set(prompts))
        for slot, item in result.items():
            self.assertNotIn(PRIVATE, _json(item))
            self.assertTrue(set(item) <= set(delivery_bank.PUBLIC) |
                            {"program", "receipt", "formula_digest"})
            self.assertEqual(item["prompt_sha256"], _hash(prompts[slot]))
            self.assertEqual(item["receipt"], _hash((self.folder / (slot+".json")).read_bytes()))
        return result

    def _bad(self, row):
        self._write(row)
        with self.assertRaises(ValueError):
            self._run()

    def _invalid_program(self, text):
        row = _set_raw(_row(), _json(_answer(text)))
        self._write(row)
        item = self._run()[self.slot]
        self.assertEqual(item["error"], "invalid_program")
        self.assertIsNone(item["program"])
        self.assertIsNone(item.get("formula_digest"))
        self.assertEqual(item["total_tokens"], 200)

    def test_success_three_slots_no_private_fields(self):
        for key in SLOTS:
            row = _row(key)
            row["private_note"] = PRIVATE
            self._write(row, key)
        output = self._run(PROMPTS.copy())
        self.assertEqual(len({v["receipt"] for v in output.values()}), 3)
        for key, item in output.items():
            self.assertEqual(item["program"], TREE)
            self.assertEqual(item["formula_digest"], _hash(_json(TREE)+"\n"))
            self.assertEqual({k: item[k] for k in USAGE}, USAGE)
            for name in delivery_bank.PUBLIC:
                self.assertEqual(item[name], _row(key)[name])
        self.assertEqual(self._run(PROMPTS.copy()), output)

    def test_unknown_usage_and_model(self):
        row = _row()
        row.update(dict.fromkeys(USAGE), actual_model=None)
        self._write(row)
        item = self._run()[self.slot]
        self.assertIsNone(item["actual_model"])
        self.assertEqual({k: item[k] for k in USAGE}, dict.fromkeys(USAGE))

    def test_slot_and_prompt_binding(self):
        self._write(_row())
        with self.assertRaises(ValueError):
            self._run({self.slot: PROMPTS[self.slot] + " changed"})
        for edit in (dict(id=SLOTS[1]), dict(prompt_sha256="0"*64),
                     dict(prompt="new", prompt_sha256=_hash("new"))):
            with self.subTest(edit=tuple(edit)):
                self._bad(dict(_row(), **edit))

    def test_profile(self):
        for name, value in [("requested", "other"), ("effort", "low"), ("timeout_limit", 90),
                            ("timeout_limit", 720.0), ("actual_model", "unreviewed"),
                            ("actual_model", "mismatch")]:
            with self.subTest(field=name, value=value):
                self._bad(dict(_row(), **{name: value}))

    def test_response_commitment(self):
        row = _row()
        changed = row["raw"].replace("hypothesis", "Hypothesis", 1)
        self._bad(dict(row, raw=changed))
        self._bad(dict(row, answer_sha256="a"*64))
        self._bad(dict(row, response_characters=len(row["raw"])+1))
        self._bad(dict(row, raw=None))

    def test_absent_and_pending_slots(self):
        with self.assertRaises(ValueError):
            self._run()
        self._write(_row())
        with self.assertRaises(ValueError):
            self._run(PROMPTS.copy())
        self.path.with_suffix(".pending").write_text("uncommitted", encoding="utf8")
        with self.assertRaises(ValueError):
            self._run()

    def test_corrupted_usage_and_events(self):
        for field, value in (("total_tokens", 201), ("cached_input_tokens", 128),
                             ("reasoning_output_tokens", 74), ("input_tokens", True),
                             ("https_retry", False), ("reconnections", 0),
                             ("completed_by_360s", False), ("turn_completed_seconds", 11.6),
                             ("cost_usd", 1.0), ("version", PRIVATE), ("exit", 1)):
            with self.subTest(field=field):
                self._bad(dict(_row(), **{field: value}))
        row = _row()
        row["events"][0][0] = PRIVATE
        self._bad(row)

    def test_duplicate_receipt_and_answer_keys(self):
        row = _row()
        self.path.write_text('{"effort":"ultra",'+_json(row)[1:], encoding="utf8")
        with self.assertRaises(ValueError):
            self._run()
        duplicate = '{"program":"{}",'+row["raw"][1:]
        self._bad(_set_raw(row, duplicate))

    def test_invalid_answer_envelope(self):
        for value in ([], {"program": "empty"}, dict(_answer(), extraneous="field"),
                      dict(_answer(), hypothesis=" "), dict(_answer(), program=TREE)):
            with self.subTest(type=type(value).__name__):
                self._bad(_set_raw(_row(), _json(value)))

    def test_response_size_limit_and_recorded_oversize(self):
        answer = _answer()
        answer["hypothesis"] += "a"*(8000-len(_json(answer)))
        raw = _json(answer)
        self.assertEqual(len(raw), 8000)
        self._write(_set_raw(_row(), raw))
        self.assertEqual(self._run()[self.slot]["program"], TREE)
        row = _set_raw(_row(), raw+" ")
        self._bad(row)
        row.update(raw=None, error="oversize_response", problems=["oversize_response"])
        self._write(row)
        result = self._run()[self.slot]
        self.assertEqual(result["error"], "oversize_response")
        self.assertEqual(result["total_tokens"], 200)
        self.assertIsNone(result["program"])

    def test_invalid_program_is_charged_and_not_published(self):
        invalid = ["not JSON", "[]", '{"entry":0}', '{"entry":"u",'+_json(TREE)[1:],
                   dict(TREE, extra=PRIVATE), dict(TREE, keep=True),
                   dict(TREE, entry=["abs", "u", "d"]), dict(TREE, entry=PRIVATE),
                   dict(TREE, keep=["print", PRIVATE]), dict(TREE, keep="print('untrusted')"),
                   dict(TREE, entry=["ifpos", 1, "u", PRIVATE])]
        for i, program in enumerate(invalid):
            with self.subTest(case=i):
                self._invalid_program(program)

    @unittest.skipIf(LEGACY, "Three-tree writer language")
    def test_stage_boundaries_and_numeric_limits(self):
        excessive = "step"
        for _ in range(8):
            excessive = ["abs", excessive]
        broad = "u"
        for _ in range(5):
            broad = ["add", broad, broad]
        for i, tree in enumerate([dict(TREE, update="u"), dict(TREE, keep="step"),
                                  dict(TREE, entry="w"), dict(TREE, update=excessive),
                                  dict(TREE, entry=broad), dict(TREE, keep=8.000001),
                                  dict(TREE, update=0.0000001), dict(TREE, update=None),
                                  dict(entry="u", keep="u")]):
            with self.subTest(case=i):
                self._invalid_program(tree)

    def test_recorded_transport_and_identity_failures(self):
        for reason in ("desktop_unavailable", "timeout", "model_mismatch", "effort_mismatch",
                       "unexpected_tool", "model_unavailable", "transport_exception"):
            with self.subTest(reason=reason):
                row = _row()
                row.update(dict.fromkeys(USAGE), raw=None, error=reason, problems=[reason],
                           events=[], completed_by_360s=False, turn_completed_seconds=None,
                           https_retry=False, reconnections=0, model_unavailable=reason=="model_unavailable",
                           actual_model="mismatch" if reason=="model_mismatch" else None,
                           exception_type=PRIVATE)
                for key in ("version", "exit", "answer_sha256", "response_characters"):
                    del row[key]
                self._write(row)
                result = self._run()[self.slot]
                self.assertEqual(result["error"], reason)
                self.assertIsNone(result["program"])
                self.assertIsNone(result["total_tokens"])

    def test_mixed_wave_is_charged_once_even_for_missing_start(self):
        first, second, third = SLOTS
        self._write(_row(first), first)
        self._write(_set_raw(_row(second), _json(_answer('{"unknown":1}'))), second)
        row = _row(third)
        row["events"] = [e for e in row["events"] if e[0] != "turn.started"]
        row.update(error="missing_start", problems=["missing_start", "invalid_completion"],
                   raw=None)
        self._write(row, third)
        result = self._run(PROMPTS.copy())
        self.assertEqual([result[k]["error"] for k in SLOTS], [None, "invalid_program", "missing_start"])
        self.assertEqual([result[k]["program"] for k in SLOTS], [TREE, None, None])
        self.assertEqual(sum(x["total_tokens"] for x in result.values()), 600)

    @unittest.skipIf(LEGACY, "Three-tree writer language")
    def test_nonfinite_numbers_are_counted_as_invalid_programs(self):
        for number in ("NaN", "Infinity", "-Infinity", "1e999", "-1e999", "9.000001"):
            with self.subTest(value=number):
                self._invalid_program('{"update":'+number+',"entry":0,"keep":1}')

    @unittest.skipIf(LEGACY, "Three-tree writer language")
    def test_distinct_valid_leaf_sets(self):
        good = dict(update=["ifpos", "axis", ["add", "w", ["mul", "light", "strong"]],
                            ["div", ["max", "step", "low"], ["min", "high", ["add", "spread", "mean"]]]],
                    entry=["ifpos", "u", ["add", "n", "avg"], ["sub", "under", "over"]],
                    keep=["add", ["abs", "last"], ["mul", "mag", ["sub", "rate", "d"]]])
        self._write(_set_raw(_row(), _json(_answer(good))))
        self.assertEqual(self._run()[self.slot]["program"], good)


if __name__ == "__main__":
    unittest.main(verbosity=2)
