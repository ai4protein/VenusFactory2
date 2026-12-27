"""Synthetic numerical deliveries against the published pilot manifest."""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import unittest

from audit_slots import verify


META = json.loads(Path(__file__).with_name("pilot_lock.json").read_bytes())
START = datetime(2025, 1, 1, tzinfo=timezone.utc)
TOKEN_KEYS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
              "reasoning_output_tokens")
PROGRAM = {"entry": 0, "keep": 0}


def digest(data):
    return sha256((json.dumps(data, separators=(",", ":"), sort_keys=True)+"\n").encode()).hexdigest()


def call(name, i):
    start = START+timedelta(hours=i)
    return dict(input_tokens=40, output_tokens=20, total_tokens=60, cached_input_tokens=10,
                reasoning_output_tokens=8, actual_model=None, version="codex-cli 0.1.0",
                started=start.isoformat(), finished=(start+timedelta(seconds=5)).isoformat(),
                events=[["thread.started", 0.1], ["turn.started", 0.3], ["reconnect", 0.4],
                        ["https_retry", 0.5], ["item.completed.agent_message", 2.0],
                        ["turn.completed", 4.0]], seconds=5, completed_by_360s=True,
                turn_completed_seconds=4, exit=0, reconnections=1, https_retry=True,
                prompt_sha256=digest("prompt"+name), answer_sha256=digest("answer"+name),
                receipt=digest(name), program=deepcopy(PROGRAM), formula_digest=digest(PROGRAM),
                cost_usd=None, error=None, problems=[])


def budget(report):
    rows = list(report["slots"].values())
    counters = {}
    for k in TOKEN_KEYS:
        totals = [r[k] for r in rows]
        counters[k] = dict(known=sum(v or 0 for v in totals), unknown=totals.count(None))
    report["budget"] = dict(calls=len(rows), counters=counters,
                            reconnects=sum(r["reconnections"] for r in rows),
                            https=sum(r["https_retry"] for r in rows),
                            failures=dict(Counter(r["error"] for r in rows if r["error"])))


def account():
    return dict(gain="0", ceiling="0", regret=["0"]*4, actions="R"*20, forced="0"*20,
                missed=0, harmful_trial=0, premature=0, harmful_keep=0)


def sample(stop=None):
    waves = META["waves"][:stop]
    data = dict(stopped=stop is not None, lock=digest(META),
                slots={k: call(k, i) for i, wave in enumerate(waves) for k in wave})
    rounds = 5 if stop is None else int(waves[-1][0][1])-1
    paths = data["paths" if stop is None else "partial"] = {}
    for i in range(3):
        for arm in ("linked", "masked", "reassigned"):
            rows = []
            for g in range(1, rounds+1):
                key = f"g{g}-s{i}-" + ("common" if g == 1 else arm)
                record = dict(slot=key, incumbent=deepcopy(PROGRAM), installed=deepcopy(PROGRAM),
                              base="0", realized="0", before=account(), after=account(),
                              offers=["0"]*4, action="R", decisions={
                                  k: [False, False, False, "0", "0"] for k in
                                  ("self", "initial", "fixed", "refuse", "accept", "withdraw")})
                if arm == "reassigned" and g < 5:
                    record["mapping"] = dict(changed=0, crossing=0, different_report=False)
                rows.append(record)
            name = f"{i}-{arm}"
            paths[name] = rows if stop else dict(path=rows, readout=[
                dict(value="0", audit=account()) for _ in range(6)],
                reports=[[[0]*10 for _ in range(4)] for _ in range(1 if arm == "masked" else 5)])
    budget(data)
    return data


def fail(r, problem):
    r.update(program=None, error=problem, problems=[] if problem == "invalid_program" else [problem])
    del r["formula_digest"]


def incomplete(r):
    r.update(dict.fromkeys(TOKEN_KEYS))
    r.update(turn_completed_seconds=None, completed_by_360s=False, answer_sha256=None, exit=None,
             events=[], https_retry=False, reconnections=0)


class SlotAuditTests(unittest.TestCase):
    def test_full_waves_and_unreported_usage(self):
        data = sample()
        row = data["slots"]["g1-s1-common"]
        row.update(dict.fromkeys(TOKEN_KEYS))
        row["actual_model"] = META["model"]
        budget(data)
        result = verify(data, META)
        self.assertEqual((result["waves"], result["calls"], result["early"]), (13, 39, 39))
        self.assertEqual(result["counters"]["total_tokens"], dict(known=2280, unknown=1))
        self.assertEqual(result["missing_model"], 38)

    def test_incomplete_and_duplicate_commitments(self):
        data = sample()
        for kind in ("slot", "wave", "path", "receipt", "budget", "digest", "lock"):
            bad = deepcopy(data)
            if kind == "slot":
                bad["slots"].pop("g1-s1-common")
            if kind == "wave":
                for k in META["waves"][2]:
                    bad["slots"].pop(k)
            if kind == "path":
                bad["paths"]["1-masked"]["path"].pop()
            if kind == "receipt":
                bad["slots"]["g1-s1-common"]["receipt"] = bad["slots"]["g1-s0-common"]["receipt"]
            if kind == "budget":
                bad["budget"]["counters"]["cached_input_tokens"]["unknown"] = False
            if kind == "digest":
                bad["slots"]["g1-s0-common"]["program"]["entry"] = "u"
            if kind == "lock":
                bad["lock"] = "a"*64
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                verify(bad, META)
        altered = deepcopy(META)
        altered["waves"][1].reverse()
        data["lock"] = digest(altered)
        with self.assertRaises(ValueError):
            verify(data, altered)

    def test_start_and_early_stop_boundaries(self):
        for stop in (1, 2, 4, 9, 13):
            data = sample(stop)
            with self.assertRaises(ValueError):
                verify(data, META)
            for key in META["waves"][stop-1]:
                fail(data["slots"][key], "invalid_program")
            budget(data)
            out = verify(data, META)
            self.assertEqual(out["failures"], {"invalid_program": 3})
            self.assertEqual(out["calls"], 3*stop)
        data = sample(2)
        row = data["slots"]["g1-s0-common"]
        fail(row, "effort_mismatch")
        for k in META["waves"][1]:
            fail(data["slots"][k], "invalid_program")
        budget(data)
        with self.assertRaisesRegex(ValueError, "stop boundary"):
            verify(data, META)

    def test_violations_abort_single_wave(self):
        for error in ("desktop_unavailable", "unexpected_tool", "model_mismatch",
                      "model_unavailable", "effort_mismatch"):
            data = sample(1)
            row = data["slots"]["g1-s0-common"]
            fail(row, error)
            if error == "desktop_unavailable":
                incomplete(row)
                row["version"] = None
            if error == "unexpected_tool":
                row["events"].insert(4, ["unexpected_item", 1.2])
            if error == "model_mismatch":
                row["actual_model"] = "mismatch"
            budget(data)
            with self.subTest(error=error):
                self.assertTrue(verify(data, META)["stopped"])

    def test_timeout_missing_and_known_counter_subsets(self):
        data = sample()
        row = data["slots"]["g2-s0-linked"]
        fail(row, "timeout")
        incomplete(row)
        row["problems"] += ["missing_completion"]
        start = datetime.fromisoformat(row["started"])
        row.update(seconds=721, finished=(start+timedelta(seconds=721)).isoformat(),
                   events=[["thread.started", 0.1], ["turn.started", 0.2]])
        decision = data["paths"]["0-linked"]["path"][1]
        decision.update(action="F", offers=None, after=None, decisions={})
        budget(data)
        result = verify(data, META)
        self.assertEqual(result["failures"], {"timeout": 1})
        self.assertEqual(result["early"], 38)
        row["total_tokens"] = 0
        budget(data)
        with self.assertRaises(ValueError):
            verify(data, META)

    def test_360_boundary_and_wave_order(self):
        data = sample()
        row = data["slots"]["g1-s0-common"]
        row.update(seconds=362, finished=(START+timedelta(seconds=362)).isoformat())
        for seconds, early in ((360, True), (360.0000001, False)):
            row.update(turn_completed_seconds=seconds, completed_by_360s=early)
            row["events"][-1][1] = round(seconds, 6)
            self.assertEqual(verify(data, META)["early"], 38+early)
        row["completed_by_360s"] = True
        with self.assertRaises(ValueError):
            verify(data, META)
        for offset in (10, 3601):
            bad = sample()
            row = bad["slots"]["g1-s1-common"]
            row.update(started=(START+timedelta(seconds=offset)).isoformat(),
                       finished=(START+timedelta(seconds=offset+5)).isoformat())
            with self.assertRaises(ValueError):
                verify(bad, META)

    def test_leaks_and_unreported_events(self):
        for changes in ({"prompt": "hidden"}, {"answer": "hidden"}, {"raw": "hidden"},
                        {"version": "unreviewed"}, {"actual_model": "other"},
                        {"https_retry": False}, {"reconnections": 0}, {"cost_usd": 1},
                        {"input_tokens": True}, {"cached_input_tokens": 41},
                        {"reasoning_output_tokens": 21}, {"total_tokens": 78}):
            data = sample()
            data["slots"]["g1-s0-common"].update(changes)
            budget(data)
            with self.subTest(keys=list(changes)), self.assertRaises(ValueError):
                verify(data, META)
        for kind in ("unknown", "unexpected_item", "shell", "turn.failed", "turn.completed"):
            data = sample()
            data["slots"]["g1-s0-common"]["events"].insert(4, [kind, 1.0])
            with self.subTest(event=kind), self.assertRaises(ValueError):
                verify(data, META)
        data = sample()
        row = data["paths"]["0-linked"]["path"][0]
        row["installed"]["entry"] = ["ifpos", 1, 0, "unreviewed"]
        with self.assertRaises(ValueError):
            verify(data, META)
        data = sample()
        data["paths"]["2-linked"]["reports"][0][1][8] = "hidden"
        with self.assertRaises(ValueError):
            verify(data, META)

    def test_declared_unknown_is_counted_not_treated_as_success(self):
        data = sample(1)
        for key in META["waves"][0]:
            row = data["slots"][key]
            fail(row, "invalid_event")
            row["events"].insert(4, ["unknown", 1.0])
        budget(data)
        self.assertEqual(verify(data, META)["unknown_events"], 3)


if __name__ == "__main__":
    unittest.main()
