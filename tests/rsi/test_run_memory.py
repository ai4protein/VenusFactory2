"""Synthetic state transitions and complete desktop ledger tests without inference."""
from collections import Counter
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from scripts.evidence_lab import run_memory as run

dm, panel = run.dm, run.panel
A, B, C = dm.BANK[:3]


def raw(weights=B, **extra):
    body = dict(dm.START, weights=weights, **extra)
    return json.dumps(dict(hypothesis="h", rationale="r", falsifier="f", program=json.dumps(body)))


def rows():
    # A small but complete 15-block panel, with repeated article labels in every top ten.
    def items(i):
        return [[(k+j*i) % 200+1 for j in range(5)] + [1+(k//2) if k < 10 else 0] for k in range(200)]
    return [dict(topic=f"T{i}", family=f"F{i}", items=items(i)) for i in range(45)]


def small_design(data, chains):
    return dict(anchor=A, menu=[B, C],
                trios={str(c): panel.chunks(data.families, c)[0] for c in chains})


class RuleTests(unittest.TestCase):
    def test_parser_bounds_duplicates_and_boolean(self):
        self.assertEqual(dm.parse(raw()), dict(rule=dm.START, weights=B))
        for w in ([False, 1, 0, 0, 0], [0]*5, [0]*4, [101]*5, [-1]*5, [0.1]*5, "10000"):
            with self.assertRaises(ValueError):
                dm.parse(raw(w))
        for value in (raw(other=1), raw(cuts=[0]*8), raw(carry=True), raw(gate=-10002),
                      '{"program":"duplicate",' + raw()[1:]):
            with self.assertRaises(ValueError):
                dm.parse(value)

    def test_anchor_can_survive_rank_rollback_and_accept_policy(self):
        current = dict(rule=dm.START, weights=A)
        proposal = dict(rule=dm.gate.INITIAL, weights=C)
        # The challenger ranking loses to the anchor, but wins against the old ranking.
        values = {tuple(A): [10, 20, 30], tuple(B): [20, 40, 60], tuple(C): [21, 30, 69]}
        # The conservative proposal prevents harmful acceptances in blocks one and two.
        good, bad = [[(-1, 4, -7)]], [[(-1, 4, 3)]]
        update = dm.update(current, proposal, None, B, [good, good, bad], lambda w: values[tuple(w)])
        self.assertEqual(update["anchor_check"]["action"], "accept")
        self.assertEqual(update["rank"], dict(action="rollback", gains=[1, -10, 9], cost=9))
        self.assertEqual(update["upgrade"], dict(action="accept", gains=[7, 7, -3], cost=3))
        self.assertEqual(update["after"], dict(rule=proposal["rule"], weights=B))
        self.assertEqual(current, dict(rule=dm.START, weights=A))
        # Vary only delayed outcomes. The incumbent must make the same choice.
        values[tuple(C)][2] = 0
        changed = dm.update(current, proposal, None, B, [good]*3, lambda w: values[tuple(w)])
        self.assertEqual(update["after"], changed["after"])
        self.assertEqual((changed["rank"]["cost"], changed["upgrade"]["cost"]), (0, 0))

    def test_upgrade_rollback_does_not_discard_the_accepted_rank(self):
        current = dict(rule=dm.START, weights=A)
        proposal = dict(rule=dm.gate.INITIAL, weights=C)
        good, bad = [[(-1, 4, -2)]], [[(-1, 4, 5)]]
        change = dm.update(current, proposal, None, A, [good, bad, good],
                           lambda w: [1, 1, -1] if w == C else [0]*3)
        self.assertEqual(change["upgrade"]["action"], "rollback")
        self.assertEqual(change["rank"]["action"], "accept")
        self.assertEqual(change["after"], dict(rule=dm.START, weights=C))
        failed = dm.update(current, None, "timeout", A, [good]*3, Mock(side_effect=AssertionError))
        self.assertEqual(failed["after"], current)
        self.assertNotIn("rank", failed)

    def test_replay_counterfactual_is_distinct_from_recorded_mistakes(self):
        before, after = dict(rule=dm.START, weights=A), dict(rule=dm.gate.INITIAL, weights=B)
        event = dm.triage(dm.START, [-1, 2, -7])
        entry = dict(before=before, after=after, proposal=after, error=None,
                     rank=event, upgrade=event, anchor_check=event)
        blocks = [[[(-1, 2, -7), (3, -5, 4)]]] * 3
        original = deepcopy((entry, blocks))
        record = dm.memory(1, "record", [entry], blocks, [A, B])
        replay = dm.memory(1, "replay", [entry], blocks, [A, B])
        self.assertEqual(record["by_sign"]["-+"], [3, -3, 6, -21, 0, 0, 21])
        self.assertEqual(replay["by_sign"]["-+"], [3, -3, 6, -21, 0, 0, 0])
        self.assertEqual(record["decisions"][0]["rank"]["action"], "accept")
        self.assertEqual(replay["decisions"][0]["rank"]["action"], "reject")
        self.assertEqual(dm.memory(1, "state", [entry], blocks, [A, B]), {})
        self.assertEqual((entry, blocks), original)
        with self.assertRaises(ValueError):
            dm.memory(1, "record", [entry], blocks[1:], [A, B])

    def test_permutation_keeps_marginals_and_failed_slot(self):
        source = [6, 8, 11, -7, 0, 1]
        expected = sorted(range(len(source)), key=lambda j: sha256(f"vf-memory|null|trial|{j}".encode()).digest())
        self.assertEqual(dm.permute(source, "trial"), [source[i] for i in expected])
        state = dict(rule=dm.START, weights=A)
        path = []
        for value in source:
            event = dm.triage(dm.START, [0, 1, value])
            path.append(dict(error=None, before=state, after=state, proposal=state, rank=event,
                             upgrade=event, anchor_check=event))
        path.insert(1, dict(error="timeout", before=state, after=state))
        blocks = [[[(i, -i, z) for i, z in enumerate(source)]]] * (3*len(path))
        history = dm.memory(5, "permuted", path, blocks, source)
        self.assertEqual(history["decisions"][1], {"round": 2, "failed": True})
        for event in ("rank", "upgrade", "anchor_check"):
            future = [r[event]["gains"][2] for r in history["decisions"] if not r.get("failed")]
            self.assertCountEqual(future, source)
        self.assertEqual(sum(r[3] for r in history["by_sign"].values()), len(blocks)*sum(source))


class ScheduleTests(unittest.TestCase):
    def test_paired_schedule_and_order_balance(self):
        slots = [x for g in range(1, 6) for x in run.jobs(g)]
        self.assertEqual(len({n for _, _, n in slots}), 102)
        self.assertEqual(Counter(a for _, a, _ in slots), {"shared": 6, **{a: 24 for a in dm.ARMS}})
        for chain in range(1, 7):
            waves = [[a for c, a, _ in run.jobs(g) if c == chain] for g in range(2, 6)]
            for position in zip(*waves, strict=True):
                self.assertCountEqual(position, dm.ARMS)

    def test_groups_are_disjoint_and_seeded_from_the_same_calibration(self):
        data = Mock(expert=False, families={f"family-{i}": [] for i in range(570)})
        data.average.side_effect = lambda names, w: 1 if w == C else 0
        design = panel.train_design(data, run.CHAINS)
        self.assertEqual(len(design["calibration"]), 60)
        self.assertEqual(design["anchor"], C)
        self.assertEqual(len(design["menu"]), 15)
        self.assertNotIn(C, design["menu"])
        for c in run.CHAINS:
            expected = set(data.families) - set(design["calibration"])
            matched = sum(design["trios"][str(c)], [])
            self.assertEqual(len(matched), len(expected))
            self.assertEqual(set(matched), expected)
        data.expert = True
        with self.assertRaises(ValueError):
            panel.train_design(data, run.CHAINS)

    def test_duplicate_references_and_invalid_numbers(self):
        row = rows()[0]
        data = panel.Panel([row], source="historical")
        self.assertEqual(data.score(row["family"], A), 5000)
        for index, value in ((1, 2), (0, False), (5, -1), (5, 10001)):
            bad = deepcopy(row)
            bad["items"][0][index] = value
            with self.assertRaises(ValueError):
                panel.Panel([bad], source="historical")


class LedgerTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        temp = Path(stack.enter_context(TemporaryDirectory()))
        self.base = temp/"data"
        self.base.mkdir()
        self.folder = self.base/"calls"
        self.attempts = []
        stack.enter_context(redirect_stdout(io.StringIO()))
        stack.enter_context(patch.object(run.runner, "ROOT", temp))
        stack.enter_context(patch.object(panel, "train_design", small_design))
        # Exercise the real manifest logic with isolated source stubs and no real corpus.
        for module in (run, dm, dm.gate, run.runner.desktop):
            stack.enter_context(patch.object(module, "__file__", str(temp/Path(module.__file__).name)))
        for filename in ("run_memory", "memory_panel", "memory_development", "fetch_relish",
                         "attribution_corpus", "relish_corpus", "relish_exclusions", "score_memory",
                         "evaluate_memory", "run_attribution", "run_feedback", "feedback_attribution",
                         "decision_memory", "desktop", "screening", "accounting"):
            (temp/(filename+".py")).write_text("fixture", encoding="utf-8")
        for filename in ("PROTOCOL.md", "exclusions.json", "inventory.json"):
            (self.base/filename).write_text("{}", encoding="utf-8")
        run.save(self.base/"development.json", dict(rows=rows()))

    def fake(self, row, prompt, fields, *, evidence):
        self.attempts.append(row["id"])
        self.assertTrue(evidence)
        self.assertEqual(row["prompt"], prompt)
        if row["id"] == "g1-c2-shared":
            raise TimeoutError()
        row.update(input_tokens=47, output_tokens=3, total_tokens=50, cached_input_tokens=4,
                   reasoning_output_tokens=2, version="fake", reconnections=1, https_retry=True)
        if row["id"] == "g3-c2-record":
            return raw([0]*5)
        return raw()

    def test_billing_corruption_or_missing_counter(self):
        self.folder.mkdir()
        row, _, error = run.response(self.folder, "slot", "question", self.fake)
        self.assertIsNone(error)
        file = self.folder/"slot.json"
        for delta in [dict(total_tokens=49), dict(input_tokens=-1), dict(reasoning_output_tokens=True),
                      dict(total_tokens=50.0), dict(cached_input_tokens=48), dict(reasoning_output_tokens=4),
                      dict(prompt="changed"), dict(raw="another"), dict(effort="normal"),
                      dict(id="wrong"), dict(requested="other"), dict(input_tokens=None)]:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                file.write_text(json.dumps({**row, **delta}), encoding="utf-8")
                run.response(self.folder, "slot", "question", None)
        file.write_text(json.dumps(dict(row, input_tokens=None, total_tokens=None)), encoding="utf-8")
        self.assertIsNone(run.response(self.folder, "slot", "question", None)[0]["total_tokens"])

    def test_sealed_replay_failure_slots_and_tamper_protection(self):
        paths, design = run.collect(self.base, complete=self.fake, workers=3)
        self.assertEqual(len(self.attempts), 102)
        self.assertEqual(len(set(self.attempts)), 102)
        self.assertEqual(len(paths), 30)
        ledger = run.read(self.base/"decisions.json")
        self.assertEqual(len(ledger["usage"]), 102)
        self.assertEqual(sum(r["total_tokens"] or 0 for r in ledger["usage"].values()), 5050)
        self.assertIsNone(ledger["usage"]["g1-c2-shared"]["total_tokens"])
        self.assertEqual(ledger["usage"]["g3-c2-record"]["total_tokens"], 50)
        for arm in dm.ARMS:
            self.assertEqual(paths[2, arm][0]["error"], "transport_exception")
            self.assertEqual(paths[2, arm][0]["slot"], "g1-c2-shared")
            self.assertEqual(paths[2, arm][0]["before"], paths[2, arm][0]["after"])
        self.assertEqual(paths[2, "record"][2]["error"], "invalid_program")
        for c in run.CHAINS:
            for arm in dm.ALL:
                sequence = paths[c, arm]
                self.assertEqual(len(sequence), 5)
                self.assertEqual([r["after"] for r in sequence[:-1]], [r["before"] for r in sequence[1:]])
            for arm in dm.ARMS:
                req = run.read(self.folder/f"g2-c{c}-{arm}.json")
                data = json.loads(req["prompt"].splitlines()[-1])
                self.assertEqual(data["incumbent"], paths[c, arm][0]["after"])
                self.assertEqual(bool(data["history"]), arm != "state")
                if arm != "state":
                    self.assertEqual(len(data["history"]["decisions"]), 1)
        never = Mock(side_effect=AssertionError("No new inference"))
        run.save(self.base/"transfer.json", dict(redacted=True))
        # After sealing, even an explicit completion argument cannot cause new requests.
        self.assertEqual(run.collect(self.base, complete=never), (paths, design))
        self.assertEqual(run.collect(self.base), (paths, design))
        for p in (self.folder/"g4-c6-state.json", self.base/"dispatch.json",
                  self.base/"inventory.json", self.base/"decisions.json"):
            original = p.read_bytes()
            p.write_bytes(b'{"altered":true}')
            with self.subTest(p=p), self.assertRaises(ValueError):
                run.collect(self.base, complete=never)
            p.write_bytes(original)
        never.assert_not_called()

    def test_exposed_outcomes_pending_and_extra_slot_block_dispatch(self):
        file = self.base/"transfer.json"
        file.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Exposure"):
            run.collect(self.base, complete=self.fake)
        file.unlink()
        self.folder.mkdir()
        run.save(self.base/"dispatch.json", run.manifest(small_design(panel.Panel(rows(), source="historical"),
                                                                     run.CHAINS), self.base))
        for filename in ("g1-c1-shared.pending", "g6-c1-state.json"):
            p = self.folder/filename
            p.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Pending or extra"):
                run.collect(self.base, complete=self.fake)
            p.unlink()
        (self.folder/"g4-c1-record.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Later attempt"):
            run.collect(self.base, complete=self.fake)
        self.assertFalse(self.attempts)

    def test_no_replacement_after_complete_generation_failure(self):
        calls = Mock(side_effect=TimeoutError())
        for _ in range(2):
            with self.assertRaisesRegex(RuntimeError, "All slots failed"):
                run.collect(self.base, complete=calls)
        self.assertEqual(calls.call_count, 6)
        self.assertEqual(len(list(self.folder.glob("*.json"))), 6)
        self.assertFalse((self.base/"locked.json").exists())
