"""No prompts or endpoints. Compare the eager and lazy reviewers exactly."""
from random import Random
import unittest

import independent_reader as ref
from decision_trace import p
from index_inputs import pack
from sealed_routes import Block, Session
from shortlists import Ridge
from test_writing_schedule import data, wide
from test_sealed_routes import random_trial


def export(block):
    return [[rule.export() if rule else None for rule in menu] for menu in block.menus]


def draw(gen):
    def polynomial(k, alphabet):
        powers = list(alphabet)
        powers.extend(x + y for x in alphabet for y in alphabet if x <= y)
        terms = gen.sample(powers, gen.randint(1, 12))
        bias = str(gen.choice((-4, -1, 1, 3))) if k != "rank" else ""
        return " ".join([bias] + [str(gen.choice((-15, -3, 5, 18))) + n for n in terms]).strip()
    return p.Rule.parse({k: polynomial(k, v) for k, v in p.NAMES.items()})


class Arithmetic(unittest.TestCase):
    def test_fractions(self):
        for base in (1, 2, 3, 4, 5, 16, 480, 1000, 2000):
            for x in range(-2300, 2300):
                self.assertEqual(ref.scale(x, base), p.scaled(x, base))

    def test_stress(self):
        gen = Random(123)
        for rule in (p.INITIAL, wide(), *(draw(gen) for _ in range(80))):
            for field, letters in p.NAMES.items():
                code = getattr(rule, field)
                values = {v: gen.randint(-1000, 1000) for v in letters}
                self.assertEqual(ref.polynomial(code.encode(), values), code.score(values))

    def test_sessions(self):
        fitted, groups = data()
        compact = [(x.document.vectors, x.mask) for x in fitted]
        gen = Random(31917)
        fits = [Ridge(k, tuple(gen.randint(-10, 10) for _ in range(n)))
                for k, n in ((False, 13), (True, 91))]
        session = Session(fitted, fits)
        cases = [random_trial()[2], Block(((p.INITIAL,) + (None,) * 5,) * 3)]
        for j in range(8):
            first = None if j == 1 else draw(gen)
            cases.append(Block(tuple((p.INITIAL, first, *(draw(gen) if gen.random() > .2 else None
                                                          for _ in range(4))) for _ in range(3))))
        for j, block in enumerate(cases):
            example = groups[j % 4][j]
            source, target = example.support, example.target.document
            manual = {z.rank.encode(): ref.fitting_precision(z.rank.encode(), compact)
                      for z in set(x for m in block.menus for x in m if x)}
            expected = ref.read_only(export(block), manual, source.document.vectors, source.mask,
                                     target.vectors, [s.weights for s in fits])
            observed = session.evaluate(block, source, target).archive()
            for k in ("fixed", "masks", "observations", "choices"):
                with self.subTest(trial=j, k=k):
                    self.assertEqual(pack(observed[k]), pack(expected[k]))

    def test_first_reviewer_is_canonical(self):
        self.assertEqual({k: p.Polynomial.parse(k, v).encode() for k, v in ref.BASE.items()},
                         p.INITIAL.export())
