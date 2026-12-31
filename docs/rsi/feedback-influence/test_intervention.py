import itertools
import os
from pathlib import Path
import random
import unittest

import direct_credit as separate
import intervention as m
import records as r
import prechoice as before

p = m.p


def version(**changes):
    return p.Rule.parse(p.START | changes)


def numeric(seed, count, width=12):
    np = m.data.np
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(count):
        record = {}
        for name, k in (("held", 12), ("audit", width), ("delay", 5)):
            x = rng.integers(0, m.data.SCALE, (k, 12, 12), dtype=np.int64)
            x[:, 0, :] = m.data.SCALE
            for a in x:
                for i in range(12):
                    a[:, i] = a[rng.permutation(12), i]
            record[name] = [[int(rng.integers(12)), v.tolist()] for v in x]
        rows.append(record)
    return rows


def drafts():
    first = version(rank="3f 15ac", install="8m 1", update="60m 20e 50y")
    return {
        (0, "matched"): (first, version(rank="17b", install="20g", restore="30m 1"), None,
                         version(install="-1m", restore="1n 2", update="70e 50m 10y"), first),
        (0, "rotated"): (first, first, version(update="50n 25j"), None, version(install="10f 1g")),
        (0, "withheld"): (first, None, None, None, None)
    }


class Credit(unittest.TestCase):
    def setUp(self):
        self.rule = version(update="100e", install="1m", restore="2m")
        self.visible = {1: {}, 2: {}}

    def compare(self, prefix, expected, view=None, rule=None):
        rule = rule or self.rule
        state = self.visible if view is None else view
        result = m.direct(rule, prefix, state)
        self.assertEqual(result, m.independent(rule, prefix, state))
        self.assertEqual(tuple(x[0] for x in result), expected)
        return result

    def test_missed_install(self):
        out = self.compare([({1: {}}, 0, (13860, 27720, None))], (1, 0, 0, 0, 0))
        self.assertEqual(out[0], (1, 1000, 0))

    def test_false_restoration(self):
        out = self.compare([(self.visible, 2, (27720, 27720, 13860))], (1, 0, 0, 0, 0))
        self.assertEqual(out[0], (1, 1000, -1000))

    def test_enacted_loss_and_missed_prior(self):
        out = self.compare([(self.visible, 1, (27720, 9240, 13860))], (2, 0, 0, 0, 0))
        self.assertEqual(out[0], (2, -1000, 1000))

    def test_margin_information(self):
        rule = version(update="100y", install="1m", restore="1m")
        self.compare([({1: {}}, 0, (13860, 27720, None))], (1, 0, 1, 0, 0), rule=rule)

    def test_history_not_erased_by_single_omission(self):
        h = [({1: {}}, 0, (13860, 27720, None)), ({}, 0, (13860, None, None))]
        self.compare(h, (1, 1, 1, 1, 0))

    def test_empty_current_menu(self):
        self.compare([({1: {}}, 0, (13860, 27720, None))], (0, 0, 0, 0, 0), {})

    def test_abstention_and_tie(self):
        h = [(self.visible, 0, (13860, 13860, 13860))]
        self.compare(h, (0,)*5)
        self.compare(h, (1,)*5, rule=version(install="2", restore="2"))

    def test_temporal_constraint(self):
        for f in (m.direct, m.independent):
            for n in (0, 5):
                with self.assertRaises(ValueError):
                    f(self.rule, [({}, 0, (27720, None, None))]*n, {})

    def test_credit_clipping_and_interaction(self):
        for numerator in range(-501, 503):
            for denominator in (1, 13, 2000, 27000):
                self.assertEqual(p.scaled(numerator, denominator), separate.round_unit(numerator, denominator))
        r0 = version(install="11mn 1m 1n", restore="11m -77n", update="999em 200j -600y 50n")
        self.compare([(self.visible, 0, (27720, 9240, 13860))], (1, 0, 1, 0, 0), rule=r0)

    def test_perturbations_with_random_polynomials(self):
        rng = random.Random(1245)
        for _ in range(60):
            edits = {}
            for name in ("install", "restore", "update"):
                letters = p.NAMES[name]
                combos = ["".join(z) for z in itertools.combinations_with_replacement(sorted(letters), 2)]
                edits[name] = " ".join(str(rng.randint(-999, 999) or 1) + v
                                       for v in rng.sample([*letters, *combos, ""], 16))
            rule = version(**edits)
            prefix = []
            for t in range(4):
                mask = [j for j in (1, 2) if rng.random() < .75]
                vals = {j: {v: rng.randrange(-1000, 1001) for v in p.VIEW if v not in "mn"} for j in mask}
                delay = tuple(rng.choice(p.RECIPROCAL[1:]) if i == 0 or i in mask else None for i in range(3))
                prefix.append((vals, rng.choice([0, *mask]), delay))
                self.assertEqual(m.direct(rule, prefix, vals), m.independent(rule, prefix, vals))


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drafts = drafts()
        cls.ref = m.data.Reference(numeric(711, 3))
        cls.bank = m.data.Support(numeric(181, 2))
        cls.rows = m.tracks.generate(0, cls.drafts, cls.ref, cls.bank)
        cls.other = m.data.Support(numeric(693, 2, 7))
        cls.rotated = m.method_order.runs(0, cls.drafts, cls.ref, cls.other)

    def test_signed_views(self):
        for panel, bank, traces in ((0, self.bank, [self.rows]), (1, self.other, self.rotated)):
            def export(method):
                return list(m.histories(0, panel, self.drafts, self.ref, bank, traces, method))
            output = export(m.direct)
            self.assertEqual(output, export(m.independent))
            self.assertEqual(len(output), len(set(r[:6] for r in output)))
            self.assertEqual(len(output), m.enumerated(2, panel))
            self.assertEqual(sum(row[4] == -1 for row in output), 24)
            anchor = {row[8:18] for row in output if row[4] >= 0 and row[2] == 0 and row[1] == 0}
            self.assertEqual(len(anchor), 4)
            self.assertTrue(before.encode(0, [output]).endswith(b"\n"))

    def test_mismatched_trace(self):
        arr = self.rows.copy()
        k = m.tracks.KEYS.index(("matched", "judge", 1, "aligned"))
        arr[k, 0, 0, 8] = 2
        with self.assertRaises(ValueError):
            list(m.histories(0, 0, self.drafts, self.ref, self.bank, [arr], m.direct))

    def test_inconsistent_anchor(self):
        bad = self.drafts.copy()
        bad[0, "withheld"] = (None,)*5
        with self.assertRaises(ValueError):
            list(m.histories(0, 0, bad, self.ref, self.bank, [self.rows], m.direct))

    def test_design_dimensions(self):
        counts = [m.enumerated(n, k) for k, n in enumerate(m.HISTORIES)]
        self.assertEqual(counts, [12348, 4440, 3552])
        self.assertEqual(12*sum(counts), 244080)
        self.assertEqual(sum(m.HISTORIES)*12*3*4, 23760)


class Boundaries(unittest.TestCase):
    def test_no_held_inputs(self):
        paths = (*r.LOGIC, *r.PREVIOUS)
        self.assertFalse(set(paths) & set(r.HELD))
        rule = r.constrain(paths, r.SERIES)
        for target in r.HELD:
            with self.assertRaises(PermissionError):
                rule("open", (str(target), "r", os.O_RDONLY))
        for p in paths:
            rule("open", (str(p), "r", os.O_RDONLY))
        for name in ("os.system", "socket.connect", "subprocess.Popen", "os.remove", "os.exec"):
            with self.assertRaises(PermissionError):
                rule(name, ())

    def test_paths_and_writes(self):
        guard = r.constrain(r.LOGIC, r.SERIES)
        guard("open", (r.SERIES[0], "x", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        for target in (r.SERIES[0], r.LOGIC[0], Path("outside")):
            with self.assertRaises(PermissionError):
                guard("open", (target, "w", os.O_TRUNC | os.O_WRONLY))
        with self.assertRaises(PermissionError):
            guard("open", (4, "r", os.O_RDONLY))
        with self.assertRaises(ValueError):
            r.constrain(r.LOGIC, r.LOGIC)


if __name__ == "__main__":
    unittest.main()
