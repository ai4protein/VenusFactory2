"""Full simulated request ledger. No assessment inputs or model client are imported."""
from collections import Counter
from itertools import combinations, combinations_with_replacement
import json
import unittest

import round_schedule as e
from test_full_wave import synthetic
from test_select_evidence import historical


def longest():
    rule = {}
    for name, letters in e.t.p.NAMES.items():
        parts = list(combinations_with_replacement(sorted(letters), 2))[-16:]
        rule[name] = " ".join("-999" + x + y for x, y in parts)
    return e.t.p.Rule.parse(rule)


def teaching(seed=1275):
    vectors, flags, groups = synthetic(seed)
    material = e.wave.lessons(groups, vectors, flags)
    copy = e.replay.History(vectors, flags)
    base, controls, menu = e.t.baseline(material)
    first = e.wave.LargeWave(e.t.fit_articles(material["fit"]), material["first"])
    banks, counts = e.wave.first_wave(menu, first)
    policies = e.cases.selectors(historical()[0])
    choices, reports = e.cases.compare(banks, policies)
    context = e.Material({"controls": base}, reports, copy, (material, menu, policies, choices))
    return context, controls, groups


def simulate(source):
    schedule = e.Assignments(source)
    outcomes, longest_rule = [], longest()
    for k, batch in enumerate(schedule.jobs):
        jobs = schedule.next()
        e.need(schedule.next() == jobs and tuple(x for x, _ in jobs) == batch)
        slots = []
        for j, (task, text) in enumerate(jobs):
            variant = (k + j) % 7
            missing = variant in (0, 1)
            submitted = None if missing else (longest_rule if variant == 6 else source.programs[variant - 2])
            status = ("failed_delivery" if variant == 0 else "invalid_expression") if missing else "valid"
            slots.append(dict(case=task.key, request=e.sha(text.encode()), status=status,
                              rule=submitted.export() if submitted else None))
        schedule.accept(slots)
        outcomes.extend(slots)
    return schedule, outcomes


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = teaching()[0]

    def test_counterbalance(self):
        batches = list(e.batches())
        self.assertEqual(len(batches), 72)
        self.assertEqual(len({v.key for b in batches for v in b}), 216)
        for edit in (1, 2):
            subset = batches[36 * (edit - 1):36 * edit]
            for arm in e.POLICIES:
                locate = [(k % 3, j, v.block) for k, b in enumerate(subset) for j, v in enumerate(b) if v.arm == arm]
                self.assertEqual({w for _, _, w in locate}, set(range(12)))
                self.assertEqual(Counter(b for b, _, _ in locate), {0: 4, 1: 4, 2: 4})
                self.assertEqual(Counter(j for _, j, _ in locate), {0: 4, 1: 4, 2: 4})
            for left, right in combinations(e.POLICIES, 2):
                both = sum({left, right}.issubset({t.arm for t in b}) for b in subset)
                self.assertEqual(both, 3)
                positions = {(t.arm, t.block): idx for batch in subset for idx, t in enumerate(batch)}
                self.assertEqual(sum(positions[left, i] == positions[right, i] for i in range(12)), 3)
            for b in subset:
                self.assertEqual({t.edit for t in b}, {edit})
                self.assertEqual(len({t.block for t in b}), 1)

    def test_all(self):
        schedule, written = simulate(self.source)
        self.assertEqual(len(written), 216)
        self.assertEqual({r["status"] for r in written}, {"valid", "failed_delivery", "invalid_expression"})
        self.assertEqual(len(schedule.shared), 12)
        self.assertEqual(len(schedule.release()["assignments"]), 108)
        self.assertLess(max(map(len, schedule.messages.values())), e.LIMIT)
        for batch in schedule.jobs:
            for job in batch:
                body = json.loads(schedule.messages[job.key].splitlines()[-1])
                self.assertEqual(len(body["examples"]), 6)
                self.assertTrue(job.key.startswith("rev27-"))
                self.assertIn("384-pair", schedule.messages[job.key])
                self.assertNotIn("publisher keywords", schedule.messages[job.key])
                receipt = schedule.examples[job.key]
                self.assertEqual(len(receipt["locations"]), 6)
                self.assertEqual(sum(receipt["counts"].values()), 6)
                self.assertEqual(receipt["counts"], e.selection.describe(body["examples"]))
                self.assertEqual(len(body["priors"]), 6)
                self.assertNotIn(job.key, schedule.messages[job.key])
                self.assertNotIn("block", body)
                self.assertEqual(body["edit"], job.edit)
                if job.edit == 2:
                    a = schedule.proposals[job.block, job.arm, 1]
                    self.assertEqual(body["offers"][1], a.rank.encode() if a else None)
                    self.assertEqual(body["current"], (a or e.t.p.INITIAL).export())
        with self.assertRaises(ValueError):
            schedule.next()

    def test_partial(self):
        plan = e.Assignments(self.source)
        rows = [dict(case=v.key, request=e.sha(q.encode()), rule=None, status="failed_delivery")
                for v, q in plan.next()]
        for bad in (rows[:2], rows[::-1], [*rows[:2], dict(rows[2], request="xxx")]):
            with self.assertRaises(ValueError):
                plan.accept(bad)
            self.assertEqual(plan.index, 0)
            self.assertEqual(plan.proposals, {})
        with self.assertRaises(ValueError):
            plan.release()
        plan.accept(rows)
        with self.assertRaises(ValueError):
            plan.accept(rows)
        self.assertEqual(plan.index, 1)

    def test_boundary(self):
        body, _ = self.source.appendix(e.Task(0, "shared", 2), (longest(),))
        invalid = [dict(body, id=100), dict(body, examples=["text"]), dict(body, fixed={"other": 99}),
                   dict(body, current=dict(body["current"], select="unexpected"))]
        for item in invalid:
            with self.assertRaises(ValueError):
                e.prompt(item, self.source.opening)
        with self.assertRaises(ValueError):
            e.prompt(body, "B" * e.LIMIT)
        with self.assertRaises(ValueError):
            self.source.appendix(e.Task(1, "regret", 1), (None,))
        with self.assertRaises(ValueError):
            self.source.appendix(e.Task(1, "regret", 2))


if __name__ == "__main__":
    unittest.main()
