"""Tests of stage separation, deterministic reconstruction and failure accounting."""

import json
import unittest
from copy import deepcopy

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import eval_rehearsal as fabricated
import external_flow as flow
import external_policy as policy
import external_price as tally
import external_rank as rank
import external_rehearsal as dry
import external_review as review
import external_sample as sample


class Shape(unittest.TestCase):
    def test_roster(self):
        allowed = list(p.vertices("visible"))
        denied = list(p.vertices("terminal"))
        self.assertEqual((len(allowed), len(denied)), (3168, 928))
        self.assertFalse(set(allowed).intersection(denied))
        self.assertEqual(len(set(allowed + denied)), 4096)
        for j in p.TARGETS:
            self.assertEqual([q for unit, s, q in allowed if unit == j and s == 1], list(range(4)))
            self.assertEqual([q for unit, s, q in denied if unit == j and s == 1], list(range(4, 8)))
        self.assertEqual(p.COLUMNS[1], (0, 1, 2, 3, 5, 6, 7, 8))

    def test_sensitive_files(self):
        for stage in (p.ACTIONS, p.COLD, p.CHECKED):
            permitted = set(flow.inputs_for(stage))
            self.assertFalse(any(name in permitted for name in sample.ENVELOPES.values()))
            self.assertFalse(permitted.intersection((*p.shards("visible"), *p.shards("terminal"))))
            self.assertNotIn(p.allocation.PANEL, permitted)
            self.assertNotIn(sample.KEYS, permitted)
            self.assertIn(p.PACKET, permitted)
        self.assertTrue(set(p.POLICY).isdisjoint(flow.inputs_for(p.COLD)))
        self.assertTrue(set(p.POLICY).issubset(flow.inputs_for(p.CHECKED)))
        self.assertNotIn(p.FINAL, flow.inputs_for(p.RELEASE))

    def test_malformed_command(self):
        for args in ([], ["--terminal"], ["--check", "no"], ["--no-such-stage", "b" * 64]):
            with self.assertRaises(ValueError):
                flow.run(args)

    def test_replay_cannot_write_initial_decisions(self):
        with self.assertRaises(ValueError):
            flow.decisions(p.ACTIONS, "d" * 64, audit_only=True)

    def test_only_prior_receipts(self):
        for stage in (p.ACTIONS, p.COLD, p.CHECKED):
            accepted = set(flow.inputs_for(stage))
            self.assertTrue(accepted.isdisjoint((*p.OUTPUT, *flow.STAGES[flow.STAGES.index(stage) :])))
            self.assertTrue(set(flow.STAGES[: flow.STAGES.index(stage)]).issubset(accepted))

    def test_no_duplicate_tags(self):
        truth = [[("fit", "reserved")[k % 2], k % 2] for k in p.ORDERS]
        fake = [[{"v": 2 * j + b} for j in p.TARGETS] for b in range(8)]
        summary = tally.sensitivity(fake, truth)
        self.assertEqual(summary["represented"]["n"], 116)
        self.assertEqual(summary["outside_fit_and_writing"]["n"], 116)
        self.assertIsNone(summary["outside_and_strict"]["effects"])
        truth[-1][0] = "invented"
        with self.assertRaises(ValueError):
            tally.strata(truth)

    def test_no_simulated_fifth_turn(self):
        data, _ = fabricated.draw(4)
        actual = data[p.inputs.study.FIRST]
        writers, plans = policy.histories(actual)
        self.assertEqual(len(writers), 24)
        self.assertTrue(all(len(plans[k]) == len(writers[k].offers) == 4 for k in writers))
        for group in (actual[:-1], actual + [actual[0]], actual[::-1]):
            with self.assertRaises(ValueError):
                policy.histories(group)

    def test_stale_offer(self):
        data, _ = fabricated.draw(4)
        current = data[p.inputs.study.FIRST]
        current[-1]["draft"] = {}
        with self.assertRaises(ValueError):
            policy.histories(current)

    def test_program_failure(self):
        data, _ = fabricated.draw(4)
        current = data[p.inputs.study.FIRST]
        item = next(x for x in current if x["proposal"] is None)
        item["status"] = "valid"
        with self.assertRaises(ValueError):
            policy.histories(current)


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        method, blocks, beta = dry.synthetic()
        cls.method = method
        cls.blocks = blocks
        cls.beta = beta
        cls.mask = {
            "method": method,
            "counts": dict(p.COUNT),
            "commitments": {k: [sample.tag(method, v) for v in rows] for k, rows in blocks.items()},
        }

    def test_double_calculation(self):
        packet = rank.packet(self.method, self.blocks["visible"], self.beta)
        restored = policy.inspect_packet(packet, self.method)
        self.assertEqual(restored.targets, p.TARGETS)
        self.assertIsNone(restored.extra)
        self.assertEqual(len(rank.truth(self.blocks["terminal"], self.beta)), 232)

    def test_unexpected_observation(self):
        packet = rank.packet(self.method, self.blocks["visible"], self.beta)
        packet["observations"][-1][1].append(packet["observations"][-1][1][0])
        with self.assertRaises(ValueError):
            policy.inspect_packet(packet, self.method)

    def test_strict_envelope(self):
        for phase in p.PHASES:
            values = self.blocks[phase]
            for bad in (values[:-1], values + [values[0]], values[::-1]):
                with self.assertRaises(ValueError):
                    sample.authorized(self.method, phase, self.mask, bad)
        with self.assertRaises(ValueError):
            sample.authorized("5" * 64, "visible", self.mask, self.blocks["visible"])

    def test_unaltered_binding(self):
        for phase in p.PHASES:
            row = self.blocks[phase][-1]
            self.assertEqual(sample.tag(self.method, row), review.binding(self.method, row))
            changed = deepcopy(row)
            changed[-1] = "f" * 64
            self.assertNotEqual(sample.tag(self.method, changed), review.binding(self.method, row))
            changed = deepcopy(row)
            changed[4] = (changed[4] + 2) % 12
            with self.assertRaises(ValueError):
                sample.authorized(self.method, phase, self.mask, self.blocks[phase][:-1] + [changed])

    def test_reused_nonce_across_releases(self):
        blocked = list(self.blocks["terminal"][0])
        blocked[-1] = self.blocks["visible"][0][-1]
        update = deepcopy(self.mask)
        update["commitments"]["terminal"][0] = sample.tag(self.method, blocked)
        occupied = sample.authorized(self.method, "visible", update, self.blocks["visible"])
        with self.assertRaises(ValueError):
            sample.authorized(self.method, "terminal", update, [blocked] + self.blocks["terminal"][1:], occupied)

    def test_feature_corruption(self):
        entry = json.loads(p.pack(self.blocks["terminal"][0]))
        entry[3][3][2] = 10**7
        with self.assertRaises(ValueError):
            sample.authorized(self.method, "terminal", self.mask, [entry] + self.blocks["terminal"][1:])

    def test_incomplete_truth(self):
        with self.assertRaises(ValueError):
            rank.truth(self.blocks["terminal"][:-1], self.beta)

    def test_heavy_files(self):
        for phase, entries in self.blocks.items():
            chunks = [sample.slice_rows(entries, i) for i in range(8)]
            self.assertTrue(all(chunks))
            self.assertEqual(sum(chunks, []), entries)
            for path, group in zip(p.shards(phase), chunks, strict=True):
                self.assertTrue(p.archive.payload(path.name, group))


if __name__ == "__main__":
    unittest.main()
