from copy import deepcopy
import unittest

import request_log as log
import write_run as driver
from test_local_client import turn_result

c = log.c
book = log.book


def samples():
    meter = c.runtime()
    items, batches = [], []
    for i, jobs in enumerate(book.batches()):
        rows, tasks = [], []
        for j, job in enumerate(jobs):
            rec = turn_result(meter, c.json.dumps(c.p.START), billed=False, seen=False)
            row = c.project(meter, *rec)
            row.update(case=job.key, receipt=log.digest(job.key.encode()))
            rows.append(row)
            tasks.append((job, rec[2]))
        reserved = dict(event="reserved", index=i, utc=driver.utc(), plan="f"*64,
                        cases=log.expected(tasks), executable="d"*64)
        end = driver.terminal(tasks, rows, reserved, "d"*64, [k.key for k in jobs])
        batches.extend((reserved, end))
        items.extend(rows)
    return items, batches


class RequestLedger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bills, cls.events = samples()
        cls.probe = dict(executable="d"*64, cli="codex-cli 0.test")

    def test_unique_total(self):
        counts = log.account(self.bills, self.events, self.probe)
        self.assertEqual(counts["overall"]["totals"]["total_tokens"], 156*289)
        self.assertEqual(counts["overall"]["totals"]["cached_input_tokens"], 156*5)
        self.assertEqual(counts["overall"]["totals"]["reasoning_output_tokens"], 156*143)
        self.assertEqual(counts["arms"]["shared"]["n"], 12)
        self.assertEqual(counts["arms"]["rotated"]["n"], 48)
        self.assertEqual(counts["generations"]["4"]["n"], 36)
        self.assertEqual(counts["started"], 156)
        self.assertEqual(counts["overall"]["confirmed_model"], 0)
        self.assertEqual(counts["overall"]["confirmed_effort"], 0)
        self.assertIsNone(counts["overall"]["cost_usd"])
        self.assertTrue(counts["complete_metering"])

    def test_missing_usage(self):
        test = deepcopy(self.bills)
        test[51]["usage"] = dict.fromkeys(test[51]["usage"])
        test[51]["source"] = "unknown"
        report = log.account(test, self.events, self.probe)
        self.assertFalse(report["complete_metering"])
        self.assertIsNone(report["overall"]["totals"]["total_tokens"])
        self.assertEqual(report["overall"]["missing"]["input_tokens"], 1)

    def test_batch_authentication(self):
        jobs = next(book.batches())
        tasks = [(job, "simulated offer") for job in jobs]
        start, end = self.events[:2]
        for field, wrong in (("started", []), ("event", "reserved"),
                             ("responses", ["a"*64]*3), ("index", 1),
                             ("plan", "0"*64), ("utc", "2000-01-01T00:00:00Z")):
            with self.assertRaises(ValueError):
                log.verify_batch(0, start, end | {field: wrong}, tasks, self.bills[:3], "f"*64)
        with self.assertRaises(ValueError):
            log.verify_batch(0, start, end, tasks, self.bills[:3][::-1], "f"*64)

    def test_invalid_usage(self):
        first = self.bills[0]
        tests = ({"usage": first["usage"] | {"cached_input_tokens": 999}},
                 {"input_bytes": 1}, {"response_chars": 9000}, {"confirmed_model": 1},
                 {"extra": True}, {"status": "invalid_expression"}, {"cost_usd": -1.0})
        for change in tests:
            with self.assertRaises(ValueError):
                log.verify_row(first | change, next(book.batches())[0], "simulated offer")

    def test_changed_client(self):
        counts = log.account(self.bills, self.events, dict(executable="e"*64, cli="codex-cli 1"))
        self.assertEqual(len(counts["executable_differences"]), 104)
        self.assertEqual(len(counts["client_differences"]), 156)

    def test_two_receipts(self):
        duplicate = self.bills[-1] | {"receipt": self.bills[0]["receipt"]}
        with self.assertRaises(ValueError):
            log.account(self.bills[:-1]+[duplicate], self.events, self.probe)


if __name__ == "__main__":
    unittest.main()
