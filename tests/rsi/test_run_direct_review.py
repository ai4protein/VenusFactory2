"""Isolated end-to-end scheduling, interruption and replay on invented counts."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import run_direct_review as run


def proposal(generation):
    # G1 rejects x=0. G2 accepts the switch to trying and keeping at x=0.
    program = dict(seed=[0, 0 if generation == 1 else -1, 0, 100, 0, -100, 0],
                   axis=[1, 0, 0, 0, 0, 0, 0], judge=[25, 50, 0])
    return json.dumps(dict(hypothesis="h", rationale="r", falsifier="f", program=json.dumps(program)))


def synthetic(row, prompt, fields, evidence):
    if not evidence or row["prompt"] != prompt:
        raise AssertionError("Unexpected request")
    slot = row["id"]
    if slot == "g5-c1-learn":
        raise TimeoutError()
    row.update(exit=0, actual_model="synthetic", version="fixture", input_tokens=7, output_tokens=4,
               total_tokens=11, cached_input_tokens=3, reasoning_output_tokens=2)
    if slot == "g5-c2-reset":
        return "{}"
    if slot == "g5-c3-fixed":
        return "x"*8001
    if slot == "g5-c4-state":
        return None
    return proposal(int(slot[1]))


def paths():
    return {f"{c}-{arm}": [] for c in range(1, 7) for arm in ("learn", "reset", "fixed", "state")}


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf8")


class DirectSchedule(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()/"fixture"
        self.base.mkdir()
        self.calls = self.base/"calls"
        self.batches = {c: [Counter({(0, 0, 1000, 1000): 1152}) for _ in range(15)]
                        for c in range(1, 7)}
        self.enterContext(patch.object(run, "BASE", self.base))
        self.enterContext(patch.object(run, "inputs", return_value={"synthetic": "fixture"}))
        # Calibration is outside the development loop.
        self.enterContext(patch.object(run.direct_pairs, "design",
                                       return_value=({"mock": 1}, self.batches, object())))
        provider = self.enterContext(patch.object(run.runner.desktop, "request",
                                                  side_effect=AssertionError("Desktop disabled")))
        self.addCleanup(provider.assert_not_called)
        self.enterContext(redirect_stdout(StringIO()))

    def dispatch(self):
        write(self.base/"dispatch.json", dict(requested="gpt-6.3-astra", effort="ultra",
              timeout=360, answer_limit=8000, arms=["learn", "reset", "fixed", "state"],
              sha={"synthetic": "fixture"}, groups={"mock": 1}))

    def test_initialization_links_rotation_and_no_future_batch_leak(self):
        history = paths()
        initial, links = run.requests(1, history, self.batches)
        self.assertEqual((len(initial), len(links)), (6, 24))
        order = ("learn", "reset", "fixed", "state")
        for c in range(1, 7):
            shared = f"g1-c{c}-{order[(c+1) % 4]}"
            state = json.loads(initial[shared].splitlines()[-1])
            self.assertEqual((state["path"], state["parent"], state["feedback"]), (c, run.policy.INITIAL, []))
            for arm in order:
                self.assertEqual(links[f"{c}-{arm}"], shared)
                event = run.policy.advance([], arm, run.policy.parse(proposal(1)), None,
                                           [], self.batches[c][:3])
                history[f"{c}-{arm}"].append(event)
        prompts, slots = run.requests(2, history, self.batches)
        self.assertEqual((len(prompts), len(set(prompts.values()))), (18, 18))
        for c in range(1, 7):
            self.assertEqual(slots[f"{c}-learn"], slots[f"{c}-reset"])
            self.assertEqual(len({slots[f"{c}-{a}"] for a in order}), 3)
            self.batches[c][3:] = [Counter({(9999, 0, 0, 0): 1152})]*12
        self.assertEqual(run.requests(2, history, self.batches), (prompts, slots))

    def test_all_generations_failure_preservation_and_physical_accounting(self):
        ledger = run.collect(complete=synthetic, workers=3)
        paths_by_arm, usage = ledger["histories"], ledger["usage"]
        self.assertEqual(set(paths_by_arm), set(paths()))
        self.assertEqual([len(v) for v in paths_by_arm.values()], [5]*24)
        self.assertEqual(Counter(k[:2] for k in usage), Counter(g1=6, g2=18, g3=24, g4=24, g5=24))
        self.assertEqual({e["slot"] for v in paths_by_arm.values() for e in v}, set(usage))
        self.assertEqual(sum(u["total_tokens"] or 0 for u in usage.values()), 95*11)
        self.assertIsNone(usage["g5-c1-learn"]["total_tokens"])
        errors = {"g5-c1-learn": "transport_exception", "g5-c2-reset": "invalid_program",
                  "g5-c3-fixed": "oversize_response", "g5-c4-state": "empty_response"}
        self.assertEqual({k: v["error"] for k, v in usage.items() if v["error"]}, errors)
        for label, events in paths_by_arm.items():
            arm = label.split("-")[1]
            self.assertEqual([e["action"] for e in events[:2]], ["initialize", "accept"])
            self.assertEqual(events[2]["action"], "accept" if arm == "reset" else "reject")
            self.assertEqual(events[2]["before"], events[0 if arm == "reset" else 1]["retained"])
            for e in events:
                self.assertEqual(e["retained"]["judge"], [0, 50, 0] if arm == "fixed" else [25, 50, 0])
                if e["slot"] in errors:
                    self.assertEqual(e["action"], "failed")
                    self.assertEqual(e["error"], errors[e["slot"]])
                    self.assertEqual(e["before"], e["retained"])
                    self.assertIsNone(e["proposal"])
                    self.assertEqual(e["gains"], [0]*3)
        with patch.object(run.runner, "invoke", side_effect=AssertionError("Re-sampling")):
            self.assertEqual(run.collect(), ledger)
            self.assertEqual(run.collect(complete=synthetic, workers=2), ledger)

    def test_resume_partial_round_reuses_failed_shared_slot(self):
        self.calls.mkdir()
        self.dispatch()
        prompts, links = run.requests(1, paths(), self.batches)
        slot = links["1-learn"]
        target = self.calls/(slot+".json")
        run.response(self.calls, slot, prompts[slot], lambda *args, **kwargs: None)
        original = target.read_bytes()
        ledger = run.collect(complete=synthetic)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(ledger["usage"][slot]["error"], "empty_response")
        for arm in run.policy.ARMS:
            first = ledger["histories"]["1-"+arm][0]
            self.assertEqual((first["slot"], first["action"]), (slot, "failed"))
            self.assertEqual(first["retained"], run.policy.INITIAL)

    def test_all_failed_preserves_six_receipts_and_cannot_resample(self):
        def timeout(*args, **kwargs):
            raise TimeoutError()

        with self.assertRaisesRegex(RuntimeError, "All requests failed"):
            run.collect(complete=timeout)
        self.assertFalse((self.base/"locked.json").exists())
        self.assertFalse((self.base/"decisions.json").exists())
        records = {p.name: p.read_bytes() for p in self.calls.iterdir()}
        self.assertEqual(len(records), 6)
        self.assertTrue(all(json.loads(row)["error"] == "transport_exception" for row in records.values()))
        with (patch.object(run.runner, "invoke", side_effect=AssertionError("Retry")),
              self.assertRaisesRegex(RuntimeError, "All requests failed")):
            run.collect(complete=synthetic)
        self.assertEqual({p.name: p.read_bytes() for p in self.calls.iterdir()}, records)

    def test_receipt_identity_limits_status_and_token_subsets(self):
        self.calls.mkdir()
        slot, prompt = "g1-c2-state", "synthetic"
        p, error, saved = run.response(self.calls, slot, prompt, synthetic)
        self.assertIsNone(error)
        self.assertEqual(p["judge"], [25, 50, 0])
        oversized = "x"*8001
        for faulty in (dict(id="wrong"), dict(prompt="wrong"), dict(prompt_sha256="bad"),
                       dict(requested="other"), dict(effort="other"), dict(exit=1),
                       dict(raw="wrong"), dict(answer_sha256="bad"), dict(input_tokens=True),
                       dict(output_tokens=-1), dict(cached_input_tokens=8), dict(reasoning_output_tokens=5),
                       dict(total_tokens=10), dict(input_tokens=None), dict(raw=None),
                       dict(raw=oversized, answer_sha256=sha256(oversized.encode()).hexdigest())):
            write(self.calls/(slot+".json"), dict(saved, **faulty))
            with self.subTest(fields=list(faulty)), self.assertRaises(ValueError):
                run.response(self.calls, slot, prompt, None)
        with self.assertRaisesRegex(ValueError, "Missing response"):
            run.response(self.calls, "absent", prompt, None)

    def test_replay_checks_receipts_schedule_decisions_and_lock(self):
        ledger = run.collect(complete=synthetic)
        target = self.calls/(next(iter(ledger["usage"]))+".json")
        with patch.object(run.runner, "invoke", side_effect=AssertionError("Retry")):
            for f in (target, self.base/"dispatch.json", self.base/"decisions.json", self.base/"locked.json"):
                old = f.read_bytes()
                write(f, dict(json.loads(old), amended=True))
                with self.subTest(name=f.name), self.assertRaises(ValueError):
                    run.collect(complete=synthetic)
                f.write_bytes(old)
            with patch.object(run, "inputs", return_value={"synthetic": "shift"}), self.assertRaises(ValueError):
                run.collect()
            self.assertEqual(run.collect(), ledger)

    def test_exposure_pending_and_out_of_order_receipts_abort_before_sampling(self):
        with patch.object(run.runner, "invoke", side_effect=AssertionError("No request")):
            for name in ("panel.json", "test.json", "results.json"):
                exposed = self.base/name
                exposed.touch()
                with self.assertRaisesRegex(ValueError, "Exposed"):
                    run.collect(complete=synthetic)
                exposed.unlink()
            self.calls.mkdir(exist_ok=True)
            pending = self.calls/"g1-c1-fixed.pending"
            pending.touch()
            with self.assertRaisesRegex(ValueError, "Missing dispatch"):
                run.collect(complete=synthetic)
            self.dispatch()
            with self.assertRaisesRegex(ValueError, "Pending"):
                run.collect(complete=synthetic)
            pending.unlink()
            for name, expected in (("g1-c1-learn.json", "Unexpected slot"),
                                   ("g2-c1-learn.json", "Earlier round")):
                premature = self.calls/name
                premature.touch()
                with self.assertRaisesRegex(ValueError, expected):
                    run.collect(complete=synthetic)
                premature.unlink()


if __name__ == "__main__":
    unittest.main()
