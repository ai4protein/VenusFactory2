import unittest

import metering as m
from tally import wire


def simulate(*events):
    row = {"exit":1}
    meter = m.delivery._Turn()
    for i,event in enumerate(events):
        meter.observe(wire(event),i)
    meter.finalize(row,())
    m.verify(row)
    return row


class Meter(unittest.TestCase):
    def test_failed_turn_counts(self):
        usage = dict(input_tokens=20,output_tokens=27,cached_input_tokens=3)
        out = simulate({"type":"turn.failed","usage":usage},
                       {"type":"response.failed","response":{"usage":usage,
                                                             "reasoning_effort":"ultra"}})
        self.assertEqual(out["total_tokens"],47)
        self.assertEqual(out["observed_effort"],"ultra")
        self.assertIsNone(out["actual_model"])
        self.assertIn("turn_failed",out["problems"])
        self.assertEqual(len(out["usage_events"]),2)
        out["output_tokens"] = 28
        with self.assertRaises(ValueError):
            m.verify(out)

    def test_unknown(self):
        out = simulate({"type":"turn.failed"})
        self.assertIsNone(out["observed_effort"])
        self.assertIsNone(out["total_tokens"])
        self.assertEqual(out["usage_events"],[])

    def test_bad_subsets_and_alias(self):
        bad = simulate({"type":"response.failed","model_reasoning_effort":"low",
                        "usage":dict(total_tokens=25,cached_input_tokens=10,reasoning_output_tokens=16)})
        self.assertIn("effort_mismatch",bad["problems"])
        self.assertIn("invalid_usage",bad["problems"])
        self.assertIsNone(bad["total_tokens"])
        self.assertEqual(bad["usage_events"][0]["total_tokens"],25)

    def test_conflict(self):
        x = simulate({"type":"turn.failed","usage":{"total_tokens":11}},
                     {"type":"response.failed","usage":{"total_tokens":12}})
        self.assertIsNone(x["total_tokens"])
        self.assertIn("invalid_usage",x["problems"])
        self.assertEqual([s["total_tokens"] for s in x["usage_events"]],[11,12])

    def test_combined(self):
        x = simulate({"type":"turn.failed","usage":{"prompt_tokens":11}},
                     {"type":"response.failed","usage":{"completion_tokens":12}})
        self.assertEqual(x["total_tokens"],23)
