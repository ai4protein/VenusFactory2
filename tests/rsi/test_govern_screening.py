"""Synthetic rule decisions and offline collection. Never open real study records."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import warnings

from scripts.evidence_lab import govern_screening as trials, screen_release

rules = trials.rules
ZERO = dict(gate=0, audit=0, carry=0, penalty=0)
STRICT = dict(ZERO, gate=1000)
MIXED = [[.02, .04, -.09]]
POSITIVE = [[.02, .02, .02]]


def response(rule):
    return json.dumps(dict(hypothesis="Synthetic.", rationale="Example.", falsifier="Test.",
                           program=json.dumps(rule)))


class GovernanceTests(unittest.TestCase):
    def test_strict_program_and_envelope(self):
        for key, low, high in (("gate", -10000, 1000), ("audit", -1000, 1000),
                               ("carry", 0, 100), ("penalty", -100, 100)):
            for value in (low, high):
                rule = {**ZERO, key: value}
                self.assertEqual(rules.parse(response(rule)), rule)
            for invalid in (low - 1, high + 1, 0.0, False, "0", None):
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    rules.parse(response({**ZERO, key: invalid}))
        valid = response(ZERO)
        fields = json.loads(valid)
        duplicate = '{"gate":0,' + fields["program"][1:]
        for raw in ("[]", valid + " trailing", '{"rationale":"duplicate",' + valid[1:],
                    response(dict(ZERO, extra=1)), response({"gate": 1}), response([ZERO]),
                    json.dumps(dict(fields, rationale=" ")), json.dumps(dict(fields, extra="x")),
                    json.dumps(dict(fields, program=duplicate)), json.dumps(dict(fields, program=ZERO))):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                rules.parse(raw)

    def test_disagreement_and_strict_boundaries_in_basis_points(self):
        # 3 and 1 percentage points blend to 150 bp. Half their gap costs 100 bp.
        rule = dict(ZERO, carry=25, penalty=50, audit=50)
        self.assertEqual(rules.act(rule, .03, .01), "rollback")
        self.assertEqual(rules.act(dict(rule, audit=49), .03, .01), "accept")
        self.assertEqual(rules.act(dict(rule, gate=300), .03, .01), "reject")
        self.assertEqual(rules.act(dict(rule, audit=150), .01, .03), "rollback")
        self.assertEqual(rules.act(dict(rule, penalty=-50, audit=249), .03, .01), "accept")
        self.assertEqual(rules.act(dict(rule, penalty=-50, audit=250), .03, .01), "rollback")
        self.assertEqual(rules.act(dict(rule, penalty=100), .01, .01), "accept")
        self.assertEqual(rule["audit"], 50)

    def test_all_permutations_contribute_to_average_cost(self):
        # Two false accepts cost .09 each. Each other error class misses .02 + .04.
        # Six ties and six correct decisions are zero-cost observations.
        result = rules.evaluate(ZERO, MIXED + POSITIVE + [[0, 0, 0]])
        self.assertEqual(result["counts"], dict(false_accept=2, false_reject=2, false_rollback=2,
                                                tie=6, correct=6))
        for key, cost in (("false_accept", .18), ("false_reject", .06), ("false_rollback", .06),
                          ("tie", 0), ("correct", 0)):
            self.assertAlmostEqual(result["contributions"][key], cost / 18)
        self.assertAlmostEqual(result["regret"], .30 / 18)
        with self.assertRaises(ValueError):
            rules.evaluate(ZERO, [[1, 2]])

    def test_incumbent_decides_even_when_candidate_would_disagree(self):
        first = rules.update(ZERO, STRICT, [MIXED, MIXED], None)
        self.assertEqual((first["action"], first["after"]), ("accept", STRICT))
        gains = [b["gain"] for b in first["evidence"]]
        self.assertAlmostEqual(gains[0], .03)
        self.assertEqual(rules.act(STRICT, *gains), "reject")
        summary = rules.feedback(first)["blocks"][0]
        self.assertEqual(summary["old"], dict(false_accept=300, false_reject=100, false_rollback=100))
        self.assertEqual(summary["new"], dict(false_accept=0, false_reject=200, false_rollback=0))
        self.assertEqual(summary["gain"], 300)

        second = rules.update(first["after"], ZERO, [POSITIVE, POSITIVE], None)
        self.assertEqual(rules.act(ZERO, *(b["gain"] for b in second["evidence"])), "accept")
        self.assertEqual((second["action"], second["after"]), ("reject", STRICT))
        reversal = rules.update(ZERO, STRICT, [MIXED, POSITIVE], None)
        self.assertEqual((reversal["action"], reversal["after"]), ("rollback", ZERO))
        failure = rules.update(STRICT, None, [], "invalid_program")
        self.assertEqual((failure["action"], failure["after"]), ("failed", STRICT))
        self.assertNotIn("blocks", rules.feedback(failure))
        for proposal, error in ((None, None), (ZERO, "invalid_program")):
            with self.assertRaises(ValueError):
                rules.update(STRICT, proposal, [], error)

    def test_disjoint_family_blocks_and_successfully_parsed_changes(self):
        def review(family):
            return SimpleNamespace(family=family, total=10, hits=lambda p: p["low"][1])

        reviews = [review(f"synthetic-{i}") for i in range(38)]
        paths = {(c, "feedback"): [dict(parent=trials.t.sc.primitive(0), proposal=None)]
                 for c in range(1, 7)}
        paths[1, "feedback"].append(dict(parent=trials.t.sc.primitive(0), proposal=trials.t.sc.primitive(1)))
        families, panels = trials.build(reviews + reviews[:1], paths)
        self.assertEqual(list(map(len, families)), [5] * 6 + [4] * 2)
        self.assertCountEqual(sum(families, []), [r.family for r in reviews])
        for group, block in zip(families, panels, strict=True):
            self.assertEqual(len(block), 21 + 1)
            self.assertEqual(block[-1], [.1] * len(group))
        self.assertEqual((families, panels), trials.build(reviews[::-1], paths))


class GovernanceCollection(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.folder = self.base / "calls"
        self.requests = []
        self.slots = [f"g1-c{c}-shared" for c in range(1, 7)] + [
            f"g{g}-c{c}-{a}" for g in range(2, 5) for c in range(1, 7)
            for a in (("history", "state") if (g + c) % 2 else ("state", "history"))]
        self.plan = dict(slots=self.slots)
        self.stub(patch("sys.stdout", new=io.StringIO()))
        self.desktop = self.stub(patch.object(trials.t.runner.desktop, "request",
                                              side_effect=AssertionError("No model calls")))
        self.addCleanup(self.desktop.assert_not_called)
        self.stub(patch.object(trials.t, "BASE", self.base))
        self.stub(patch.object(trials, "seal"))
        self.stub(patch.object(trials.t, "run", return_value=({}, {})))
        self.stub(patch.object(trials.t, "load", return_value={"development": []}))
        self.stub(patch.object(trials, "build", return_value=([], [MIXED] * 2 + [POSITIVE] * 6)))
        self.stub(patch.object(trials, "plan", return_value=self.plan))

    def stub(self, patcher):
        value = patcher.start()
        self.addCleanup(patcher.stop)
        return value

    def fake(self, row, question, fields, *, evidence):
        name = row["id"]
        self.requests.append(name)
        row.update(input_tokens=5, output_tokens=2, total_tokens=7)
        if name == "g3-c1-history":
            return "{}"
        if name == "g3-c1-state":
            raise OSError("Synthetic failure")
        if name.endswith("shared"):
            return response(STRICT)
        return response(dict(ZERO, gate=-1 if name.endswith("history") else -2))

    def test_shared_start_separate_histories_and_sealed_replay(self):
        paths, calls = trials.run(self.base, complete=self.fake)
        self.assertEqual(self.requests, self.slots)
        self.assertEqual(len(calls), 42)
        self.assertEqual(len(paths), 12)
        for (chain, arm), entries in paths.items():
            self.assertEqual(len(entries), 4)
            self.assertEqual(entries[0], paths[chain, "history"][0])
            for i, entry in enumerate(entries):
                request = json.loads(calls[entry["slot"]]["prompt"].splitlines()[-1])
                self.assertEqual(request, dict(chain=chain, round=i+1, current=ZERO if not i else STRICT,
                                              history=[rules.feedback(r) for r in entries[:i]]
                                              if arm == "history" else []))
                self.assertEqual(entry["after"], STRICT)
        self.assertEqual(paths[1, "history"][2]["error"], "invalid_program")
        self.assertEqual(paths[1, "state"][2]["error"], "transport_exception")
        self.assertEqual((paths, calls), trials.run(self.base, complete=self.fake))
        self.assertEqual(self.requests, self.slots)
        path = self.folder / (self.slots[0] + ".json")
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Receipt changed"):
            trials.run(self.base, complete=self.fake)
        self.assertEqual(self.requests, self.slots)

    def test_ambiguous_or_out_of_order_records_block_submission(self):
        self.folder.mkdir()
        trials.save(self.base / "dispatch.json", self.plan)
        for filename, reason in (("g1-c1-shared.pending", "Ambiguous"), ("unexpected.json", "Ambiguous"),
                                 ("g2-c1-history.json", "Missing earlier")):
            path = self.folder / filename
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, reason):
                trials.run(self.base, complete=self.fake)
            path.unlink()
        self.assertEqual(self.requests, [])

    def test_receipt_checks_before_retry(self):
        self.folder.mkdir()
        name = self.slots[0]
        with self.assertRaises(FileNotFoundError):
            trials.attempt(self.folder, name, "test", None)
        row, _, _ = trials.attempt(self.folder, name, "test", self.fake)
        path = self.folder / (name + ".json")
        for field in ("id", "prompt", "prompt_sha256", "requested", "effort", "raw", "answer_sha256", "total_tokens"):
            altered = {**row, field: 999 if field == "total_tokens" else "changed"}
            path.write_text(json.dumps(altered), encoding="utf8")
            with self.subTest(field=field), self.assertRaises(ValueError):
                trials.attempt(self.folder, name, "test", self.fake)
        self.assertEqual(self.requests, [name])

    def test_whole_generation_failure_preserves_attempts(self):
        with self.assertRaisesRegex(RuntimeError, "Whole generation failed"):
            trials.run(self.base, complete=lambda *args, **kwargs: "{}")
        self.assertCountEqual((p.stem for p in self.folder.glob("*.json")), self.slots[:6])
        self.assertFalse((self.base / "locked.json").exists())

    def test_collection_cli_blocks_online_and_missing_desktop(self):
        for env in ({"WEBUI_V2_MODE": "online"}, {"VENUSFACTORY_RUNTIME_MODE": "online"},
                    {"CODEX_APP_RUNTIME_CLI_PATH": ""}):
            settings = {"CODEX_APP_RUNTIME_CLI_PATH": "fake", **env}
            with (self.subTest(env=env), patch.dict(os.environ, settings, clear=True),
                  patch("sys.argv", ["govern_screening", "--collect"]),
                  patch.object(screen_release, "seal", side_effect=AssertionError("Must stop before seal")),
                  warnings.catch_warnings(), self.assertRaisesRegex(ValueError, "Desktop only")):
                warnings.simplefilter("ignore", RuntimeWarning)
                runpy.run_module(trials.__name__, run_name="__main__")


if __name__ == "__main__":
    unittest.main()
