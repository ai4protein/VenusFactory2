"""Falsification tests for test-time isolation, swaps, native authority and error ablation."""

from copy import deepcopy
from unittest import TestCase

from decisions import ALL, PATHS, World, adaptation, changes, compact, restore, suppress
from readout import surface
from succession import govern
from test_succession import new, table
from test_trial import article, invented
from trial import ACTION, INITIAL, Program, prepare


def spec():
    return dict(support=[[0, 1], [2, 3], [4, 5], [6, 7]], target=[8, 9, 10])


def simulated(n=11):
    data = invented(n)
    obs = {j: (p if j < 8 else p[:3]) for j, p in data.items()}
    return dict(mrr=obs, reverse=obs)


def ideas():
    p1 = new(1)
    p2 = Program(dict(INITIAL.export(), weight=0.5, credit="t", choose="s"))
    p3 = Program(dict(INITIAL.export(), credit="j", choose="m"))
    return [dict(algorithm=p.export(), aim="learning", lever="credit") for p in (p1, p2, p3)] + [None]


class Seal(TestCase):
    def test_absent_pages(self):
        features = {j: [article(j), article(2 * j)] for j in range(11)}
        keys = {j: (tuple(range(8)), tuple(range(8 if j < 8 else 4))) for j in features}
        state = surface(features, keys, (0,) * 12, spec(), False)
        self.assertEqual(state, surface(features, keys, (0,) * 12, spec(), True))
        for j in spec()["target"]:
            features[j][1][4:] = [object()] * 4
        self.assertEqual(state, surface(features, keys, (0,) * 12, spec(), False))
        with self.assertRaises(ValueError):
            surface(features, {**keys, 9: keys[0]}, (0,) * 12, spec())
        state["mrr"][8] = state["mrr"][1]
        with self.assertRaises(ValueError):
            World(state, spec())

    def test_which_gate(self):
        cards = (table(0, 300, 20, 20), table(250, 0, 0, 0), table(0, 200, 20, 1))
        plans = (new(1), new(2))
        allowed = govern(2, plans, cards)
        barred = suppress(2, plans, cards)
        self.assertEqual(barred[0], allowed[0])
        self.assertEqual(allowed[1].action, "restore")
        self.assertEqual(barred[1].action, "install")
        self.assertEqual(barred[1].after, 2)
        self.assertEqual(barred[1].available, (0, 1))

    def test_disjoint_mixing(self):
        second, third = [Program(v["algorithm"]) for v in ideas()[1:3]]
        first = changes(third, second, "choose").export()
        self.assertEqual(first["credit"], "t")
        self.assertEqual(first["weight"], 0.5)
        self.assertEqual(first["choose"], "m")
        self.assertEqual(third.export()["weight"], 1)
        self.assertEqual(second.export()["choose"], "s")

    def test_omissions(self):
        practice = prepare(invented(), spec()["support"])
        p = INITIAL
        ref, log = adaptation(p, practice)
        self.assertEqual(ref, practice.adapt(p, "aligned"))
        self.assertEqual([v["omit"] for v in log], [[]] * 4)
        for role in range(3):
            fit, records = adaptation(p, practice, drop=role)
            dropped = [len(x["omit"]) for x in records]
            self.assertGreater(sum(dropped), 0)
            self.assertNotEqual(ref, fit)
            _, controls = adaptation(p, practice, match=dropped)
            self.assertEqual([len(x["omit"]) for x in controls], dropped)
            for row in records:
                self.assertTrue(all(int(row["actions"][i]) == role for i in row["omit"]))
        cold, _ = adaptation(p, practice, match=[48] * 4)
        self.assertFalse(cold.units)

    def test_records(self):
        world = World(simulated(), spec())
        line = world.trajectory(ideas())
        self.assertEqual(set(line["paths"]), set(PATHS))
        self.assertEqual(len(line["checkpoints"]), 4)
        self.assertEqual(line["checkpoints"][3], line["checkpoints"][2])
        self.assertIsNone(line["reset"][3])
        self.assertEqual(set(line["omissions"]), set(ACTION))
        for k, rows in line["paths"].items():
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r[3][2] == "failed" for r in rows))
            if k == "suppressed":
                self.assertTrue(all(v[2] != "restore" for r in rows for v in r))
        for row in line["checkpoints"]:
            self.assertEqual(set(row), set(ALL))
            for d in row.values():
                self.assertEqual(compact(restore(d, world.order), world.order), d)
        one = deepcopy(line["checkpoints"][0]["cold"])
        one[0] = "3" + one[0][1:]
        with self.assertRaises(ValueError):
            restore(one, world.order)
