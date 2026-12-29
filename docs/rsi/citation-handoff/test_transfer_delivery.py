"""No network, real model or article inputs. Exercise the production reservation paths."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import transfer_log as log
import transfer_study as study
from transport import digest, lines, pack, write
from write_rules import FIELDS, parse

METHOD = "2" * 64


def exercise(name, prompt, status="valid", total=True):
    ok = status != "failed_delivery"
    content = {k: "0" for k in FIELDS}
    content.update(lever="choose", aim="learning")
    if status == "invalid_expression":
        content["partition"] = "dummy"
    reply = json.dumps(content) if ok else None
    usage = dict(zip(log.COUNTS, (10, 5, 15, 1, 3))) if total else dict.fromkeys(log.COUNTS)
    return dict(
        id=name,
        prompt=prompt,
        prompt_sha256=digest(prompt.encode()),
        raw=reply,
        answer_sha256=digest(reply.encode()) if ok else None,
        seconds=2.5 if ok else 1200.3,
        timeout_limit=log.LIMIT,
        actual_model=None,
        observed_effort=None,
        effort=log.EFFORT,
        requested=log.RUNTIME,
        reconnections=0,
        cost_usd=None,
        problems=[] if ok else ["timeout"],
        error=None if ok else "timeout",
        version="codex-cli fake.1",
        usage_events=[usage],
        explicit_total=False,
        **usage,
    )


class Local:
    def __init__(self, errors=None):
        self.called = []
        self.errors = errors or {}
        self.delivery = SimpleNamespace(invoke=self.invoke)
        self.verify = log.original.adapter.runtime().verify

    def invoke(self, path, name, text, fields, timeout):
        assert timeout == 1200 and fields == FIELDS
        assert not path.exists() and name not in self.called
        self.called.append(name)
        if self.errors.get(name) == "crash":
            raise RuntimeError("synthetic failure")
        expected = self.errors.get(name, ("valid", True))
        rec = exercise(name, text, *expected)
        write(path, rec)
        return rec


def jobs(phase="transfer"):
    for batch in study.schedule(phase):
        yield [
            (study.case(phase, *v), "prompt:" + study.case(phase, *v), FIELDS, parse) for v in batch
        ]


class TestDelivery(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve() / "records"
        self.batches = list(jobs())

    def run_log(self, meter, phase="transfer", stop=None):
        with log.Reservation(self.base, METHOD, phase) as session:
            for i, wave in enumerate(jobs(phase)):
                session.send(meter, wave)
                if stop == i:
                    return None
            receipt = session.finish()
        records = lines(self.base / "requests.jsonl")
        trace = study.trace(phase, METHOD, records, lines(self.base / "attempts.jsonl"))
        self.assertEqual(receipt, trace)
        self.assertEqual((self.base / ".batches" / "complete").read_bytes(), pack(receipt))
        return records, receipt

    def test_full_prefix_recovery_without_reinvocation(self):
        endpoint = Local()
        self.run_log(endpoint, stop=2)
        self.assertEqual(len(endpoint.called), 9)
        rows, receipt = self.run_log(endpoint)
        self.assertEqual((len(endpoint.called), len(rows)), (96, 96))
        self.assertTrue(receipt["metered"])
        self.assertTrue(study.gate("transfer", rows)["advance"])
        with self.assertRaises(ValueError):
            self.run_log(endpoint)
        self.assertEqual(len(endpoint.called), 96)

    def test_unmetered_failure_is_terminal_and_ineligible(self):
        last = self.batches[-1][0][0]
        endpoint = Local({last: ("failed_delivery", False)})
        rows, receipt = self.run_log(endpoint)
        result = study.gate("transfer", rows)
        self.assertTrue(result["support"])
        self.assertFalse(result["metered"] or result["advance"] or receipt["metered"])
        self.assertEqual(result["account"]["all"]["measured_only"]["total_tokens"], 15 * 95)
        self.assertIsNone(result["account"]["all"]["totals"]["total_tokens"])

    def test_fifth_batch_limit_and_namespace(self):
        endpoint = Local({"successor-0-matched-5": ("invalid_expression", True)})
        rows, receipt = self.run_log(endpoint, "successor")
        self.assertEqual((receipt["batches"], len(endpoint.called)), (8, 24))
        self.assertTrue(study.gate("successor", rows)["advance"])
        self.assertEqual(rows[2]["status"], "invalid_expression")
        with self.assertRaises(ValueError):
            self.run_log(endpoint, "transfer")

    def test_partial_batch_cannot_resume(self):
        bad = self.batches[0][0][0]
        meter = Local({bad: "crash"})
        with self.assertRaises(RuntimeError):
            self.run_log(meter)
        self.assertEqual(len(lines(self.base / "attempts.jsonl")), 6)
        with self.assertRaises(ValueError):
            self.run_log(meter)
        self.assertEqual(len(meter.called), 3)

    def test_changed_order_cannot_resume(self):
        endpoint = Local()
        self.run_log(endpoint, stop=0)
        with (
            self.assertRaises(ValueError),
            log.Reservation(self.base, METHOD, "transfer") as session,
        ):
            session.send(endpoint, self.batches[0][::-1])
        self.assertEqual(len(endpoint.called), 3)

    def test_damaged_receipt_stops_at_boundary(self):
        endpoint = Local()
        self.run_log(endpoint, stop=0)
        item = next((self.base / "private").glob("*.json"))
        item.write_bytes(item.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.run_log(endpoint)
        self.assertEqual(len(endpoint.called), 3)

    def test_binding_to_protocol(self):
        endpoint = Local()
        self.run_log(endpoint, stop=0)
        with self.assertRaises(ValueError), log.Reservation(self.base, "4" * 64, "transfer"):
            self.fail("different method accepted")

    def test_mismatch_does_not_consume_another_slot(self):
        endpoint = Local()
        job = self.batches[0][0]
        path = self.base.parent / (job[0] + ".json")
        for field, value in (
            ("timeout_limit", 720),
            ("requested", "other"),
            ("observed_effort", "other"),
            ("actual_model", "other"),
            ("prompt", "other"),
            ("answer_sha256", "0" * 64),
        ):
            with self.subTest(field=field):
                data = exercise(*job[:2])
                data[field] = value
                path.write_bytes(pack(data))
                with self.assertRaises(ValueError):
                    log.project(endpoint, job, path)
        self.assertEqual(endpoint.called, [])

    def test_scoped_event_provenance(self):
        endpoint = log.original.adapter.runtime()
        old = endpoint.delivery._Turn
        with self.assertRaises(RuntimeError), log.explicit_totals(endpoint):
            self.assertIsNot(old, endpoint.delivery._Turn)
            raise RuntimeError("fixture")
        self.assertIs(old, endpoint.delivery._Turn)


if __name__ == "__main__":
    unittest.main()
