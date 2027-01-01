from itertools import product
from unittest import TestCase

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab import forecast_trajectory as t
from agent.scientist.evidence_lab import forecast_interventions as study


def rule(rank="100a", update="20m 8w 10j", install="3", restore="1"):
    return p.Rule.parse(dict(rank=rank, probe="80u", install=install, restore=restore,
                             update=update, select="100jj 25ee"))


def example(bits=(0, 1, 0, 1)):
    cases = tuple(q.Case(500, 600+i*40, 300-i*20, 590, (0,)*8) for i in range(8))
    return t.Task(cases, bits)


class Intervention(TestCase):
    def test_projection(self):
        start = rule(update="1 100e 10jn 90l -12gm -9w 6gy 2j 5aa")
        treated = study.without_outcome_credit(start)
        self.assertEqual(treated.update.encode(), "1 5aa -12gm -9w")
        self.assertEqual(treated.export(), dict(start.export(), update=treated.update.encode()))
        self.assertEqual(study.without_outcome_credit(treated), treated)
        self.assertEqual(study.without_outcome_credit(rule(update="7je")).update.encode(), "0")
        for i in (-1000, -722, 0, 1000):
            obs = {k: i for k in p.CREDIT}
            zero = dict(obs, y=0, e=0, j=0, l=0)
            self.assertEqual(treated.credit(obs), start.credit(zero))

    def test_choice_changes_control(self):
        initial = rule(update="100w", restore="0")
        next_rule = rule(rank="100b", update="-100w", restore="20")
        schedules = initial, next_rule, None, rule("100c"), rule()
        actual, branches = study.consequences(example(), schedules)
        keep, change, absent = branches[0]
        self.assertIsNone(absent)
        self.assertEqual(keep.subsequent[0].actor, 0)
        self.assertEqual(change.subsequent[0].actor, 1)
        self.assertEqual(keep.subsequent[0].memory[0], 0)
        self.assertEqual(change.subsequent[0].memory[0], -1000)
        self.assertEqual(change.subsequent[0].choice, 2)
        self.assertEqual(change.subsequent[1].actor, 0)
        self.assertEqual(change.subsequent, actual[1:])

    def test_return_pops_one_version(self):
        cases = example()
        offers = (rule(), rule("100b"), rule("100c"), None, None)
        path, contrasts = study.consequences(cases, offers)
        self.assertEqual(path[2].positions, (2, None, 1))
        self.assertIsNone(contrasts[2][1])
        self.assertEqual(contrasts[2][0].subsequent[0].positions, (2, None, 1))
        self.assertEqual(contrasts[2][2].subsequent[0].positions, (1, None, 0))

    def test_every_factual_path_recovered(self):
        for outcomes in product((0, 1), repeat=4):
            series = (rule(install="10g"), rule("100b", restore="10m"),
                      rule("100c", install="-80g", restore="100a"), None, rule())
            task = example(outcomes)
            path, alternatives = study.consequences(task, series)
            self.assertEqual(path, t.sequence(task, series))
            for i, (step, options) in enumerate(zip(path, alternatives, strict=True)):
                self.assertEqual(options[step.choice].terminal, path[-1].predictions)
                for k, index in enumerate(step.positions):
                    if index is None:
                        self.assertIsNone(options[k])
                        continue
                    self.assertEqual(len(options[k].subsequent), 3-i)
                    if i == 3:
                        self.assertEqual(options[k].terminal, task.forecasts(series[index])[4:])

    def test_no_offers(self):
        path, branches = study.consequences(example(), (rule(), None, None, None, None))
        self.assertTrue(all(s.choice == 0 for s in path))
        for items in branches:
            self.assertEqual(items[1:], (None, None))
            self.assertEqual(items[0].terminal, path[-1].predictions)
        with self.assertRaises(ValueError):
            study.consequences(example(), (None,)*5)
