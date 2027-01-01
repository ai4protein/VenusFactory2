import json
from unittest import TestCase

import access_writer as w
from availability import HERE, read
from test_forecasts import data


def exercise(seed=21):
    panels = data(seed, groups=32)
    trained = w.trials.f.fit(panels)
    initial = w.calibration(panels, trained)
    examples = tuple(w.Episode.make(trained, panel, i) for i, panel in enumerate(data(seed+1, groups=16)))
    return read(HERE / "writer.md").decode("ascii"), initial, examples


class Revisions(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opening, cls.training, cls.examples = exercise()
        cls.retain = w.p.Rule.parse(dict(w.REFERENCE.export(), install="-1", restore="-1"))
        cls.accept = w.p.Rule.parse(dict(w.REFERENCE.export(), install="1", restore="0"))

    def test_order_and_sizes(self):
        rows = [case for g in range(1, 6) for group in w.schedule(g) for case in group]
        self.assertEqual(len(rows), 156)
        self.assertEqual(len(set(rows)), len(rows))
        for g in range(2, 6):
            seq = w.sequence(g)
            self.assertEqual(len(seq), 12)
            for slot in range(3):
                self.assertEqual(w.Counter(group[slot][1] for group in seq), {a: 4 for a in w.ARMS})
            for group in seq:
                self.assertEqual(set(v[1] for v in group), set(w.ARMS))
                self.assertEqual(len(set(v[0] for v in group)), 1)

    def test_invalid_and_missing(self):
        self.assertEqual(w.current((None,)), w.REFERENCE)
        self.assertEqual(w.current((self.retain, None)), self.retain)
        trial = (self.retain, None, self.accept)
        self.assertEqual(w.proposals(trial, training=True), (w.REFERENCE, self.retain, None, self.accept, None))
        self.assertEqual(w.proposals(trial, training=False), (self.retain, None, self.accept, None, None))
        self.assertEqual(w.proposals((None,), training=False), (w.REFERENCE, None, None, None, None))

    def test_paired_decisions_before_remapping(self):
        history = (self.retain, self.accept, None, self.accept)
        outputs = []
        for key in w.ARMS:
            text, report = w.message(self.opening, self.training, self.examples, 0, key, history)
            self.assertTrue(text.isascii() and len(text) < 24_000)
            sample = json.loads(text[len(self.opening):])
            self.assertEqual(sample["generation"], 5)
            self.assertEqual(sample["proposals"][2], None)
            outputs.append((sample, report))
        self.assertEqual(len({r["path"] for _, r in outputs}), 1)
        self.assertEqual(len({r["report"] for _, r in outputs}), 3)
        self.assertIsNone(outputs[-1][0]["report"])
        for obj, link in outputs[:2]:
            report = obj["report"]
            self.assertEqual(report["positives"], sum(sum(e.truth[4:]) for e in self.examples))
            self.assertEqual(len({x[0] for x in link["locations"]}), w.EXAMPLES)
            self.assertEqual(len(report["examples"]), w.EXAMPLES)
            for path in ("common", "own"):
                self.assertEqual(sum(report[path]["counts"][:3]), 64)
                self.assertEqual(len(report[path]["moments"][0]), len(w.p.VIEW))

    def test_masking_does_not_reveal_outcomes(self):
        edits = (self.retain,)
        accepted = w.message(self.opening, self.training, self.examples, 0, "withheld", edits)[0]
        alt = exercise(44)[-1]
        changed = w.message(self.opening, self.training, alt, 0, "withheld", edits)[0]
        self.assertEqual(accepted, changed)
        common = w.message(self.opening, self.training, (), 0, "shared", ())[0]
        self.assertEqual(common, w.message(self.opening, self.training, (), 2, "shared", ())[0])
        with self.assertRaises(ValueError):
            w.message(self.opening, self.training, self.examples, 2, "shared", ())

    def test_shift_is_a_derangement(self):
        for block in range(12):
            for generation in range(2, 6):
                for n in (8, 16, 19, 48, 101):
                    pos = w.permutation(n, generation, block)
                    self.assertEqual(set(pos), set(range(n)))
                    self.assertTrue(all(k != i for i, k in enumerate(pos)))
                    self.assertEqual(len({(k-i) % n for i, k in enumerate(pos)}), 1)

    def test_errors_and_losses(self):
        edits = (self.retain,)
        runs = [w.act(ep.task, ep.menus, edits) for ep in self.examples]
        costs = []
        for ep, call in zip(self.examples, runs, strict=True):
            costs.append(sum((y*1000-r)**2 for y, r in zip(ep.truth[4:], call.adaptive, strict=True)))
        report, _ = w.grade_program(self.retain, self.examples, runs, list(range(16)))
        self.assertEqual(report["losses"][6], (sum(costs)+32)//64)
        self.assertEqual(report["common"]["counts"][0], 64)
        self.assertEqual(report["common"]["counts"][1:3], [0, 0])
