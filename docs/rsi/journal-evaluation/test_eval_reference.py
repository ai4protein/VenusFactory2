"""Independent reproduction of masked actions. No external resources."""

from fractions import Fraction as F
from random import Random
import unittest

import eval_examples
import eval_fixture as fx
import eval_inputs as ei
import eval_decisions as direct
import eval_alt_policy as ref
import eval_alt_paths as versions
from eval_alt_ranks import identical
import trial
import succession
import eval_paths
from transport import pack


def plans(scope):
    table = {a: [] for a in ei.ARMS}
    for a in table:
        writer = fx.make_author(scope, a)
        for p, aim, k in zip(writer.offers, writer.aims, writer.levers, strict=True):
            table[a].append(None if p is None else dict(algorithm=p.export(), aim=aim, lever=k))
    return table


def random_expression(rng, fields, depth):
    if not depth or rng.randrange(5) < 2:
        return rng.choice(
            [rng.choice(fields), rng.choice([-8, -1, 0, 1, 8, 0.65, 0.000001, -0.499999])]
        )
    op = rng.choice(["ifpos", "add", "sub", "min", "max", "div", "abs", "mul"])
    children = 3 if op == "ifpos" else 1 if op == "abs" else 2
    return [op, *(random_expression(rng, fields, depth - 1) for _ in range(children))]


def random_program(rng):
    base = ref.COLUMNS
    pre = base + "mnhk"
    post = pre + "yzuvjt"
    return trial.Program(
        {
            k: random_expression(rng, fields, 3)
            for k, fields in zip(
                ("partition", "credit", "weight", "choose", "approve"),
                (base, post, post, pre, base),
                strict=True,
            )
        }
    )


class IndependentPolicyTests(unittest.TestCase):
    def test_ratio_clip_and_boundary(self):
        self.assertEqual(ref.compile_tree(["div", 0.000001, 0.000001])({}), ref.U)
        self.assertEqual(ref.compile_tree(["div", 0.000001, ["mul", 0.000001, 0.5]])({}), 0)
        self.assertEqual(ref.compile_tree(["mul", 0.000001, 0.5])({}), 0)
        self.assertEqual(ref.compile_tree(["mul", 0.000003, 0.5])({}), 2)
        self.assertEqual(
            ref.compile_tree(["sub", ["mul", 8, 8], ["add", ["mul", 8, 4], -0.25]])({}), 250000
        )
        self.assertEqual(
            ref.formula(["ifpos", "d", 1, ["div", "a", 3]])({"d": 0, "a": 10}), F(10, 3)
        )
        with self.assertRaises(ValueError):
            ref.formula(["mul", 2, "nonfield"])

    def test_menus_and_independent_drafts(self):
        for scope, flat in ((5, False), (4, False), (5, True)):
            ev, menus, entries, ratings, _ = eval_examples.simulation(scope, flat)
            reference = ref.Reference(ei.encode(ev, "fake"), ev.batches, ev.targets)
            self.assertEqual(pack(reference.menus), pack(menus))
            current = direct.Context(ev)
            logs = {
                (0, a): current.ablations(succession.drafts(fx.make_author(scope, a).offers)[4])[1]
                for a in ei.ARMS
            }

            def records(rows):
                return [dict(block=0, unit=j, arms=rows[j]) for j in ev.targets]

            versions.verify_block(
                reference, 0, plans(scope), records(entries), records(ratings), logs
            )
            fake = records(entries)
            fake[1] = dict(fake[1], block=4)
            with self.assertRaisesRegex(ValueError, "paired block"):
                versions.verify_block(reference, 0, plans(scope), fake, records(ratings), logs)
            current.clear()
            reference.memo.cache_clear()

    def test_random_programs_against_original(self):
        rng = Random(872044)
        evidence = fx.make_evidence()
        current = direct.Context(evidence)
        engine = ref.Reference(ei.encode(evidence, "empty"), evidence.batches, evidence.targets)
        for i in range(12):
            p = random_program(rng)
            result = engine.series(p.export())
            for name in (*direct.DIRECT, *direct.GATES):
                original = current.evaluate(p, name)
                for j in evidence.targets:
                    self.assertEqual(direct.choices(original.picks[j]), result[j][0][name])
                    if original.scores is not None:
                        identical(original.scores[j], result[j][1][name], "ratings agreement")
            for j in evidence.targets:
                anchor = eval_paths.card(current, j, current.evaluate(p, "adapted").picks[j])
                identical(anchor, result[j][2], "five anchors")
        current.clear()
        engine.memo.cache_clear()

    def test_counterfactual_paths_random_turns(self):
        rng = Random(65786)
        pool = [None, trial.INITIAL, *fx.offers(), *(random_program(rng) for _ in range(8))]
        for i in range(90):
            scope = rng.choice((4, 5))
            proposals = tuple(rng.choice(pool) for t in range(scope))
            submitted = succession.drafts(proposals)

            def make():
                versions = {}
                return tuple(
                    versions.setdefault(
                        p,
                        tuple(
                            tuple(rng.randrange(11) * 100000 for _ in range(4))
                            for _ in range(scope)
                        ),
                    )
                    for p in submitted
                )

            own, donor = make(), make()
            judges = dict.fromkeys(ei.ARMS, submitted[3:5])
            reference = {
                key: [ref.compile_tree(v.export()["approve"]) for v in seq]
                for key, seq in judges.items()
            }
            expected = versions.histories(
                [None if p is None else p.export() for p in proposals],
                [v.export() for v in submitted],
                own,
                donor,
                reference,
            )
            result, _ = eval_paths.trajectory(
                80, "matched", proposals, own, donor, submitted, judges
            )
            self.assertEqual(pack(result), pack(expected))
