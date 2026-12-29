"""Synthetic receipts only. No delivery modules or service clients."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from batch_log import Session


METHOD = "a"*64
FIELDS = ("i", "r", "a", "b", "prediction")


def wire(row):
    return (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def jobs(batch):
    return [(f"b{batch}-{k}", f"batch {batch} arm {k}", FIELDS, dict) for k in range(3)]


class MockMeter:
    @staticmethod
    def verify(row):
        if not row["verified"]:
            raise ValueError("Bad usage")


class MockAdapter:
    def __init__(self, fault=None):
        self.calls = []
        self.fault = fault

    def wave(self, meter, batch, ledger):
        self.calls.extend(name for name, *_ in batch)
        events = []
        with (ledger.parent / "attempts.jsonl").open("ab") as audit:
            for name, text, *_ in batch:
                audit.write(wire(dict(event="reserved", name=name, utc="now",
                                      prompt_digest=digest(text.encode()))))
            if self.fault == "reserved":
                raise KeyboardInterrupt
            for name, text, fields, parser in batch:
                path = ledger.parent / "private" / (name + ".json")
                if self.fault == "pending":
                    path.with_suffix(".pending").touch()
                    raise KeyboardInterrupt
                issues = [self.fault] if self.fault in ("timeout", "unexpected_tool") else []
                usage = dict(input_tokens=10, output_tokens=3, total_tokens=13,
                             cached_input_tokens=2, reasoning_output_tokens=None)
                direct = name.endswith("0")
                if self.fault == "unknown":
                    usage.update(input_tokens=None, total_tokens=None)
                source = "unknown" if usage["total_tokens"] is None else ("reported" if direct else "summed")
                metadata = dict(requested="gpt-6.3-astra", effort="ultra", version="test",
                                reconnections=0, seconds=0.1, cost_usd=None)
                reply = dict.fromkeys(fields, "1")
                answer = json.dumps(reply)
                private = dict(id=name, prompt=text, prompt_sha256=digest(text.encode()),
                               problems=issues, error=issues[0] if issues else None,
                               actual_model=None, observed_effort="ultra", verified=True,
                               timeout_limit=720, raw=None if issues else answer, explicit_total=direct,
                               answer_sha256=digest(answer.encode()), **metadata, **usage)
                if self.fault == "timeout_limit":
                    private["timeout_limit"] = 1
                if self.fault == "effort":
                    private["observed_effort"] = "low"
                if self.fault == "usage":
                    private["verified"] = False
                path.write_bytes(wire(private))
                status = "failed_delivery" if issues else "valid"
                try:
                    rule = None if issues else parser(reply)
                except ValueError:
                    status, rule = "invalid_expression", None
                event = dict(case=name, request=private["prompt_sha256"], status=status,
                             issues=issues, rule=rule, observed_model=False, observed_effort=True,
                             receipt_digest=digest(path.read_bytes()), usage=usage, total_source=source,
                             **metadata)
                if self.fault == "source":
                    event["total_source"] = "reported"
                audit.write(wire(dict(event=status, name=name, digest=digest(wire(event)), utc="then")))
                with ledger.open("ab") as f:
                    f.write(wire(event))
                events.append(event)
                if self.fault == "partial":
                    raise KeyboardInterrupt
        if self.fault == "post_wave":
            raise KeyboardInterrupt
        return events


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "campaign"
        self.adapter = MockAdapter()

    def send(self, session, i=0):
        return session.send(self.adapter, MockMeter, jobs(i))

    def test_full_restart_and_finish(self):
        with Session(self.root, METHOD) as s:
            before = [self.send(s, i) for i in range(2)]
        with Session(self.root, METHOD) as s:
            self.assertEqual([self.send(s, i) for i in range(2)], before)
            self.assertEqual(len(self.adapter.calls), 6)
            for i in range(2, 32):
                self.send(s, i)
        with Session(self.root, METHOD) as s:
            for i in range(32):
                self.send(s, i)
            self.assertEqual(len(s.finish()), 64)
            with self.assertRaises(ValueError):
                self.send(s, 32)
        self.assertEqual(len(self.adapter.calls), 96)
        self.assertEqual(len(set(self.adapter.calls)), 96)
        self.assertEqual(len((self.root / "attempts.jsonl").read_bytes().splitlines()), 192)
        with self.assertRaises(ValueError), Session(self.root, METHOD):
            self.fail("A completed run cannot be entered again")

    def test_exclusive_and_premature_finish(self):
        with Session(self.root, METHOD) as s:
            with self.assertRaises(OSError), Session(self.root, METHOD):
                self.fail("Second writer")
            with self.assertRaises(ValueError):
                s.finish()
            self.send(s)
        with self.assertRaises(ValueError), Session(self.root, "b"*64):
            self.fail("Wrong method")

    def test_incomplete_waves_block_reentry(self):
        for cause in ("pending", "reserved", "partial", "post_wave"):
            root = self.root.with_name(cause)
            self.adapter = MockAdapter(cause)
            with self.subTest(fault=cause), self.assertRaises(KeyboardInterrupt), Session(root, METHOD) as s:
                self.send(s)
            with self.assertRaises(ValueError), Session(root, METHOD):
                self.fail("Uncommitted slot reused")
            self.assertEqual(len(self.adapter.calls), 3)
            self.assertTrue((root / ".batches" / "00.start").exists())

    def test_configuration_and_provenance(self):
        for cause in ("timeout_limit", "source", "unexpected_tool", "usage", "effort"):
            root = self.root.with_name(cause)
            self.adapter = MockAdapter(cause)
            with self.subTest(fault=cause), self.assertRaises(ValueError), Session(root, METHOD) as s:
                self.send(s)
            self.assertTrue((root / "requests.jsonl").is_file())
            with self.assertRaises(ValueError), Session(root, METHOD):
                self.fail("Invalid receipt committed")

    def test_missing_counts_prevent_completion(self):
        self.adapter = MockAdapter("unknown")
        with Session(self.root, METHOD) as s:
            self.send(s)
        self.adapter.fault = None
        with Session(self.root, METHOD) as s:
            for i in range(32):
                self.send(s, i)
            with self.assertRaises(ValueError):
                s.finish()
        self.assertEqual(len(self.adapter.calls), 96)
        self.assertFalse((self.root / ".batches" / "complete").exists())

    def test_replay_checks_entire_job(self):
        with Session(self.root, METHOD) as s:
            self.send(s)
        for index, value in enumerate(("other", "changed", FIELDS[::-1], lambda row: {})):
            batch = jobs(0)
            modified = list(batch[1])
            modified[index] = value
            batch[1] = tuple(modified)
            with Session(self.root, METHOD) as s, self.assertRaises(ValueError):
                s.send(self.adapter, MockMeter, batch)
        with Session(self.root, METHOD) as s:
            self.send(s)
            with self.assertRaises(ValueError):
                self.send(s)  # same slot under a new batch index
        self.assertEqual(len(self.adapter.calls), 3)

    def test_changed_receipt_or_log_rejected(self):
        with Session(self.root, METHOD) as s:
            self.send(s)
        for path in ("attempts.jsonl", "requests.jsonl", "private/b0-2.json",
                     ".batches/00.start", ".batches/00.done"):
            item = self.root / path
            original = item.read_bytes()
            changed = original.replace(b"then", b"next").replace(b"b0-2", b"b0-3")
            item.write_bytes(changed if changed != original else original + b" ")
            with self.subTest(path=path), self.assertRaises(ValueError), Session(self.root, METHOD):
                self.fail("Altered history accepted")
            item.write_bytes(original)
        (self.root / "private" / "extra.pending").touch()
        with self.assertRaises(ValueError), Session(self.root, METHOD):
            self.fail("Unknown pending file")
        self.assertEqual(len(self.adapter.calls), 3)

    def test_logged_failure_is_not_reissued(self):
        def invalid(_):
            raise ValueError("synthetic")

        batch = [(n, p, f, invalid) for n, p, f, _ in jobs(0)]
        for _ in range(2):
            with Session(self.root, METHOD) as s:
                rows = s.send(self.adapter, MockMeter, batch)
                self.assertTrue(all(r["status"] == "invalid_expression" for r in rows))
                self.adapter.fault = "timeout"
                self.assertTrue(all(r["status"] == "failed_delivery" for r in self.send(s, 1)))
        self.assertEqual(len(self.adapter.calls), 6)

    def test_reject_foreign_root_and_invalid_jobs(self):
        with self.assertRaises(ValueError):
            Session(self.root, "A"*64)
        foreign = self.root.with_name("foreign")
        foreign.mkdir()
        with self.assertRaises(ValueError), Session(foreign, METHOD):
            self.fail("Unreserved directory")
        for malformed in (jobs(0)[:2], jobs(0)[:1]*3, [("../x", "msg", FIELDS, dict)] + jobs(0)[1:]):
            with Session(self.root, METHOD) as s, self.assertRaises(ValueError):
                s.send(self.adapter, MockMeter, malformed)
        self.assertFalse(self.adapter.calls)


if __name__ == "__main__":
    unittest.main()
