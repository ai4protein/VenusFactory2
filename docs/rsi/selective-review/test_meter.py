"""In-memory delivery and authentication tests. Never dispatch a model request."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import meter
import writer


def _encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(raw):
    return sha256(raw).hexdigest()


def _line(obj):
    return _encode(obj) + b"\n"


def _events(rows):
    events = []
    origin = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for offset in range(0, len(rows), 3):
        group = rows[offset:offset + 3]
        for k, row in enumerate(group):
            stamp = origin + timedelta(seconds=2 * offset + k)
            events.append(dict(event="reserved", name=row["case"], utc=stamp.isoformat(),
                               prompt_digest=row["request"]))
        for k, row in enumerate(group):
            stamp = origin + timedelta(seconds=2 * offset + 3 + k)
            events.append(dict(event=row["status"], name=row["case"], utc=stamp.isoformat(),
                               digest=_digest(_line(row))))
    return events


class _Memory:
    """Path-like interface restricted to the synthetic byte dictionary."""

    def __init__(self, files, key=""):
        self.files = files
        self.key = key

    def __truediv__(self, key):
        return _Memory(self.files, key)

    def read_bytes(self):
        return self.files[self.key]


class TestMeter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.exposures = [], []
        pool = [[(i + j) % 8 for j in range(6)] + [i % 2] for i in range(8)]
        cls.waves = [[[pool] * 4 for _ in range(8)] for _ in range(4)]
        cls.source_pin = _digest(b"synthetic revision")

        def send(jobs):
            group = []
            for case, prompt, _, _ in jobs:
                i = len(cls.rows)
                status = {0: "invalid_expression", 1: "failed_delivery"}.get(i, "valid")
                usage = dict(input_tokens=100, output_tokens=20, total_tokens=120,
                             cached_input_tokens=10, reasoning_output_tokens=5)
                row = dict(case=case, status=status, requested="gpt-6.3-astra",
                           effort="ultra", version="synthetic", cost_usd=None,
                           observed_model=False, observed_effort=False, seconds=1.25,
                           reconnections=2, usage=usage,
                           issues=["timeout"] if status == "failed_delivery" else [],
                           rule=dict(sample=2, edit="x", gate="g") if status == "valid" else None,
                           request=_digest(prompt.encode()), receipt_digest=_digest(case.encode()))
                cls.rows.append(row)
                group.append(row)
            return group

        # Exercise the real writer order and exposure serialization, using
        # only synthetic pools and a local callback in place of delivery.
        with patch.object(writer, "history", return_value=cls.waves):
            cls.policies = writer.run(send, cls.exposures.append)
        cls.events = _events(cls.rows)

    def _bundle(self):
        contents = {"requests.jsonl": b"".join(map(_line, self.rows)),
                    "attempts.jsonl": b"".join(map(_line, self.events)),
                    "exposures.jsonl": b"".join(map(_line, self.exposures)),
                    "programs.json": _encode(self.policies)}
        return contents

    def _seal(self, contents, **fields):
        refs = {name.split(".")[0]: _digest(raw) for name, raw in contents.items()
                if name != "programs.lock"}
        refs.update(methods=self.source_pin, panel=writer.PANEL)
        refs.update(fields)
        contents["programs.lock"] = _encode(refs)
        return _digest(contents["programs.lock"])

    def _authenticate(self, files, digest):
        with patch.object(meter, "pin", return_value=self.source_pin), \
                patch.object(writer, "history", return_value=self.waves):
            return meter.authenticate(_Memory(files), digest)

    def test_writer_round_trip_and_usage(self):
        files = self._bundle()
        programs, report = self._authenticate(files, self._seal(files))
        self.assertEqual(programs, self.policies)
        self.assertEqual(len(programs), 9)
        self.assertEqual(programs[0]["programs"][0], programs[0]["programs"][1])
        self.assertEqual(programs[0]["status"][0], "invalid_expression")
        self.assertEqual(len(self.exposures), 36)
        all_rows = report["all"]
        self.assertEqual(all_rows["requests"], 36)
        self.assertEqual(all_rows["status"], dict(valid=34, failed_delivery=1, invalid_expression=1))
        self.assertEqual(all_rows["tokens"], dict(input_tokens=3600, output_tokens=720,
                         total_tokens=4320, cached_input_tokens=360, reasoning_output_tokens=180))
        self.assertEqual(all_rows["tokens"], all_rows["known"])
        self.assertEqual(all_rows["seconds"], 45)
        self.assertEqual(all_rows["reconnects"], 72)
        self.assertEqual(all_rows["missing_cost"], 36)
        self.assertEqual(report["invalid"]["tokens"]["total_tokens"], 240)
        self.assertEqual([w["valid"] for w in report["by_wave"]], [7, 9, 9, 9])
        self.assertEqual({k: v["valid"] for k, v in report["by_arm"].items()},
                         {"linked": 11, "shuffled": 11, "blind": 12})
        self.assertTrue(all(v["requests"] == 12 for v in report["by_arm"].values()))

    def test_missing_telemetry(self):
        rows = deepcopy(self.rows)
        rows[1]["usage"].update(output_tokens=None, total_tokens=None, reasoning_output_tokens=None)
        rows[2].update(cost_usd=0.01, observed_model=True, observed_effort=True)
        result = meter.usage(rows, _events(rows))
        overall = result["all"]
        self.assertIsNone(overall["tokens"]["total_tokens"])
        self.assertEqual(overall["known"]["total_tokens"], 4200)
        self.assertEqual(overall["missing"]["output_tokens"], 1)
        self.assertEqual(overall["tokens"]["input_tokens"], 3600)
        self.assertEqual(overall["missing_cost"], 35)
        self.assertEqual((overall["model_confirmed"], overall["effort_confirmed"]), (1, 1))
        self.assertEqual(result["by_arm"]["linked"]["tokens"]["total_tokens"], 1440)
        self.assertIsNone(result["by_arm"]["shuffled"]["tokens"]["total_tokens"])

    def test_invalid_accounting_even_when_digests_match(self):
        for key, value in (("input_tokens", -1), ("output_tokens", True),
                           ("total_tokens", 121), ("cached_input_tokens", 101),
                           ("reasoning_output_tokens", 21), ("total_tokens", 2**63)):
            with self.subTest(key=key, value=value):
                rows = deepcopy(self.rows)
                rows[3]["usage"][key] = value
                with self.assertRaises(ValueError):
                    meter.usage(rows, _events(rows))
        for key, value in (("issues", ["unexpected_tool"]), ("rule", None),
                           ("observed_model", 1), ("seconds", -0.1), ("reconnections", -1),
                           ("effort", "low"), ("receipt_digest", "invalid")):
            with self.subTest(key=key):
                rows = deepcopy(self.rows)
                rows[3][key] = value
                with self.assertRaises(ValueError):
                    meter.usage(rows, _events(rows))

    def test_public_delivery_consistency(self):
        for i, field, val in ((1, "issues", []), (2, "issues", ["timeout"]),
                              (1, "issues", ["timeout"]*2), (1, "cost_usd", "n/a")):
            rows = deepcopy(self.rows)
            rows[i][field] = val
            with self.assertRaises(ValueError):
                meter.usage(rows, _events(rows))
        files = self._bundle()
        files["exposures.jsonl"] += _line(None)
        with self.assertRaises(ValueError):
            self._authenticate(files, self._seal(files))

    def test_event_order_and_binding(self):
        for i, key, value in ((0, "prompt_digest", "0"*64), (3, "digest", "0"*64),
                              (3, "event", "valid"), (1, "name", "other"),
                              (3, "utc", self.events[0]["utc"]),
                              (6, "utc", self.events[4]["utc"])):
            with self.subTest(i=i, key=key):
                events = deepcopy(self.events)
                events[i][key] = value
                with self.assertRaises(ValueError):
                    meter.usage(self.rows, events)
        rows = list(reversed(self.rows))
        with self.assertRaises(ValueError):
            meter.usage(rows, _events(rows))
        with self.assertRaises(ValueError):
            meter.usage(self.rows, self.events[:-1])

    def test_digest_and_manifest_checks(self):
        for filename in self._bundle():
            with self.subTest(filename=filename):
                files = self._bundle()
                pin = self._seal(files)
                files[filename] += b" "
                with self.assertRaises(ValueError):
                    self._authenticate(files, pin)
        files = self._bundle()
        for key in ("methods", "panel"):
            with self.assertRaises(ValueError):
                self._authenticate(files, self._seal(files, **{key: "0"*64}))
        with self.assertRaises(ValueError):
            self._authenticate(files, "f"*64)

    def test_resealed_inconsistent_inputs(self):
        files = self._bundle()
        bad = deepcopy(self.exposures)
        bad[0]["request"] = "e"*64
        files["exposures.jsonl"] = b"".join(map(_line, bad))
        with self.assertRaises(ValueError):
            self._authenticate(files, self._seal(files))
        files = self._bundle()
        files["programs.json"] = _encode(self.policies[::-1])
        with self.assertRaises(ValueError):
            self._authenticate(files, self._seal(files))


if __name__ == "__main__":
    unittest.main()
