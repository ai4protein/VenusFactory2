"""Reject malformed delivery claims even for otherwise valid numerical rows."""
import unittest

import public_replay as replay


class Delivery(unittest.TestCase):
    def setUp(self):
        self.link = dict(started="2026-01-01T00:00:00+00:00", finished="2026-01-01T00:01:00+00:00",
                         prompt_digest="2"*64, answer_digest="3"*64)
        self.formula = replay.p.wire(replay.ac.parse(replay.ac.SIGNED))
        self.usage = dict(input_tokens=3, output_tokens=4, total_tokens=7,
                          cached_input_tokens=2, reasoning_output_tokens=4, error=None,
                          seconds=60, https_retry=True, reconnections=4, cost_usd=None,
                          version="codex-cli 0.180.0-alpha.5.1", exit=0, actual_model=None,
                          exception_type=None)

    def test_delivery(self):
        self.assertEqual(replay.record(self.link, self.formula, self.usage)["formula"], self.formula)
        for patch in (dict(total_tokens=8), dict(reasoning_output_tokens=5),
                      dict(exit=None), dict(error="timeout"), dict(raw="extra"),
                      dict(actual_model="unverified"), dict(cost_usd=0.)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                replay.record(self.link, self.formula, dict(self.usage, **patch))

    def test_links(self):
        for patch in (dict(prompt="extra"), dict(prompt_digest="x"*64),
                      dict(answer_digest=None), dict(started="2026-01-01")):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                replay.record(dict(self.link, **patch), self.formula, self.usage)
        with self.assertRaises(ValueError):
            replay.record(self.link, self.formula+" ", self.usage)

    def test_timeout(self):
        usage = dict(self.usage, error="timeout", exit=None, **dict.fromkeys(replay.ci.TOKENS))
        link = dict(self.link, answer_digest=None)
        self.assertIsNone(replay.record(link, None, usage)["formula"])
        with self.assertRaises(ValueError):
            replay.record(self.link, None, usage)
        with self.assertRaises(ValueError):
            replay.record(link, None, dict(usage, total_tokens=0))
