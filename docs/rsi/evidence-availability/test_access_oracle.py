"""The replay code accepts numerical records only, including absent proposals."""
from copy import deepcopy
from dataclasses import replace
from random import Random
from unittest import TestCase

import access_oracle as peer
import access_writer as w
import verify_access_writer as review
from test_access_writer import exercise
from test_forecasts import data


def draft(rng):
    def draw(field):
        letters = peer.SYMBOLS[field]
        factors = set(letters) | {k+j for k in letters for j in letters if k <= j}
        if field != "rank":
            factors.add("")
        choices = rng.sample(sorted(factors), rng.randint(1, 16))
        return " ".join(str(rng.randint(-180, 180) or 1)+k for k in choices)
    return w.p.Rule.parse({k: draw(k) for k in w.p.FIELDS})


class SecondReader(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opening, cls.training, cls.rows = exercise()

    def test_inputs(self):
        self.assertEqual(w.REFERENCE.export(), peer.ZERO)
        self.assertEqual(review.information(data(21, groups=32)), self.training)
        self.assertEqual(peer.canonical(peer.ZERO), peer.ZERO)
        for name, text in (("rank", "0"), ("rank", "1j 1a"), ("restore", "-0"),
                           ("update", "1xz"), ("rank", "2ba"), ("probe", "3tz 4tz"),
                           ("select", "1j  2j"), ("probe", "1z 0")):
            with self.subTest(name=name, text=text), self.assertRaises(ValueError):
                peer.canonical({**peer.ZERO, name: text})

    def test_full_history(self):
        rng = Random(29)
        for r in self.rows:
            for _ in range(5):
                programs = (draft(rng), *(draft(rng) if rng.random() > 0.3 else None for _ in range(4)))
                versions = [x.export() if x else None for x in programs]
                values = [peer.estimate(review.view(r), r.task.support, z)[1] if z else None for z in versions]
                for method in ("active", "frozen", "empirical", "forget"):
                    record = [x.export() for x in w.t.sequence(r.task, programs, authority=method)]
                    other = peer.entries(peer.journey(r.task.support, values, versions, authority=method))
                    self.assertEqual(w.pack(record), w.pack(other))

    def test_twenty_six_messages(self):
        rng = Random(300)
        for g in range(1, 6):
            for _ in range(2):
                revisions = tuple(draft(rng) if rng.random() >= 0.2 else None for _ in range(g-1))
                raw = [d.export() if d else None for d in revisions]
                rows = () if g == 1 else self.rows
                for arm in (("shared",) if g == 1 else w.ARMS):
                    a = (self.opening, self.training)
                    text, meta = w.message(*a, rows, 6, arm, revisions)
                    review.verify(text, meta, *a, 6, arm, raw, rows)

    def test_corruption(self):
        a = (self.opening, self.training)
        text, record = w.message(*a, self.rows, 3, "paired", (None,))
        bad = deepcopy(record)
        bad["locations"][3][0] += 1
        for msg, info, arm in ((text + " ", record, "paired"), (text, bad, "paired"), (text, record, "displaced")):
            with self.assertRaises(ValueError):
                review.verify(msg, info, *a, 3, arm, [None], self.rows)

    def test_future_does_not_enter_decisions(self):
        alt = tuple(replace(e, truth=(*e.truth[:4], *(1-v for v in e.truth[4:]))) for e in self.rows)
        rule = [peer.ZERO, None]
        a, b = [review.replay(7, "paired", rule, records) for records in (self.rows, alt)]
        self.assertEqual(a[1]["path"], b[1]["path"])
        self.assertNotEqual(a[1]["report"], b[1]["report"])

    def test_broken_round_trip(self):
        old = self.rows[0]
        altered = replace(old, truth=(1-old.truth[0], *old.truth[1:]))
        with self.assertRaises(ValueError):
            review.replay(3, "paired", [peer.ZERO], (altered, *self.rows[1:]))
