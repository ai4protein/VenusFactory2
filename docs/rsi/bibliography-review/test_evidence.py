"""Numerical replay using generated rankings and a temporary fake writer."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import assessment
import bank
import checkpoints
import diagnostic_trace as trace
import episodes
import evidence
import interpretation
import recount
import test_assessment as fixture
import test_checkpoints as tiny
import test_experiment as dry
from tally import digest, wire


class AnonymousQueries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = tiny.history()
        queries = tiny.panel(reverse=True)
        cls.direct = checkpoints.experiment(queries, cls.history)
        cls.recorded, cls.table = trace.record(queries, cls.history)
        cls.blocks = [dict(questions=1, normalized=list(q.solo), raw=[q.hit] * 15)
                      for q, in queries]

    def test_rank_key_and_exact_replay_without_questions(self):
        self.assertEqual(wire(self.direct), wire(self.recorded))
        tree = tiny.LATER
        rank = [tree["base"], tree["pairs"]]
        raw = (json.dumps(rank, separators=(",", ":")) + "\n").encode("ascii")
        tag = sha256(raw).hexdigest()
        self.assertNotEqual(tag, trace.key(tree["base"], []))
        for i, (row,) in enumerate(self.table):
            self.assertEqual(set(row), {"hit", "solo", "tested"})
            self.assertEqual(row["tested"][tag], [int(i < 8), 0])
            for key, pair in row["tested"].items():
                self.assertRegex(key, r"^[a-f0-9]{64}$")
                self.assertEqual(len(pair), 2)
                self.assertTrue(all(type(n) is int for n in pair))
        with patch.object(episodes.Query, "recommend", side_effect=AssertionError("source query")):
            replayed = trace.replay(json.loads(wire(self.table)), self.history, self.blocks, 0)
        self.assertEqual(wire(replayed), wire(self.direct))

    def test_empty_malformed_and_unused_measurements(self):
        with self.assertRaises(ValueError):
            trace.replay([], self.history, [], 0)
        with self.assertRaises(ValueError):
            trace.replay([], self.history, self.blocks, 0)
        count = trace.key([100] + [0] * 11, [])
        for reason, edit in (
                ("block size", lambda t: t[0].clear()),
                ("diagnostic fields", lambda t: t[0][0].update(answer="forbidden")),
                ("reference result", lambda t: t[0][0].update(hit=1)),
                ("solo counts", lambda t: t[0][0].update(solo=[0] * 12)),
                ("ranking unavailable", lambda t: t[0][0]["tested"].pop(count)),
                ("tie code", lambda t: t[0][0]["tested"].update({count: [0, 2]})),
                ("integer range", lambda t: t[0][0]["tested"].update({count: [True, 0]})),
                ("unrecognized ranking", lambda t: t[0][0]["tested"].update({"a" * 64: [0, 0]}))):
            with self.subTest(reason=reason):
                data = deepcopy(self.table)
                edit(data)
                with self.assertRaisesRegex(ValueError, reason):
                    trace.replay(data, self.history, self.blocks, 0)

    def test_recomputed_result_and_summary_have_independent_checks(self):
        report = dict(reference=0, blocks=self.blocks, counterfactuals=digest(wire(self.direct)))
        for kind in ("submitted", "installed"):
            report[kind] = interpretation.analyze(self.direct, kind)
        altered = deepcopy(self.table)
        altered[0][0]["tested"][trace.key([100] + [0] * 11, [])][1] ^= 1
        with self.assertRaisesRegex(ValueError, "diagnostic replay"):
            trace.compare(report, altered, self.history)
        report["installed"]["positive"] += 1
        with self.assertRaisesRegex(ValueError, "diagnostic summary"):
            trace.compare(report, self.table, self.history)


def deliver(path, key, msg, fields, timeout):
    """Every mocked wave runs for one second on its own absolute time slot."""
    dry.deliver(path, key, msg, fields, timeout)
    gen, arm, line = key.split("-")
    g = int(gen[1:])
    wave = next(j for j, group in enumerate(dry.w.waves(g)) if (arm, int(line)) in group)
    start = datetime(2020, 1, g, 12, 0, 2 * wave, tzinfo=timezone.utc)
    row = json.loads(path.read_bytes())
    row.update(version="codex-cli 0.1.0", started=start.isoformat(),
               finished=(start + timedelta(seconds=1)).isoformat())
    dry.store(path, row)


def blind_plan(root):
    """Count available slots and boundary ties without reading any outcomes."""
    _, _, panels = dry.rel.inputs(root)
    plan = {}
    for name, groups in panels.items():
        slots = available = 0
        ties = [0] * 12
        for group in groups:
            for number in group:
                raw = (root / "numeric" / f"{number}.bin").read_bytes()
                scores = bank.decode(raw, digest(raw)).raw
                slots += 5
                available += min(5, len(scores))
                for i, col in enumerate(scores.T):
                    ordered = sorted(col, reverse=True)
                    ties[i] += int(len(ordered) > 5 and ordered[4] == ordered[5])
        plan[name] = dict(slots=slots, available=available, cutoff_ties=ties)
    return plan


class PortableEvidence(unittest.TestCase):
    def setUp(self):
        fixture.Assessment.setUp(self)
        self.calls.side_effect = deliver
        root = self.vault
        public = dry.rel.ROOT
        blind = public / "blind.json"
        source = json.loads(blind.read_bytes())
        source.update(panels=blind_plan(root))
        pin = dry.store(blind, source)
        for module in (dry.rel, dry.tr, assessment.exposure, evidence):
            self.enterContext(patch.object(module, "BLIND", pin))
        self.enterContext(patch.object(evidence, "ROOT", public))
        summary = root / "sensitivity" / "summary.json"
        revised = dict(json.loads(summary.read_bytes()), blind=pin)
        self.enterContext(patch.object(assessment, "PREVIOUS", dry.store(summary, revised)))

    def test_three_conditions_survive_anonymous_export(self):
        root = self.vault
        for g in range(1, 6):
            dry.tr.advance(root, g - 1, next_live=True)
            dry.rel.isolate(root, g, False)
            dry.ev.evaluate(root, g)
            stamp = digest((root / f"closed-{g}.json").read_bytes())
            dry.store(root / f"verified-{g}.json", dict(stamp=stamp))
            dry.store(root / f"recount-{g}.json", recount.verify(root, g))
        dry.rel.isolate(root, 5, True)
        direct = assessment.evaluate(root)
        proof = evidence.reduce_locally(root)
        folder = root / "anonymous"
        index = folder / "evidence.json"
        self.assertEqual(proof, digest(index.read_bytes()))
        self.assertNotEqual(evidence.RELEASE_INDEX, proof)
        with self.assertRaisesRegex(ValueError,"release index"):
            evidence.inspect(folder)
        self.enterContext(patch.object(evidence,"RELEASE_INDEX",proof))
        conditions = {"original", "popularity", "prior_removed"}
        filenames = {"diagnostic.json", "development.json", "evidence.json"}
        filenames.update(f"generation_{g}.json" for g in range(1, 6))
        filenames.update(f"trace_{k}.json" for k in conditions)
        self.assertEqual({p.name for p in folder.iterdir()}, filenames)
        self.assertEqual(set(direct["conditions"]), conditions)
        for name in filenames:
            self.assertNotIn(b"private", (folder / name).read_bytes())
        # After reduction only the anonymous files, public blind plan and the
        # two protocol inputs may be opened. The template is a local stub.
        allowed = {folder / name for name in filenames}
        allowed.update((dry.w.PROMPT, dry.w.BASE, evidence.ROOT / "blind.json"))
        original = Path.read_bytes

        def checked(path):
            self.assertIn(path, allowed)
            return original(path)

        with patch.object(Path, "read_bytes", checked), \
                patch.object(episodes.Query, "recommend", side_effect=AssertionError("raw query")):
            report, replay = evidence.inspect(folder)
        self.assertEqual(self.calls.call_count, 102)
        self.assertEqual(wire(replay), wire(direct))
        self.assertEqual(report["development"]["requests"], 102)
        resources = report["resources"]
        self.assertEqual(resources["total"]["totals"]["total_tokens"], dict(known=22440, unknown=0))
        self.assertEqual(resources["groups"]["shared"]["n"], 6)
        for arm in dry.w.ARMS:
            self.assertEqual(resources["groups"][arm]["n"], 24)
        for name in conditions:
            path = folder / f"trace_{name}.json"
            self.assertEqual(replay["conditions"][name]["trace"], digest(path.read_bytes()))
        import audit_tables
        location = root/"inspection"
        sizes = audit_tables.export(folder, location)
        self.assertEqual(sizes["requests"], 102)
        self.assertEqual(sizes["contrasts"], 168)
        total = json.loads((location/"index.json").read_bytes())
        self.assertEqual(total["evidence"], proof)
        for name, sha in total["tables"].items():
            self.assertEqual(sha, digest((location/(name+".csv")).read_bytes()))
        self.check_bad_exports(folder, replay)

    def check_bad_exports(self, folder, report):
        items = [json.loads((folder / f"generation_{g}.json").read_bytes()) for g in range(1, 6)]
        with self.assertRaisesRegex(ValueError, "diagnostic scope"):
            evidence.comparison(items, report, {})
        with self.assertRaisesRegex(ValueError, "anonymous measurements"):
            evidence.comparison(items, report, dict.fromkeys(report["conditions"], []))
        changed = deepcopy(report)
        changed["conditions"]["original"]["metadata"] = "not permitted"
        with self.assertRaisesRegex(ValueError, "diagnostic fields"):
            evidence.diagnostics_safe(changed)
        rankings = {key: json.loads((folder / f"trace_{key}.json").read_bytes())
                    for key in report["conditions"]}
        for key in ("chain", "gate", "exposure"):
            altered = deepcopy(report)
            altered[key] = "0"*64
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "frozen diagnostic identity"):
                evidence.comparison(items, altered, rankings)
        changed = deepcopy(report)
        changed["conditions"]["prior_removed"]["blocks"] = []
        with self.assertRaisesRegex(ValueError, "needs a diagnostic panel"):
            evidence.diagnostics_safe(changed)
        changed = deepcopy(report)
        arm = changed["conditions"]["prior_removed"]
        arm["alternative"]["previous_hits"] = 1 + sum(r["available"] for r in arm["blocks"])
        with self.assertRaisesRegex(ValueError, "other reference"):
            evidence.diagnostics_safe(changed)
        # Exercise the reference binding separately from the numerical checks.
        with patch.object(trace, "compare"):
            altered = deepcopy(report)
            altered["conditions"]["prior_removed"]["blocks"].pop()
            with self.assertRaisesRegex(ValueError, "paired diagnostic layout"):
                evidence.comparison(items, altered, rankings)
            for name in report["conditions"]:
                altered = deepcopy(report)
                r = altered["conditions"][name]
                r["reference"] = (r["reference"] + 1) % 15
                with self.subTest(reference=name), self.assertRaisesRegex(
                        ValueError, "diagnostic reference"):
                    evidence.comparison(items, altered, rankings)
            altered = deepcopy(report)
            prior = altered["conditions"]["prior_removed"]["alternative"]
            prior["previous_reference"] = (prior["previous_reference"] + 1) % 15
            with self.assertRaisesRegex(ValueError, "prior reference drift"):
                evidence.comparison(items, altered, rankings)
        index = folder / "evidence.json"
        original = index.read_bytes()
        edited = json.loads(original)
        edited["files"]["generation_2.json"] = digest(b"")
        dry.store(index, edited)
        with self.assertRaisesRegex(ValueError, "release index"):
            evidence.inspect(folder)
        edited = json.loads(original)
        edited["files"]["extra.json"] = digest(b"")
        dry.store(index, edited)
        with self.assertRaisesRegex(ValueError, "index fields"):
            evidence.inspect(folder)
        index.write_bytes(original)
        path = folder / "generation_1.json"
        saved = path.read_bytes()
        path.write_bytes(saved + b" ")
        with self.assertRaisesRegex(ValueError, "file commitment"):
            evidence.inspect(folder)
        path.write_bytes(saved)
        (folder / "extra.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "public contents"):
            evidence.inspect(folder)
