"""Test the interrupted-study projection without dispatch or access to any later data."""

from copy import deepcopy
import unittest
from unittest.mock import patch

import scale_interruption as halt


class StopTests(unittest.TestCase):
    def setUp(self):
        self.d = halt.b.load(halt.HALT)
        self.assertEqual(
            halt.digest(halt.pack(self.d)),
            "44a1bd7a7dc5e8883993fc331c9c4f86128bd51f442dcfe8e6443f79602bffd6",
        )
        # Substitute dummy prompts in both linked projections.
        self.jobs = []
        for i, r in enumerate(self.d["rows"]):
            text = f"unit test {i}"
            self.jobs.append((r["case"], text, halt.study.writers.FIELDS, halt.study.writers.parse))
            r["request"] = halt.digest(text.encode())
            self.d["events"][i]["prompt_digest"] = r["request"]
            self.d["events"][i + 3]["digest"] = halt.digest(halt.pack(r))

    def rebuild(self):
        return halt.evidence(self.jobs, self.d["rows"], self.d["events"], self.d["exceptions"])

    def test_missing_usage_stays_unknown(self):
        x = self.rebuild()
        self.assertFalse(x["authorized"])
        self.assertIs(x["completion_seal"], False)
        self.assertEqual(x["reserved"] + x["unreserved"], x["planned"])
        self.assertEqual(x["unmeasured"], 3)
        self.assertTrue(x["usage"] and all(v is None for v in x["usage"].values()))
        self.assertEqual(x["scored_targets"], 0)
        self.assertEqual(x["later_disclosures"], [])
        self.assertEqual(x["attempts_hash"], halt.digest(b"".join(map(halt.pack, x["events"]))))

    def test_omissions_and_extras(self):
        orig = deepcopy(self.d)
        for k in ("rows", "events", "exceptions"):
            for delta in (-1, 1):
                with self.subTest(k=k, delta=delta):
                    self.d = deepcopy(orig)
                    if delta == -1:
                        self.d[k].pop()
                    else:
                        self.d[k].append(deepcopy(self.d[k][-1]))
                    with self.assertRaises(ValueError):
                        self.rebuild()

    def test_even_rehashed_false_projections_rejected(self):
        orig = deepcopy(self.d)
        for k, v in [
            ("rule", {}),
            ("usage", dict.fromkeys(self.d["usage"], 0)),
            ("observed_effort", True),
            ("cost_usd", 0),
            ("observed_model", True),
            ("seconds", True),
            ("seconds", 1201),
            ("seconds", -0.01),
            ("receipt_digest", orig["rows"][1]["receipt_digest"]),
            ("version", "codex-cli"),
            ("status", "success"),
            ("reconnections", 1),
            ("issues", ["timeout"]),
            ("request", "a" * 64),
            ("deadline", 720),
        ]:
            with self.subTest(k=k, v=v):
                self.d = deepcopy(orig)
                r = self.d["rows"][0]
                r[k] = v
                self.d["events"][3]["digest"] = halt.digest(halt.pack(r))
                with self.assertRaises(ValueError):
                    self.rebuild()

    def test_chronology_and_error_type(self):
        orig = deepcopy(self.d)
        for group, idx, k, v in [
            ("events", 0, "utc", orig["events"][3]["utc"]),
            ("events", 1, "event", "complete"),
            ("events", 2, "utc", "2026-12-29T16:23:03"),
            ("events", 3, "name", orig["events"][1]["name"]),
            ("events", 4, "digest", "a" * 64),
            ("exceptions", 0, "events", 1),
            ("exceptions", 1, "exception_type", "TimeoutError"),
            ("exceptions", 1, "started", orig["events"][0]["utc"]),
            ("exceptions", 0, "finished", orig["events"][5]["utc"]),
        ]:
            with self.subTest(group=group, k=k):
                self.d = deepcopy(orig)
                self.d[group][idx][k] = v
                with self.assertRaises(ValueError):
                    self.rebuild()

    def test_public_record_cannot_authorize_next_wave(self):
        x = self.rebuild()
        with patch.object(halt.b, "load", return_value=x):
            self.assertEqual(halt.public(self.jobs), x)
            for k, v in [
                ("authorized", True),
                ("submitted_rules", 1),
                ("completion_seal", True),
                ("later_disclosures", ["support"]),
                ("unmeasured", 0),
            ]:
                with self.subTest(k=k):
                    before = x[k]
                    x[k] = v
                    with self.assertRaises(ValueError):
                        halt.public(self.jobs)
                    x[k] = before

    def test_cause_requires_specific_restriction(self):
        with patch.object(halt.sys, "audit", side_effect=PermissionError("different failure")):
            with self.assertRaises(ValueError):
                halt.blocked()
        with patch.object(halt.sys, "audit", return_value=None):
            with self.assertRaises(ValueError):
                halt.blocked()
