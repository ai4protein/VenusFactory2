"""Protocol tests with synthetic matrices and fabricated submissions, no client calls."""
from collections import Counter
import json
import unittest

import proposal_book as book
import teaching as t
from test_reference_walk import path, questions, revised

p = t.p


def answers(targets, rule):
    return [dict(case=job.key, request=t.digest(text.encode()),
                 rule=rule.export() if rule is not None else None,
                 status="valid" if rule is not None else "invalid_expression")
            for job, text in targets]


class Timeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = t.d.Reference(questions(15, 4))
        cls.waves = [t.Wave(cls.ref, questions(280+i, 6), i) for i in range(1, 5)]

    def test_assignment_counts(self):
        timeline = list(book.batches())
        self.assertEqual(len(timeline), 52)
        self.assertEqual(len(set(j.key for batch in timeline for j in batch)), 156)
        self.assertTrue(all(len(batch) == 3 for batch in timeline))
        for generation in range(2, 6):
            live = [batch for batch in timeline if batch[0].generation == generation]
            self.assertEqual(set(z[0].block for z in live), set(range(12)))
            for batch in live:
                self.assertEqual({j.arm for j in batch}, set(book.ARMS))
                self.assertEqual(len({j.block for j in batch}), 1)
            for position in range(3):
                self.assertEqual(set(Counter(row[position].arm for row in live).values()), {4})

    def test_rotate_target_only(self):
        for k in (1, 4):
            review = [self.waves[k-1].report(a, path()[:k]) for a in t.ARMS]
            left, rotating, blank = review
            self.assertEqual(left.audit["paths"], rotating.audit["paths"])
            self.assertEqual(blank.audit, left.audit)
            self.assertEqual(blank.packet, {})
            self.assertEqual(left.packet["draft"], rotating.packet["draft"])
            self.assertNotEqual(left.packet["judge"]["examples"], rotating.packet["judge"]["examples"])
            self.assertEqual(sum(left.packet["judge"]["counts"][:3]), 30)
            self.assertEqual(sum(left.packet["native"]["counts"][:3]), 6)
            self.assertTrue(all(len(row) == 18 for row in left.packet["judge"]["examples"]))

    def test_failed_draft_is_charged(self):
        x = book.Book(self.ref, self.waves)
        for batch in range(4):
            entries = x.next()
            self.assertTrue(all(j.generation == 1 for j, _ in entries))
            x.advance(answers(entries, None))
        for job, text in x.next():
            ctx = json.loads(text.splitlines()[-1])
            self.assertEqual(ctx["revision"], 2)
            self.assertEqual(ctx["drafts"], [None])
            self.assertEqual(len(ctx["reports"]), 1)
            self.assertEqual(ctx["reports"] == [{}], job.arm == "withheld")
        entries = x.next()
        result = answers(entries, p.INITIAL)
        result[-1]["request"] = "a"*64
        with self.assertRaises(ValueError):
            x.advance(result)
        self.assertEqual(x.index, 4)
        result = answers(entries, p.INITIAL)
        result.reverse()
        with self.assertRaises(ValueError):
            x.advance(result)
        self.assertEqual(x.index, 4)

    def test_feedback_selection(self):
        s = [revised(select="100j")]
        a = self.waves[0].report("matched", s)
        b = self.waves[0].report("matched", [revised(select="-100j")])
        self.assertEqual(a.audit["paths"], b.audit["paths"])
        self.assertNotEqual(a.packet["judge"]["examples"], b.packet["judge"]["examples"])
        score = [r[-2] for r in a.packet["judge"]["examples"]]
        self.assertEqual(score, sorted(score, reverse=True))
        self.assertEqual(len(score), 4)

    def test_bounds(self):
        with self.assertRaises(ValueError):
            book.Job(1, "matched", 1)
        with self.assertRaises(ValueError):
            book.Job(1, "shared", 2)
        with self.assertRaises(ValueError):
            book.make(book.Job(1, "withheld", 2), {}, [None], [dict(wave=1)])
        with self.assertRaises(ValueError):
            book.make(book.Job(1, "matched", 2), {}, [None], [dict(wave=2)])
        with self.assertRaises(ValueError):
            book.make(book.Job(1, "shared", 1), {"data": "0"*24000}, [], [])


if __name__ == "__main__":
    unittest.main()
