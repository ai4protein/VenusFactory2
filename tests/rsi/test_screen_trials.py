"""End-to-end screening trials using synthetic tables and an in-process fake."""
from __future__ import annotations

from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import screen_release as release
from scripts.evidence_lab import screen_trials as trials

ARMS = ("feedback", "masked", "fixed")
PHASES = ("gate", "audit", "feedback")
ZERO = dict(gate=0, audit=0, carry=0)


def names():
    yield from (f"g1-c{n}-shared" for n in range(1, 7))
    for g in range(2, 5):
        for c in range(1, 7):
            for j in range(3):
                yield f"g{g}-c{c}-" + ARMS[(c + g + j) % 3]


def save(path, data):
    path.write_bytes(json.dumps(data).encode())


def fixture(base):
    """All development comparisons tie. Each group has disjoint works and a distinct family."""
    (base / "PROTOCOL.md").write_bytes(b"synthetic only\n")
    (base / "rankings").mkdir()
    reviews, hashes = {}, {}
    groups = [f"g{g}-{role}" for g in range(1, 5) for role in PHASES] + ["test"]
    for j, group in enumerate(groups, 1):
        key = f"synthetic-{group}"
        path = base / "rankings" / (key + ".csv")
        reviews[key] = dict(status="use", family=f"family-{j}", group=group, n=100, positives=4)
        with path.open("w", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow("work label initial bm25 seed lexical title positive contrast bayes".split())
            for i in range(100):
                y = int(i in ((0, 16, 21, 24) if group != "test" else (0, 90, 91, 92)))
                writer.writerow([f"W{j}{i:03d}", y, i, i, *([""]*6 if i < 10 else [500]*6)])
        hashes[key] = sha256(path.read_bytes()).hexdigest()
    save(base / "rankings.json", hashes)
    save(base / "corpus.json", dict(reviews=reviews))


def proposal(name):
    g, c, arm = name.split("-")
    index = ("shared", *ARMS).index(arm)
    code = int(c[1:]) * 10 + int(g[1:]) + index
    return dict(cut=code, gate=-code, audit=-code, carry=index,
                low=[1, code, 0, 0, 0, 0], high=[0, 1, 0, 0, 0, code])


def payload(receipt):
    return json.loads(receipt["prompt"].splitlines()[-1])


class Fake:
    def __init__(self, failures=None):
        self.names = []
        self.failures = failures or {}

    def __call__(self, row, question, fields, *, evidence):
        name = row["id"]
        self.names.append(name)
        if not evidence or tuple(fields) != ("hypothesis", "rationale", "falsifier", "program"):
            raise AssertionError("Unexpected task")
        mode = self.failures.get(name)
        if mode == "transport_exception":
            raise OSError("synthetic failure")
        row.update(input_tokens=5, output_tokens=2, total_tokens=7)
        if mode == "empty_response":
            return None
        if mode == "invalid_program":
            return "{}"
        if mode == "oversize_response":
            return "x" * 8001
        return json.dumps(dict(hypothesis="private-" + name, rationale="example", falsifier="example",
                               program=json.dumps(proposal(name))))


class ScreeningTrials(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        fixture(self.base)
        self.calls = self.base / "calls"
        self.lock = self.base / "locked.json"
        self.start_patch(patch("sys.stdout", new=io.StringIO()))
        self.client = self.start_patch(patch.object(trials.runner.desktop, "request",
                                                    side_effect=AssertionError("Forbidden model call")))

    def start_patch(self, patcher):
        value = patcher.start()
        self.addCleanup(patcher.stop)
        return value

    def tearDown(self):
        self.client.assert_not_called()

    def test_rotation_shared_first_dispatch_and_offline_replay(self):
        model = Fake()
        histories, receipts = release.resume(self.base, model, 1)
        order = list(names())
        self.assertEqual(len(order), len(set(order)))
        self.assertEqual(model.names, order)
        self.assertEqual(set(receipts), set(order))
        self.assertEqual(sum(x["total_tokens"] for x in receipts.values()), 420)
        self.assertEqual(len(histories), 18)
        self.assertEqual(json.loads((self.base / "dispatch.json").read_bytes())["order"], order)
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual(release.seal(self.base), lock)
        for slot in order:
            self.assertEqual(lock["calls"][slot], sha256((self.calls / (slot + ".json")).read_bytes()).hexdigest())
        before = self.lock.read_bytes()
        self.assertEqual((histories, receipts), release.resume(self.base, model, 4))
        self.assertEqual((histories, receipts), release.resume(self.base))
        self.assertEqual(model.names, order)
        self.assertEqual(self.lock.read_bytes(), before)
        self.assertEqual({p.stem for p in self.calls.iterdir()}, set(order))

    def test_inherited_admission_and_separate_prompt_histories(self):
        histories, receipts = release.resume(self.base, Fake(), 3)
        for (c, arm), trajectory in histories.items():
            self.assertEqual([t["action"] for t in trajectory],
                             ["reject"] * 4 if arm == "fixed" else ["reject"] + ["accept"] * 3)
            seen = []
            for g, item in enumerate(trajectory, 1):
                slot = f"g{g}-c{c}-" + ("shared" if g == 1 else arm)
                self.assertEqual((item["slot"], item["proposal"]), (slot, proposal(slot)))
                expected = ZERO if arm == "fixed" or g == 1 else {k: seen[-1][k] for k in ZERO}
                self.assertEqual(item["rule"], expected)
                incoming = payload(receipts[slot])
                self.assertEqual(set(incoming), {"active", "previous_rule", "previous_trials",
                                                 "replicate", "generation"})
                self.assertEqual((incoming["generation"], incoming["replicate"]), (g, c))
                self.assertEqual(incoming["previous_rule"], expected)
                self.assertEqual(incoming["active"], trials.sc.BASE if g <= 2 or arm == "fixed" else seen[-1])
                past = incoming["previous_trials"]
                self.assertEqual([v["proposal"] for v in past], [] if arm == "masked" else seen)
                for old in past:
                    self.assertEqual(old["event"], "tie")
                    self.assertEqual(old["gains_bp"], dict.fromkeys(PHASES, 0))
                    self.assertEqual(old["controls_bp"], [0]*7)
                self.assertNotRegex(receipts[slot]["prompt"], r"family-\d+")
                for forbidden in ("synthetic-test", "private-", "requested", "total_tokens"):
                    self.assertNotIn(forbidden, receipts[slot]["prompt"])
                seen.append(proposal(slot))

    def test_failed_attempts_are_never_retried_and_preserve_prior_state(self):
        failed = {"g2-c1-feedback": "invalid_program", "g2-c2-masked": "transport_exception",
                  "g2-c3-fixed": "empty_response", "g2-c4-feedback": "oversize_response"}
        model = Fake(failed)
        histories, receipts = release.resume(self.base, model, 2)
        for slot, error in failed.items():
            _, c, arm = slot.split("-")
            a, b, c, _ = histories[int(c[1:]), arm]
            self.assertEqual((b["action"], b["event"], b["error"]), ("failed", "missing", error))
            self.assertEqual((c["parent"], c["rule"]), (a["active"], a["next_rule"]))
            self.assertIsNone(b["proposal"])
        self.assertIsNone(receipts["g2-c2-masked"]["total_tokens"])
        self.assertEqual(release.resume(self.base, model, 2), (histories, receipts))
        self.assertEqual(Counter(model.names), Counter(names()))

    def test_failed_generation_preserved_and_halts_before_next(self):
        model = Fake({slot: "invalid_program" for slot in names() if slot.startswith("g1-")})
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                release.resume(self.base, model, 1)
        self.assertEqual(model.names, list(names())[:6])
        self.assertEqual(len(list(self.calls.glob("*.json"))), 6)
        self.assertFalse(self.lock.exists())
        with self.assertRaises(ValueError):
            release.seal(self.base)

    def test_holdout_is_parsed_only_after_existing_seal(self):
        parsed = []
        original = trials.sc.Review.read

        def record(path, info):
            parsed.append(info["group"])
            return original(path, info)

        with patch.object(trials.sc.Review, "read", side_effect=record):
            with self.assertRaises(ValueError):
                release.read_test(self.base)
            self.assertFalse(parsed)
            release.resume(self.base, Fake(), 2)
            self.assertNotIn("test", parsed)
            parsed.clear()
            stored = self.lock.read_bytes()
            self.lock.unlink()
            with self.assertRaises(ValueError):
                release.read_test(self.base)
            self.assertFalse(parsed)
            release.seal(self.base)
            self.assertEqual(self.lock.read_bytes(), stored)
            self.assertNotIn("test", parsed)
            parsed.clear()
            output = release.read_test(self.base)
            self.assertEqual(parsed, ["test"])
            self.assertEqual(set(output), {"test"})
            self.assertEqual(output["test"][0].key, "synthetic-test")

    def test_damaged_seal_missing_call_or_altered_metadata_never_redraws(self):
        release.resume(self.base, Fake(), 3)
        model = Fake()
        for path in (self.calls / "g1-c1-shared.json", self.base / "dispatch.json",
                     self.base / "PROTOCOL.md", self.base / "rankings" / "synthetic-test.csv", self.lock):
            original = path.read_bytes()
            path.write_bytes(original + (b"!" if path == self.lock else b"\n"))
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                release.read_test(self.base)
            with self.assertRaises(ValueError):
                release.resume(self.base, model, 4)
            path.write_bytes(original)
        (self.calls / "g4-c6-fixed.json").unlink()
        with self.assertRaises(ValueError):
            release.resume(self.base, model, 1)
        self.assertFalse(model.names)

    def test_incomplete_collection_replays_each_existing_slot_before_resuming(self):
        model = Fake()
        release.resume(self.base, model)
        self.lock.unlink()
        for slot in list(names())[8:]:
            (self.calls / (slot + ".json")).unlink()
        model = Fake()
        path = self.calls / "g1-c1-shared.json"
        original = path.read_bytes()
        data = json.loads(original)
        data["prompt"] += "invalid"
        save(path, data)
        with self.assertRaises(ValueError):
            release.resume(self.base, model)
        self.assertFalse(model.names)
        path.write_bytes(original)
        release.resume(self.base, model)
        self.assertEqual(model.names, list(names())[8:])

    def test_ambiguous_attempts_and_generation_gaps_block_dispatch(self):
        self.calls.mkdir()
        model = Fake()
        for name in ("g2-c1-feedback.pending", "extra.json"):
            path = self.calls / name
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                release.resume(self.base, model, 4)
            path.unlink()
        save(self.base / "dispatch.json", trials.plan(self.base))
        save(self.calls / "g2-c1-feedback.json", {})
        with self.assertRaisesRegex(ValueError, "earlier generation"):
            release.resume(self.base, model, 3)
        self.assertFalse(model.names)

    def test_family_cannot_cross_development_and_holdout(self):
        path = self.base / "corpus.json"
        document = json.loads(path.read_bytes())
        document["reviews"]["synthetic-test"]["family"] = "family-1"
        save(path, document)
        model = Fake()
        with self.assertRaisesRegex(ValueError, "Family shared"):
            release.resume(self.base, model)
        self.assertFalse(model.names)
