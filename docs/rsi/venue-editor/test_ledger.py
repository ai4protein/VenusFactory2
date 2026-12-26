"""Exercise the sealed request audit using temporary simulated receipts only."""
from contextlib import contextmanager, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check_ledger as audit
import run_editor as runner
from test_replay import PLAN, data, simulate


HEAD = "synthetic-head-for-only-this-test"


def _fixture(base, reply):
    plan = dict(PLAN, at=runner.runner.utc(),
                sources=dict.fromkeys(audit.SOURCES, sha256(HEAD.encode()).hexdigest()))
    runner.save(base / "registration.json", plan)
    with redirect_stdout(io.StringIO()):
        return runner.replay(base, data(), plan, HEAD, reply)


def _varied(row, prompt, fields, evidence):
    n = int(sha256(row["id"].encode()).hexdigest(), 16)
    if n % 17 == 0:
        raise OSError("synthetic")
    if n % 17 == 1:
        return None
    row.update(exit=0, version="codex-cli 0.0", reconnections=2, https_retry=True,
               input_tokens=43, output_tokens=19, cached_input_tokens=30, total_tokens=62,
               reasoning_output_tokens=3, cost_usd=0.001)
    if n % 17 == 2:
        return " " * 8001
    if n % 17 == 3:
        row.update(exit=1, error="cli_failed")
        return "synthetic"
    program = dict(edit=["mul", n % 3 + 1, "d"], trial=n % 2, keep=n % 5 - 2)
    return json.dumps(dict(program=json.dumps(program), hypothesis="synthetic",
                           rationale="test", falsifier="test"))


@contextmanager
def _alter(base, name, change, *, reseal=True):
    target, seal = base / name, base / "sealed.json"
    original, lock = target.read_bytes(), seal.read_bytes()
    row = json.loads(original)
    change(row)
    try:
        target.write_bytes(json.dumps(row).encode())
        if reseal:
            hashes = json.loads(lock)
            hashes[name] = sha256(target.read_bytes()).hexdigest()
            seal.write_bytes(json.dumps(hashes).encode())
        yield
    finally:
        target.write_bytes(original)
        seal.write_bytes(lock)


class Ledger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.base = Path(folder.name)
        cls.book = _fixture(cls.base, simulate)

    def test_sharing_and_physical_usage(self):
        result = audit.audit(self.base)
        self.assertNotIn(HEAD, json.dumps(result, allow_nan=False))
        physical, logical = result["physical"], result["logical"]
        n = sum(map(len, self.book["order"]))
        self.assertEqual((physical["G1"]["n"], logical["G1"]["n"]), (12, 84))
        self.assertEqual(physical["all"]["n"], n)
        self.assertEqual(physical["all"]["total_tokens"], dict(reported_sum=112*n, unknown=0))
        self.assertEqual(logical["all"]["n"], 420)
        self.assertEqual(physical["all"]["failures"], dict(timeout=3, invalid_program=1))
        self.assertEqual(logical["all"]["failures"], dict(timeout=7, invalid_program=7))
        self.assertEqual(physical["all"]["cost_usd"], dict(reported_sum=None, unknown=n))
        self.assertEqual(physical["all"]["actual_model_unknown"], n)
        for field in ("cached_input_tokens", "reasoning_output_tokens"):
            self.assertEqual(physical["all"][field]["verified_subset"], n)
        for arm in audit.ARMS:
            self.assertEqual(result["logical_by_arm"][arm]["all"]["n"], 60)
        pairs = result["aligned_resampling"]
        self.assertEqual(pairs["G1"], {"shared_start": 12})
        for g in range(2, 6):
            self.assertEqual(pairs[f"G{g}"]["separate_requests"], 12)
        self.assertEqual(pairs["G2"]["both_failed"], 1)
        self.assertEqual(pairs["G3"]["identical_valid_programs"], 12)

    def test_diverging_programs_and_partial_metering(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            _fixture(base, _varied)
            report = audit.audit(base)["physical"]["all"]
        self.assertEqual(set(report["failures"]),
                         {"empty_response", "transport_exception", "oversize_response", "cli_failed"})
        unknown = report["failures"]["empty_response"] + report["transport_exceptions"]["OSError"]
        self.assertEqual(report["failed_unknown_tokens"], unknown)
        self.assertEqual(report["total_tokens"]["unknown"], unknown)
        known = report["n"] - unknown
        self.assertEqual(report["total_tokens"]["reported_sum"], known*62)
        self.assertEqual(report["reconnections"], known*2)
        self.assertEqual(report["https_switches"], known)
        self.assertAlmostEqual(report["cost_usd"]["reported_sum"], known*0.001)

    def test_modified_or_extra_files(self):
        with _alter(self.base, "registration.json", lambda d: d.update(seed="0"*64), reseal=False):
            with self.assertRaisesRegex(ValueError, "seal"):
                audit.audit(self.base)
        pending = self.base / "calls/synthetic.pending"
        pending.touch()
        try:
            with self.assertRaisesRegex(ValueError, "interrupted"):
                audit.audit(self.base)
        finally:
            pending.unlink()

    def test_resealed_receipt_changes(self):
        slot = self.book["order"][1][6]
        name = "calls/" + slot + ".json"
        start = json.loads((self.base / "registration.json").read_bytes())["at"]
        for field, value, reason in (
            ("started", start, "overlapping waves"),
            ("cached_input_tokens", 100, "token accounting"),
            ("reasoning_output_tokens", 20, "token accounting"),
            ("input_tokens", True, "token accounting"),
            ("total_tokens", 100, "token accounting"),
            ("requested", "unregistered", "request identity"),
            ("answer_sha256", "0"*64, "reply or failure"),
            ("prompt", "changed", "prompt digest"),
            ("cost_usd", -1, "invalid fee"),
            ("model_unavailable", True, "unavailable model"),
            ("version", [], "invalid CLI version"),
            ("error", "timeout", "invalid timeout"),
            ("error", "transport_exception", "ambiguous exception"),
        ):
            with self.subTest(field=field), _alter(self.base, name, lambda d: d.update({field: value})):
                with self.assertRaisesRegex(ValueError, reason):
                    audit.audit(self.base)

    def test_resealed_history_changes(self):
        first = self.book["order"][0][0]
        for reason, change in (
            ("dispatch order", lambda d: d["order"][2].reverse()),
            ("usage or failure", lambda d: d["usage"][first].update(error="timeout")),
            ("inconsistent action", lambda d: d["history"]["5-real"][1].update(action="W")),
            ("parent or child", lambda d: d["history"]["5-real"][4].update(parent=None)),
            ("incorrect installed", lambda d: d["history"]["1-fixed"][4].update(installed=None)),
            ("shared request", lambda d: d["history"]["1-repeat"][2].update(
                slot=d["history"]["1-real"][2]["slot"])),
        ):
            with self.subTest(reason=reason), _alter(self.base, "ledger.json", change):
                with self.assertRaisesRegex(ValueError, reason):
                    audit.audit(self.base)


if __name__ == "__main__":
    unittest.main()
