"""Synthetic scheduling and sealed-replay tests. No study cache or provider."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import run_review_inheritance as run


def answer(cut):
    program = dict(seed=[50, cut], direction=[0, 1], regions=[], window=1)
    return json.dumps(dict(hypothesis="test", rationale="fixture", falsifier="example",
                           program=json.dumps(program)))


def complete(row, prompt, fields, evidence):
    if not evidence or row["prompt"] != prompt:
        raise AssertionError("Expected the scheduled prompt")
    if row["id"] == "g5-c1-inherit":
        raise TimeoutError()
    row.update(exit=0, actual_model="synthetic", version="test", input_tokens=7,
               output_tokens=4, total_tokens=11, cached_input_tokens=3, reasoning_output_tokens=2)
    if row["id"] == "g5-c2-reset":
        return "{}"
    if row["id"] == "g5-c3-inherit_state":
        return "x"*8001
    if row["id"] == "g5-c4-reset_state":
        return None
    # G1 always withdraws. G2 accepts a better program. From G3 the
    # inherited and reset parents differ in all six chains.
    return answer(100 if row["id"].startswith("g1-") else -100)


def write(path, row):
    path.write_text(json.dumps(row), encoding="utf8")


def paths():
    return {f"{c}-{a}": [] for c in run.CHAINS for a in run.policy.ARMS}


class ReviewSchedule(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()/"study"
        self.base.mkdir()
        self.calls = self.base/"calls"
        self.batches = {c: [Counter({(2, 1, 7): 3}) for _ in range(15)] for c in run.CHAINS}
        self.enterContext(patch.object(run, "BASE", self.base))
        self.enterContext(patch.object(run, "inputs", return_value={"synthetic": "fixture"}))
        network = self.enterContext(patch.object(run.runner.desktop, "request",
                                                 side_effect=AssertionError("Desktop disabled")))
        self.addCleanup(network.assert_not_called)

    def collect(self, provider=None):
        with (patch.object(run, "design", return_value=({}, self.batches)),
              redirect_stdout(StringIO())):
            return run.collect(complete=provider, workers=3)

    def test_design_hash_order_balance_and_identity(self):
        panels = {}
        all_scores = {}
        for offset, (source, count) in enumerate(run.PANELS, 1):
            # Encode the source and group ID as an inert integer score.
            values = {i: 1000*offset+i for i in range(1, count+4)}
            panels[source] = {"rows": [dict(topic=i, reviews=[[[v]*16]*9]*6)
                                       for i, v in values.items()]}
            all_scores[source] = values

        def fixture(path):
            if path == self.base.parent/"trial-learning"/"decisions.json":
                return {"histories": {}}
            self.assertEqual(path, self.base.parent/path.parent.name/"panel.json")
            return panels[path.parent.name]

        def ordered(pools, rules, offers):
            return [Counter({(pools[0][0], 0, 0): 39}) for _ in range(2)]

        with (patch.object(run, "read", side_effect=fixture),
              patch.object(run.transfer.ix.trial, "_paths", return_value=({}, {}, {})),
              patch.object(run.transfer, "ordered", side_effect=ordered)):
            plan, batches = run.design()
            for c in range(1, 7):
                expected = [Counter() for _ in range(15)]
                for name, n in (("trial-learning", 75), ("generator-inheritance", 75),
                                ("index-transfer", 90)):
                    scores = all_scores[name]
                    sequence = sorted(scores, key=lambda i: sha256(
                        f"review-v1|{name}|{c}|{i}".encode()).digest())[:n]
                    self.assertEqual(plan[str(c)][name], sequence)
                    for i, topic in enumerate(sequence):
                        expected[i % 15][scores[topic], 0, 0] += 6*78
                self.assertEqual(batches[c], expected)
                self.assertEqual([b.total() for b in batches[c]], [7488]*15)
            panels["trial-learning"]["rows"] = panels["trial-learning"]["rows"][:74]
            with self.assertRaisesRegex(ValueError, "Insufficient"):
                run.design()

    def test_deduplication_rotation_and_future_batches_hidden(self):
        history = paths()
        initial, links = run.requests(1, history, self.batches)
        self.assertEqual((len(initial), len(links)), (6, 24))
        self.assertEqual(len(set(initial.values())), 6)
        p = run.policy.parse(answer(100))
        for c in run.CHAINS:
            first = run.policy.ARMS[(c+1) % 4]
            for a in run.policy.ARMS:
                name = f"{c}-{a}"
                self.assertEqual(links[name], f"g1-c{c}-{first}")
                history[name].append(run.policy.advance([], a, p, None, [], self.batches[c][:3]))
        second, ref = run.requests(2, history, self.batches)
        self.assertEqual(len(second), 12)
        for c in run.CHAINS:
            self.assertEqual(ref[f"{c}-inherit"], ref[f"{c}-reset"])
            self.assertEqual(ref[f"{c}-inherit_state"], ref[f"{c}-reset_state"])
            self.assertNotEqual(ref[f"{c}-inherit"], ref[f"{c}-inherit_state"])
            self.batches[c][3:] = [Counter({(7, 4, -9999): 1})]*12
        self.assertEqual(run.requests(2, history, self.batches), (second, ref))
        for prompt in second.values():
            self.assertNotIn("-9999", prompt)

    def test_complete_schedule_counts_failures_and_offline_replay(self):
        ledger = self.collect(complete)
        history, usage = ledger["histories"], ledger["usage"]
        self.assertEqual(len(history), 24)
        self.assertEqual(sum(map(len, history.values())), 120)
        self.assertEqual(Counter(k[:2] for k in usage),
                         Counter(g1=6, g2=12, g3=24, g4=24, g5=24))
        self.assertEqual({e["slot"] for path in history.values() for e in path}, set(usage))
        self.assertEqual(sum(v["total_tokens"] or 0 for v in usage.values()), 89*11)
        self.assertIsNone(usage["g5-c1-inherit"]["total_tokens"])
        failures = {"g5-c1-inherit": "transport_exception", "g5-c2-reset": "invalid_program",
                    "g5-c3-inherit_state": "oversize_response", "g5-c4-reset_state": "empty_response"}
        self.assertEqual({k: v["error"] for k, v in usage.items() if v["error"]}, failures)
        for slot, error in failures.items():
            label = slot.split("-", 1)[1][1:]
            event = history[label][-1]
            self.assertEqual((event["slot"], event["error"], event["action"]), (slot, error, "failed"))
            self.assertEqual(event["retained"], event["before"])
            self.assertIsNone(event["proposed"])
        for c in run.CHAINS:
            inherited, reset = history[f"{c}-inherit"], history[f"{c}-reset"]
            self.assertEqual(inherited[:2], reset[:2])
            self.assertEqual(inherited[2]["action"], "reject")
            self.assertEqual(reset[2]["action"], "accept")
            self.assertNotEqual(inherited[2]["before"], reset[2]["before"])
        dispatch = run.read(self.base/"dispatch.json")
        self.assertEqual((dispatch["requested"], dispatch["effort"], dispatch["timeout"],
                          dispatch["answer_limit"]), ("gpt-6.3-astra", "ultra", 360, 8000))
        with patch.object(run.runner, "invoke", side_effect=AssertionError("Locked replay")) as invoke:
            self.assertEqual(self.collect(), ledger)
            self.assertEqual(self.collect(complete), ledger)
            invoke.assert_not_called()

    def test_shared_failure_charged_once_and_resumed_without_resampling(self):
        self.calls.mkdir()
        prompts, links = run.requests(1, paths(), self.batches)
        slot = links["1-inherit"]
        config = dict(requested="gpt-6.3-astra", effort="ultra", timeout=360, answer_limit=8000,
                      arms=list(run.policy.ARMS), sha=run.inputs(), groups={})
        write(self.base/"dispatch.json", config)
        run.response(self.calls, slot, prompts[slot], lambda *args, **kwargs: None)
        saved = (self.calls/(slot+".json")).read_bytes()
        with patch.object(run.runner, "invoke", wraps=run.runner.invoke) as invoke:
            ledger = self.collect(complete)
            self.assertEqual(invoke.call_count, len(ledger["usage"])-1)
        self.assertEqual((self.calls/(slot+".json")).read_bytes(), saved)
        self.assertEqual(ledger["usage"][slot]["error"], "empty_response")
        for arm in run.policy.ARMS:
            event = ledger["histories"]["1-"+arm][0]
            self.assertEqual((event["slot"], event["action"]), (slot, "failed"))
            self.assertEqual(event["retained"], run.policy.INITIAL)

    def test_whole_round_failure_preserved_and_never_retried(self):
        def timeout(*args, **kwargs):
            raise TimeoutError()

        with self.assertRaisesRegex(RuntimeError, "All requests failed"):
            self.collect(timeout)
        self.assertEqual(len(list(self.calls.iterdir())), 6)
        self.assertFalse((self.base/"locked.json").exists())
        self.assertFalse((self.base/"decisions.json").exists())
        with (patch.object(run.runner, "invoke", side_effect=AssertionError("Resampling")),
              self.assertRaisesRegex(RuntimeError, "All requests failed")):
            self.collect(complete)

    def test_prompt_identity_profile_and_accounting(self):
        self.calls.mkdir()
        slot = "g1-c1-test"
        program, error, record = run.response(self.calls, slot, "synthetic", complete)
        self.assertIsNone(error)
        self.assertEqual(program["seed"], [50, 100])
        oversized = "v"*8001
        for replacement in (dict(id="wrong"), dict(prompt="wrong"), dict(prompt_sha256="bad"),
                            dict(answer_sha256="bad"), dict(raw="bad"), dict(requested="other"),
                            dict(effort="other"), dict(input_tokens=True), dict(output_tokens=-1),
                            dict(total_tokens=10), dict(cached_input_tokens=8),
                            dict(reasoning_output_tokens=5), dict(exit=1),
                            dict(raw=oversized, answer_sha256=sha256(oversized.encode()).hexdigest())):
            write(self.calls/(slot+".json"), dict(record, **replacement))
            with self.subTest(fields=list(replacement)), self.assertRaises(ValueError):
                run.response(self.calls, slot, "synthetic", None)
        with self.assertRaisesRegex(ValueError, "Missing response"):
            run.response(self.calls, "absent", "synthetic", None)

    def test_modified_receipt_dispatch_decision_and_lock(self):
        ledger = self.collect(complete)
        target = self.calls/(next(iter(ledger["usage"]))+".json")
        with patch.object(run.runner, "invoke", side_effect=AssertionError("Replayed request")):
            for path in (target, self.base/"dispatch.json", self.base/"decisions.json",
                         self.base/"locked.json"):
                original = path.read_bytes()
                write(path, dict(run.read(path), changed=True))
                with self.subTest(name=path.name), self.assertRaises(ValueError):
                    self.collect(complete)
                path.write_bytes(original)
            self.assertEqual(self.collect(), ledger)

    def test_preexposure_and_interrupted_or_out_of_order_attempts(self):
        with patch.object(run.runner, "invoke", side_effect=AssertionError("No request")):
            for name in ("test.json", "results.json"):
                path = self.base/name
                path.touch()
                with self.assertRaisesRegex(ValueError, "Exposed"):
                    self.collect(complete)
                path.unlink()
            self.calls.mkdir()
            pending = self.calls/"g1-c1-inherit_state.pending"
            pending.touch()
            with self.assertRaisesRegex(ValueError, "Missing dispatch"):
                self.collect(complete)
            write(self.base/"dispatch.json", dict(requested="gpt-6.3-astra", effort="ultra",
                                                  timeout=360, answer_limit=8000,
                                                  arms=list(run.policy.ARMS), sha=run.inputs(), groups={}))
            with self.assertRaisesRegex(ValueError, "Pending"):
                self.collect(complete)
            pending.unlink()
            for name, expected in (("g1-c1-unknown.json", "Unexpected slot"),
                                   ("g2-c1-inherit.json", "Earlier round")):
                premature = self.calls/name
                premature.touch()
                with self.assertRaisesRegex(ValueError, expected):
                    self.collect(complete)
                premature.unlink()


if __name__ == "__main__":
    unittest.main()
