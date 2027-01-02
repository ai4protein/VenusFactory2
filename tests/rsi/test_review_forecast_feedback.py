"""Matched feedback for the offline reviewer, using invented probabilities only."""
from dataclasses import replace
from random import Random
from unittest import TestCase

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import dated_review as d
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab.forecast_feedback import Draft, Replay, replay, summarize


def common():
    values = (600, 100, 300, 200, 400)
    out = []
    ids = ((0, 1, None), (1, 2, 0), (1, 3, 0), (1, 4, 0))
    for t, options in enumerate(ids, 1):
        tracks = tuple(None if k is None else q.Track((values[k],)*t, (values[k],)) for k in options)
        menu = q.Menu(tracks, (0,)*t)
        out.append((options, menu, menu.empirical()))
    return tuple(out)


class Matched(TestCase):
    def test_replay_uses_same_final_menu_and_no_fifth_result(self):
        case = q.Case(500, 600, 450, 550, (0,)*8)
        task = d.Trial(((case, 0),)*4, case)
        keep = p.Rule.parse(dict(rank="100a", probe="0", install="-1", restore="-1",
                                 update="100e", select="100jj"))
        use = p.Rule.parse(dict(keep.export(), install="1", restore="2", probe="100u"))
        data = replay(task, common(), (keep, use, keep))
        self.assertEqual(data.options, (100, 400, 600))
        self.assertEqual(data.drafts[0], Draft(600, 600, 0, 0))
        self.assertEqual(data.drafts[1], Draft(600, 200, 2, 2))
        self.assertEqual(data.drafts[0], data.drafts[2])
        self.assertRaises(ValueError, replay, replace(task, observations=((case, 1),)*4),
                          common(), (keep,))
        self.assertRaises(ValueError, replay, task, common(), (None,))
        saved = data.export()
        z = summarize((data,), (0,))
        o = summarize((data,), (1,))
        self.assertEqual(z["scores"][1], [360000, 40000, 320000, 480000, 160000, 360000, 360000, 350000])
        self.assertEqual(o["scores"][1][2], -480000)
        self.assertEqual(data.export(), saved)
        self.assertEqual(z["first"]["errors"], [[0, 0, 0]]*4)

    def test_missed_and_harmful_events_have_opposite_signs(self):
        keep, put, back = (Draft(500, 500, j, 0) for j in range(3))
        a = Replay((200, 100, 800), (keep, back))
        b = Replay((200, 100, 800), (put, keep))
        result = summarize((a, b), (0, 1))
        self.assertEqual(result["first"], result["previous"])
        summary = result["first"]
        self.assertEqual(summary["errors"], [[1, 0, 85000], [1, 0, 15000],
                                             [0, 1, -300000], [0, 1, -300000]])
        self.assertEqual(summary["moves"][2], [1, -300000])
        self.assertEqual(summary["moves"][3], [1, 85000])
        self.assertEqual(sum(x for k, x in summary["moves"]), -215000)

    def test_different_targets_same_count_and_no_double_credit(self):
        keep, put = (Draft(500, 500, j, 0) for j in range(2))
        a = Replay((55, 45, None), (keep, put))
        b = replace(a, drafts=(put, keep))
        report = summarize((a, b), (0, 0))
        self.assertEqual(report["previous"]["errors"][1], [1, 1, 0])
        self.assertEqual(report["scores"][0], report["scores"][1])
        below = replace(a, options=(54, 44, None))
        result = summarize((below,), (0,))
        self.assertEqual(result["previous"]["errors"][1], [0, 0, 0])
        self.assertEqual(result["previous"]["moves"][1], [1, 980])

    def test_reject_invalid_choices_bools_and_ragged_reviews(self):
        draft = Draft(10, 990, 1, 0)
        row = Replay((140, 210, None), (draft,))
        for bad in (True, -1, 3):
            self.assertRaises(ValueError, replace, draft, choose=bad)
        self.assertRaises(ValueError, replace, draft, cold=9)
        self.assertRaises(ValueError, replace, draft, adapted=991)
        self.assertRaises(ValueError, replace, row, drafts=(replace(draft, without_credit=2),))
        self.assertRaises(ValueError, replace, row, options=(500, None, 200))
        self.assertRaises(ValueError, replace, row, drafts=())
        self.assertRaises(ValueError, summarize, (row, replace(row, drafts=(draft, draft))), (0, 0))
        for labels in ((), (0, 1), (True,), (-1,), (2,), [1]):
            self.assertRaises(ValueError, summarize, (row,), labels)

    def test_distinct_credit_and_reset_advice(self):
        case = q.Case(500, 600, 450, 550, (0,)*8)
        task = d.Trial(((case, 0),)*4, case)
        memory = p.Rule.parse(dict(rank="100a", probe="0", install="1m", restore="-1",
                                   update="100", select="100jj"))
        data = replay(task, common(), (memory,))
        self.assertEqual(data.drafts[0], Draft(600, 600, 1, 0))
        self.assertEqual(summarize((data,), (0,))["scores"][0][5:7], [160000, 10000])

    def test_integer_identities_on_invented_examples(self):
        rng = Random(123)
        number = lambda: rng.randrange(10, 991)
        for _ in range(150):
            options = (number(), number(), number())
            drafts = tuple(Draft(number(), number(), rng.randrange(3), rng.randrange(3)) for _ in range(4))
            event = rng.randrange(2)
            result = summarize((Replay(options, drafts),), (event,))
            for row in result["scores"]:
                self.assertEqual(row[0]-row[1], row[2])
                self.assertEqual(row[2], row[3]-row[4])
            for key, index in (("first", 0), ("previous", 2)):
                old, new = result["scores"][index], result["scores"][-1]
                self.assertEqual(old[5]-new[5], sum(g for n, g in result[key]["moves"]))
                self.assertEqual(old[7]-new[7], old[5]-new[5])
