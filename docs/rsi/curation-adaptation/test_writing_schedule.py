"""Fictitious ranking offers, including missing, duplicate and maximal programs."""
from collections import Counter
from itertools import combinations_with_replacement, islice
import json
from random import Random
import unittest
from unittest.mock import patch

from shortlists import Document, Marked, Ridge
from wave_summary import Example, unavailable
import writing_schedule as w

p = w.p


def wide():
    return p.Rule.parse({k: " ".join("-999" + a + b for a, b in islice(combinations_with_replacement(
        sorted(chars), 2), 16)) for k, chars in p.NAMES.items()})


def data():
    gen = Random(1125)

    def make():
        rows = tuple(tuple(gen.choice((0, 250, 500, 750, 1000)) for _ in range(12)) for _ in range(80))
        return Marked(Document(rows), gen.getrandbits(80))

    return tuple(make() for _ in range(30)), tuple(
        tuple(Example(make(), make()) for _ in range(15)) for _ in range(4))


def setup():
    controls = (Ridge(False, (0,) * 13), Ridge(True, (0,) * 91))
    return w.Schedule(*data(), controls)


def make_job(job, text):
    choices = (p.INITIAL, wide(), None, p.Rule.parse(dict(p.START, rank="1a", probe="1")),
               p.Rule.parse(dict(p.START, rank="-1a", install="-1", restore="3", probe="1r")))
    arm = 0 if job.arm == "shared" else w.ARMS.index(job.arm)
    chosen = choices[(job.generation + arm + job.block) % len(choices)]
    status = "valid" if chosen else ("failed_delivery" if job.block % 2 else "invalid_expression")
    return dict(case=job.key, request=w.sha(text.encode()), status=status,
                rule=chosen.export() if chosen else None)


def exercise(test):
    plan = setup()
    seen, length = Counter(), []
    calls, reports = [], []
    for i in range(52):
        group = plan.next()
        test.assertEqual(group, plan.next())
        test.assertEqual(plan.index, i)
        for job, text in group:
            data = json.loads(text.splitlines()[-1])
            test.assertNotIn("arm", data)
            test.assertEqual(data["block"], job.block)
            test.assertEqual(data["revision"], job.generation)
            test.assertEqual(len(data["reports"]), job.generation - 1)
            test.assertEqual(len(data["drafts"]), job.generation - 1)
            for j, report in enumerate(data["reports"]):
                if job.arm == "withheld":
                    test.assertEqual(report, unavailable())
                else:
                    test.assertEqual(len(report["paths"]), 6)
                    test.assertTrue(all(len(x) == j + 1 for x in report["paths"]))
                    test.assertEqual(len(report["offers"]), j + 2)
                    test.assertEqual(sum(report["ranking"][1][:3]), (j + 1) * 15)
                    test.assertEqual(sum(report["authority"][0][:3]), j * 15)
                reports.append(w.sha(w.pack(report)))
            length.append(len(text))
        batch = [make_job(*v) for v in group]
        seen.update(v["status"] for v in batch)
        plan.accept(batch)
        calls.extend(batch)
    test.assertEqual(set(seen), {"valid", "invalid_expression", "failed_delivery"})
    test.assertEqual(len(set(v["case"] for v in calls)), 156)
    test.assertEqual(len(set(v["request"] for v in calls)), 156)
    test.assertLess(max(length), w.LIMIT)
    result = plan.result()
    test.assertEqual(len(result["series"]), 36)
    for i in range(12):
        variants = [row["offers"] for row in result["series"] if row["block"] == i]
        test.assertEqual(variants[0][0], variants[1][0])
        test.assertEqual(variants[1][0], variants[2][0])
    with test.assertRaises(ValueError):
        plan.next()
    return dict(maximum=max(length), counts=seen, response=w.sha(w.pack(calls)),
                result=w.sha(w.pack(result)), feedback=w.sha(w.pack(reports)))


class Writing(unittest.TestCase):
    def test_order(self):
        batches = tuple(w.batches())
        self.assertEqual([j.block for batch in batches[:4] for j in batch], list(range(12)))
        self.assertEqual([batches[t][0].block for t in (4, 16, 28, 40)], [0, 5, 10, 3])
        for n, row in enumerate(batches[4:]):
            self.assertEqual([x.generation for x in row], [2 + n // 12] * 3)
            self.assertEqual({x.arm for x in row}, set(w.ARMS))
            self.assertEqual(len(set(x.block for x in row)), 1)
        self.assertEqual(Counter(z.arm for row in batches[4:] for z in row[:1]),
                         dict.fromkeys(w.ARMS, 16))
        for bad in ((0, "matched", 1), (1, "shared", 2), (12, "shared", 1), (True, "shared", 1)):
            with self.assertRaises(ValueError):
                w.Job(*bad)

    def test_not_advance_on_fault(self):
        plan = setup()
        answers = [make_job(*pair) for pair in plan.next()]
        for wrong in (answers[1], dict(answers[-1], request="wrong"), dict(answers[-1], status="pass"),
                      dict(answers[-1], status="valid", rule=None)):
            with self.assertRaises(ValueError):
                plan.accept([*answers[:2], wrong])
            self.assertEqual(plan.audit, {})
            self.assertEqual(plan.index, 0)
        with self.assertRaises(ValueError):
            plan.result()
        plan.accept(answers)
        with self.assertRaises(ValueError):
            plan.accept(answers)

    def test_delay_and_no_feedback(self):
        plan = setup()
        with patch.object(w, "report", wraps=w.report) as measure:
            plan.accept([make_job(*v) for v in plan.next()])
            self.assertEqual(measure.call_count, 6)
            self.assertIs(measure.call_args_list[0].args[-1], plan.waves[0])
            self.assertIs(measure.call_args_list[1].args[-1], plan.displaced[0])
            self.assertEqual(plan.notes[0, "withheld"], [unavailable()])
        with self.assertRaises(ValueError):
            w.prompt(w.Job(0, "withheld", 2), {}, [None], plan.notes[0, "matched"])

    def test_size_bound(self):
        # Use the signed 5-digit representation in every cell, including unsigned ones.
        # All valid report arrays and fitting entries are no longer than these.
        def vec(n):
            return [-1000] * n
        fit = dict(counts=vec(2), mean=[vec(12)] * 2, single=[vec(12)] * 2, reference=vec(3))
        drafts = [wide()] * 4
        self.assertTrue(all(len(v) == 111 for v in wide().export().values()))
        reports = [dict(offers=vec(j + 2), paths=[vec(4)] * 6, ranking=[vec(9)] * 2,
                        authority=[vec(9)] * 2, changes=vec(4), examples=[[-1000, -1000, vec(22)]] * 6,
                        transfers=[[-1000, [vec(11), vec(11)], vec(3), vec(3)]] * 4)
                   for j in range(4)]
        letter = w.prompt(w.Job(11, "matched", 5), fit, drafts, reports)
        self.assertLess(len(letter), w.LIMIT)
        with self.assertRaises(ValueError):
            w.prompt(w.Job(11, "matched", 5), {"large": "x" * w.LIMIT}, drafts, reports)

    def test_exercise(self):
        result = exercise(self)
        self.assertEqual(sum(result["counts"].values()), 156)
        print("synthetic", w.pack(result).decode().strip())


if __name__ == "__main__":
    unittest.main()
