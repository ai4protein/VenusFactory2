"""Unit and invariance tests for independent probability reviews."""
import random
from unittest import TestCase

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q


def rule(**terms):
    return p.Rule.parse(dict(dict(rank="100a", probe="0", install="1g", restore="1g",
                                  update="100e", select="1j"), **terms))


def case(base=500, rich=640, group=590, pooled=425):
    return q.Case(base, rich, group, pooled, (0,)*8)


def trial(chosen=1, result=(0,)):
    return q.Review(q.Menu((q.Track((500,), (500,)), q.Track((700,), (800,)), None), (1,)),
                    chosen, result)


class Forecasts(TestCase):
    def test_units_and_restrictions(self):
        x = case()
        self.assertEqual(tuple(x.signals()), tuple(p.FEATURE))
        self.assertEqual(q.forecast(rule(), (), x), 640)
        self.assertEqual(q.forecast(rule(rank="100b"), (), x), 590)
        self.assertEqual(q.forecast(rule(rank="100c"), (), x), 425)
        self.assertEqual(q.forecast(rule(rank="999a"), (), x), 990)
        self.assertEqual(q.forecast(rule(rank="-999a"), (), x), 10)
        self.assertEqual(q.forecast(rule(rank="50a"), (), case(500, 499)), 499)
        self.assertEqual(q.forecast(rule(rank="50a"), (), case(500, 501)), 501)

    def test_initial_and_adapted_versions(self):
        x = case()
        modifier = rule(probe="50t")
        self.assertEqual(q.forecast(modifier, (), x), 640)
        self.assertEqual(q.forecast(modifier, ((x, 1),), x), 820)
        self.assertEqual(q.forecast(modifier, ((x, 0),), x), 320)
        self.assertEqual(q.forecast(modifier, ((x, 1),), x, adapt=False), 640)
        visible = q.correction_inputs(modifier, ((x, 1), (case(200), 0)), x)
        self.assertEqual(set(visible), set(p.PROBE))
        self.assertEqual(visible["t"], -140)
        self.assertEqual(visible["x"], 360)
        self.assertEqual(visible["h"], -640)
        self.assertEqual(visible["v"], 250)
        self.assertEqual(visible["u"], -70)

    def test_causality_at_every_prefix(self):
        x = case()
        model = rule(probe="9u 3x -1h 5rt")
        for mask in range(16):
            earlier = tuple((x, (mask >> i) % 2) for i in range(4))
            path = q.project(model, earlier, (x, x))
            self.assertEqual(path.new[0], path.new[1])
            for i in range(4):
                flipped = tuple((sample, y if j < i else 1-y) for j, (sample, y) in enumerate(earlier))
                self.assertEqual(path.past[:i+1], q.project(model, flipped, (x,)).past[:i+1])

    def test_validation(self):
        x = case()
        for invalid in (True, 1.0, 9, 991):
            with self.assertRaises(ValueError):
                case(invalid)
        with self.assertRaises(ValueError):
            q.Case(500, 500, 500, 500, (0,)*7)
        with self.assertRaises(ValueError):
            q.forecast(rule(), ((x, True),), x)
        with self.assertRaises(ValueError):
            q.forecast(rule(), ((x, 1),)*5, x)
        with self.assertRaises(ValueError):
            q.project(rule(), ((x, 0),), (x,)*6)
        self.assertEqual(q.errors((640, 500), (1, 0)), (129600, 250000))


class Reviews(TestCase):
    def test_early_and_late_information(self):
        item = trial()
        view = item.menu.evidence()
        self.assertEqual(set(view[1]), set(p.VIEW)-{"m", "n"})
        self.assertEqual(view[1]["g"], 1000)
        self.assertEqual(view[1]["s"], 640)
        self.assertEqual(view[1]["b"], 250)
        self.assertEqual(view[1]["h"], 0)
        self.assertEqual(view[1]["d"], 600)
        self.assertEqual(view[1]["t"], 1000)
        self.assertEqual(view[1]["o"], 0)
        self.assertEqual(view[1]["c"], 0)
        self.assertEqual(q.decide(rule(), (), item.menu), 1)
        self.assertEqual(item.menu, trial(result=(1,)).menu)
        self.assertEqual(item.losses(), (250000, 640000, None))
        self.assertEqual(set(item.settle((0, 0))[1]), set(p.CREDIT))
        self.assertEqual(q.remember(rule(), (item,)), (-1000, 0))
        self.assertEqual(q.remember(rule(update="-100e"), (item,)), (1000, 0))

    def test_false_refusal_and_harmful_undo(self):
        self.assertEqual(q.remember(rule(), (trial(0, (1,)),)), (1000, 0))
        a = q.Track((500, 500), (500,))
        b = q.Track((700, 600), (300,))
        back = q.Track((600, 400), (800,))
        view = q.Menu((a, b, back), (1, 0))
        self.assertEqual(q.decide(rule(restore="10"), (trial(),), view), 2)
        snap = q.Review(view, 2, (0,))
        entries = snap.settle((-1000, 0))
        self.assertEqual(entries[2]["w"], 1000)
        self.assertEqual(entries[2]["e"], -1000)
        self.assertEqual(entries[1]["e"], 1000)
        self.assertEqual(entries[1]["m"], -1000)
        self.assertEqual(entries[1]["o"], entries[2]["g"])
        self.assertEqual(q.remember(rule(), (trial(), snap)), (1000, -1000))

    def test_empirical_respects_support_and_ties(self):
        data = random.Random(12433)
        for n in range(1, 5):
            for _ in range(40):
                arms = tuple(q.Track(tuple(data.randrange(10, 991) for _ in range(n)), (300,))
                             for _ in range(3))
                truth = tuple(data.randrange(2) for _ in range(n))
                mse = [sum((v-y*1000)**2 for v, y in zip(t.past, truth, strict=True)) for t in arms]
                self.assertEqual(q.Menu(arms, truth).empirical(), mse.index(min(mse)))
        t = q.Track((430,), (440,))
        m = q.Menu((t, t, t), (0,))
        self.assertEqual(m.empirical(), q.decide(rule(), (), m))
        self.assertEqual(q.decide(rule(install="1", restore="1"), (), m), 1)

    def test_no_silent_replacement(self):
        self.assertEqual(q.positions((0, 2), 4), (2, 4, 0))
        self.assertEqual(q.positions((0,), None), (0, None, None))
        m = q.Menu((q.Track((600,), (500,)), None, None), (1,))
        self.assertEqual(q.decide(rule(install="1", restore="1"), (), m), 0)
        for stack, offer in (((0, 3), 2), ((0, 2, 2), 3), ((1,), 2)):
            with self.assertRaises(ValueError):
                q.positions(stack, offer)
        with self.assertRaises(ValueError):
            q.Review(m, 1, (1,))

    def test_prevent_reordered_or_skipped_history(self):
        item = trial()
        t = q.Track((500, 500), (900,))
        with self.assertRaises(ValueError):
            q.decide(rule(), (item,), q.Menu((t, t, t), (1, 1)))
        with self.assertRaises(ValueError):
            q.decide(rule(), (), q.Menu((t, t, t), (1, 0)))
        with self.assertRaises(ValueError):
            q.remember(rule(), (item, item))
        for wrong in (q.Track((500,), (800,)), q.Track((500, 500), (800, 800))):
            with self.assertRaises(ValueError):
                q.Menu((t, wrong, None), (0, 1))
