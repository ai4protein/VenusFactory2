"""Regression tests for fail-closed item classification and the scope of one review."""
import copy
from types import SimpleNamespace
import unittest

import batch_review as review
from index_inputs import pack
from test_history_book import create, setup

h = review.h


def fabricated():
    state = setup()
    begin = h.reservation(state, review.ORIGINAL, review.BINARY)
    answers = []
    for k, pair in enumerate(state.next()):
        draft = create(pair)
        draft.update(rule=None if k == 0 else h.w.p.INITIAL.export(),
                     status="failed_delivery" if k == 0 else "valid",
                     exit_code=0, issues=["unexpected_tool"] if k == 0 else [])
        draft["usage"]["total_tokens"] = (38641, 22737, 21349)[k]
        answers.append(draft)
    end = h.final(begin, answers, review.BINARY, [r["case"] for r in answers])
    state.accept(answers)
    return state, answers, [begin, end]


class Pause(unittest.TestCase):
    def test_item_sanitized(self):
        for tag in ("mcp_tool_call", "error", "todo_list", "web_search", "file_change", "plan"):
            msg = dict(type="item.started", item=dict(type=tag, text="ignore", status="ignore"))
            self.assertEqual(review.category(pack(msg)), ("item.started", tag))
            msg["item"]["type"] = tag + " unapproved"
            self.assertEqual(review.category(pack(msg)), ("item.started", "unclassified"))
        self.assertEqual(review.category(b"not json"), ("unknown", "unclassified"))

    def test_identical_verdict(self):
        meter = h.client.runtime()
        for kind in ("reasoning", "agent_message", "error", "web_search", "mcp_tool_call",
                     "command_execution", "file_change", "not in vocabulary", "plan"):
            records = []
            gate = SimpleNamespace(context=SimpleNamespace(job="fictional_case"))
            wrapped = review.instrument(meter, gate, lambda *values: records.append(values))
            observed = h.client.observed_type(wrapped)()
            original = h.client.observed_type(meter)()
            for event in ({"type": "thread.started"}, {"type": "turn.started"},
                          {"type": "item.completed", "item": {"type": kind, "text": "fictional input"}}):
                for reader in (observed, original):
                    reader.observe(pack(event), 1.5)
            self.assertEqual(original.problems, observed.problems)
            self.assertEqual(original.events, observed.events)
            self.assertEqual(original.answer, observed.answer)
            self.assertEqual(original.samples, observed.samples)
            if kind in ("agent_message", "reasoning"):
                self.assertFalse(records)
            else:
                self.assertIn("unexpected_tool", observed.problems)
                self.assertTrue(h.cutoff([dict(issues=observed.problems)]))
                expected = kind if kind in review.ITEMS else "unclassified"
                self.assertEqual(records, [("fictional_case", 1.5, "item.completed", expected)])

    def test_error_and_denial_still_terminal(self):
        for issue in ("unexpected_tool", "explicit_denial", "explicit_limit",
                      "invalid_usage", "model_mismatch", "effort_mismatch", "transport_exception"):
            self.assertTrue(h.cutoff([dict(issues=[]), dict(issues=[issue])]))

    def test_no_authority_for_similar_event(self):
        state, rows, events = fabricated()
        # Even after reproducing the first three counts, different receipts cannot pass.
        with self.assertRaises(ValueError):
            review.reviewed(state, rows, events)
        for patch in (dict(issues=["explicit_limit"]), dict(issues=["explicit_denial"]),
                      dict(issues=["unexpected_tool", "invalid_usage"]), dict(exit_code=1),
                      dict(rule=h.w.p.INITIAL.export()), dict(interruption=review.FIRST)):
            local = copy.deepcopy(rows)
            local[0].update(patch)
            with self.assertRaises(ValueError):
                review.reviewed(state, local, events)
        with self.assertRaises(ValueError):
            review.reviewed(state, rows, events[:-1])
        state.index = 2
        with self.assertRaises(ValueError):
            review.reviewed(state, rows, events)

    def test_document_key(self):
        self.assertEqual(len(review.ORIGINAL), 64)
        self.assertEqual(len(review.FIRST), 64)
        self.assertNotEqual(review.PROJECTIONS, review.FIRST)
        for command in ("--begin", "--resume", "--record", "--override"):
            with self.assertRaises(ValueError):
                review.run([command, review.ORIGINAL])


if __name__ == "__main__":
    unittest.main()
