"""Simulate all writer slots. Never call the model or read an experimental answer."""

from copy import deepcopy
from datetime import datetime, timezone
import json
from unittest import TestCase
from unittest.mock import patch

from experience import ARMS, coded, shape
from test_experience import example
from test_trial import invented
from transport import digest, pack
from trial import INITIAL
from write_rules import (
    accounting,
    case,
    experiment,
    parse,
    program,
    request,
    schedule,
    trace,
    validate,
)


def strings():
    return dict({k: json.dumps(v) for k, v in INITIAL.export().items()}, aim="adapted", lever="choose")


def delivery(job, index):
    name, text, fields, parser = job
    values = strings()
    values["choose"] = json.dumps(["add", "d", index / 1000])
    need_status = "invalid_expression" if index in (1, 26, 40) else "valid"
    return dict(
        case=name,
        request=digest(text.encode()),
        status=need_status,
        requested="gpt-6.3-astra",
        effort="ultra",
        observed_model=False,
        observed_effort=False,
        version="simulated",
        seconds=1,
        reconnections=0,
        cost_usd=None,
        receipt_digest=digest(f"artificial-{index}".encode()),
        issues=[],
        usage=dict(
            input_tokens=8,
            output_tokens=12,
            total_tokens=20,
            cached_input_tokens=0,
            reasoning_output_tokens=8,
        ),
        total_source="summed",
        rule=parser(values) if need_status == "valid" else None,
    )


def simulate(env):
    rows = []
    events = []
    exposed = {}

    def fake(jobs):
        batch = []
        now = datetime.now(timezone.utc).isoformat()
        for job in jobs:
            row = delivery(job, len(rows))
            batch.append(row)
            rows.append(row)
            exposed[job[0]] = json.loads(job[1].splitlines()[-1])
            events.append(dict(event="reserved", name=job[0], utc=now, prompt_digest=row["request"]))
        for row in batch:
            events.append(
                dict(event=row["status"], name=row["case"], utc=now, digest=digest(pack(row)))
            )
        return batch

    with patch("write_rules.adapter.wave", side_effect=AssertionError):
        feedback, results = experiment(fake, env)
    trace(rows, events)
    return rows, events, exposed, feedback, results


class Budget(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.events, cls.exposed, cls.reports, cls.facts = simulate([example(invented())] * 4)

    def test_order(self):
        seen = set()
        for i, slots in enumerate(schedule()):
            self.assertEqual(set(k[1] for k in slots), set(ARMS))
            self.assertEqual({k[0] for k in slots}, {i % 8})
            self.assertEqual({k[2] for k in slots}, {i // 8 + 1})
            for k in slots:
                self.assertNotIn(case(*k), seen)
                seen.add(case(*k))
        self.assertEqual(len(seen), 96)
        self.assertEqual(len(self.rows), 96)
        self.assertEqual(self.facts["accounting"]["account"]["all"]["tokens"]["total_tokens"], 1920)
        self.assertEqual(self.facts["accounting"]["account"]["all"]["valid"], 93)
        self.assertTrue(self.facts["accounting"]["advance"])
        self.assertEqual(self.facts["logs"][1]["draft"], INITIAL.export())

    def test_privacy(self):
        previous = {}
        for log, row, b in zip(self.facts["logs"], self.rows, self.reports, strict=True):
            k = log["block"], log["arm"]
            state = self.exposed[row["case"]]
            self.assertEqual(state["offers"], previous.get(k, []))
            self.assertEqual(state["generation"], log["generation"])
            self.assertEqual(len(state["reports"]), log["generation"])
            self.assertEqual(state["reports"][-1], coded(b["summary"]))
            self.assertEqual(set(state), {"offers", "reports", "draft", "generation", "available"})
            if k[1] == "absent":
                self.assertEqual(state["available"], 0)
                self.assertEqual(state["reports"], [coded(shape())] * log["generation"])
            previous.setdefault(k, []).append(row["rule"])
        self.assertNotIn("citation-", request("absent", [], [shape()]))

    def test_unsafe(self):
        for key, val in [
            ("weight", "unknown"),
            ("choose", "y"),
            ("approve", "m"),
            ("credit", "__import__('sys')"),
            ("weight", "0.0000001"),
            ("weight", "8.01"),
            ("aim", "guess"),
            ("lever", "x"),
            ("partition", "h"),
        ]:
            with self.assertRaises(ValueError):
                parse(dict(strings(), **{key: val}))
        self.assertEqual(program(parse(strings())), INITIAL)
        with self.assertRaises(ValueError):
            program(dict(parse(strings()), hidden=5))

    def test_halts(self):
        rows = deepcopy(self.rows)
        for row in rows[:15]:
            row.update(status="invalid_expression", rule=None)
        self.assertFalse(accounting(rows)["advance"])
        rows = deepcopy(self.rows)
        rows[0]["usage"]["total_tokens"] = None
        rows[0]["total_source"] = "unknown"
        self.assertFalse(accounting(rows)["advance"])
        for key, value in [
            ("requested", "other"),
            ("effort", "other"),
            ("issues", ["unexpected_tool"]),
            ("status", "not_reserved"),
            ("total_source", "wrong"),
            ("receipt_digest", ""),
        ]:
            with self.assertRaises(ValueError):
                validate(dict(self.rows[0], **{key: value}))
        with self.assertRaises(ValueError):
            trace(self.rows, self.events[:-1])
        bad = deepcopy(self.rows)
        bad[0]["usage"]["input_tokens"] += 1
        with self.assertRaises(ValueError):
            trace(bad, self.events)
        with self.assertRaises(ValueError):
            validate(bad[0])
