"""Synthetic, independent checks of the forecasting oracle."""

from fractions import Fraction as F
from itertools import product
from random import Random
import unittest

from oracle import expected


class Episodes(unittest.TestCase):
    def test_word_displaced(self):
        # Word = 1/4, local = 1/2, candidate = 5/12.
        y = [0, 0, 1, 1] + [1] * 4 + [0] * 4 + [1, 0, 1, 0]
        out = expected([250000] * 16, y, 500000, "word")
        self.assertEqual(out, dict(
            current="local", displaced="word",
            options=dict(install=[-13/144, 11/144, 1/144, -1/12, 0., 1., 0.],
                         restore=[-5/16, 3/16, 1/16, -1/4, 0., 1., 1.]),
            loss=dict(keep=1/4, install=37/144, restore=5/16)))
        self.assertTrue(all(type(v) is float for v in out["loss"].values()))
        self.assertTrue(all(type(x) is float for v in out["options"].values() for x in v))
        held = expected([250000] * 16, y, 500000, "local")
        self.assertIsNone(held["displaced"])
        self.assertEqual(set(held["loss"]), {"keep", "install"})
        self.assertEqual(held["options"]["install"][-3:], [0., 0., 0.])

    def test_exact_tie_and_small_advantage(self):
        # Balanced binary labels favor 1/2 over 1/2 + 1/3000000.
        y = (0, 1) * 8
        for initial in ("word", "local"):
            out = expected((500000,) * 16, y, 500000, initial)
            self.assertEqual(out["current"], initial)
            self.assertIsNone(out["displaced"])
            self.assertEqual(set(out["options"]), {"install"})
            self.assertEqual(out["options"]["install"][:4], [0.] * 4)
        near = expected((500000,) * 16, y, 500001, "local")
        self.assertEqual((near["current"], near["displaced"]), ("word", "local"))
        e = 1 / 9_000_000_000_000
        self.assertEqual(near["options"]["restore"],
                         [-e, -e, e, 1/3_000_000, 1., 1., 1.])

    def test_clipping_and_unequal_target_shifts(self):
        p = [0] * 8 + [500000] * 4 + [0, 500000, 1000000, 1000000]
        y = [1] * 4 + [0] * 4 + [1] * 8
        for high in (True, False):
            q = p if high else [1000000 - v for v in p]
            truth = y if high else [1 - v for v in y]
            out = expected(q, truth, 0 if high else 1000000, "word")
            self.assertEqual(out["options"], dict(
                install=[-4/9, 1/4, 25/144, (1 if high else -1)*7/24, 1., 0., 0.]))
            self.assertEqual(out["loss"], dict(keep=5/16, install=1/36))

    def test_hidden_labels(self):
        p = [250000] * 16
        prefix = [0, 0, 1, 1] + [1] * 4 + [0] * 4
        for name in ("word", "local"):
            base = expected(p, prefix + [0] * 4, 500000, name)
            losses = set()
            for terminal in product((0, 1), repeat=4):
                out = expected(p, prefix + list(terminal), 500000, name)
                for k in ("current", "displaced", "options"):
                    self.assertEqual(out[k], base[k])
                losses.add(out["loss"]["install"])
            self.assertEqual(len(losses), 5)

    def test_fraction_reference(self):
        rng = Random(839)
        for _ in range(80):
            p = [rng.randrange(1000001) for _ in range(16)]
            prior = rng.randrange(1000001)
            y = [rng.randrange(2) for _ in range(16)]
            word = [F(v, 1000000) for v in p]
            offset = sum(y[i] - word[i] for i in range(4)) / 6
            proposal = [min(1, max(0, v + offset)) for v in word]
            local = [(sum(y[:4]) + F(prior, 500000)) / 6] * 16
            options = {"local": local, "word": word}

            def loss(v, start):
                return F(sum((v[i] - y[i])**2 for i in range(start, start + 4)), 4)

            for initial in options:
                current = min(options, key=lambda n: (loss(options[n], 4), n != initial))
                active = options[current]
                other = {"install": proposal}
                if initial != current:
                    other["restore"] = options[initial]
                out = expected(p, y, prior, initial)
                self.assertEqual(out["current"], current)
                self.assertEqual(out["displaced"], initial if current != initial else None)
                self.assertEqual(set(other), set(out["options"]))
                self.assertEqual(out["loss"], {k: float(loss(v, 12))
                                 for k, v in dict(keep=active, **other).items()})
                for name, v in other.items():
                    changes = [a - b for a, b in zip(v[12:], active[12:])]
                    fields = [loss(active, t) - loss(v, t) for t in (4, 8)]
                    fields.extend([sum(x*x for x in changes)/4, sum(changes)/4,
                                   current == "word", initial != current, name == "restore"])
                    self.assertEqual(out["options"][name], list(map(float, fields)))

    def test_invalid(self):
        good = [0] * 16
        for i, bad in enumerate((
            (None, [0] * 15, [False] * 16, [1.0] * 16, [-1] * 16, [1000001] * 16),
            ("0" * 16, [0] * 17, [True] * 16, [0.0] * 16, [2] * 16, [-1] * 16),
            (False, 0.0, None, -1, 1000001),
            (None, True, "WORD", "keep"),
        )):
            for value in bad:
                args = [good, good, 0, "word"]
                args[i] = value
                with self.subTest(i=i, value=value), self.assertRaises(ValueError):
                    expected(*args)


if __name__ == "__main__":
    unittest.main()
