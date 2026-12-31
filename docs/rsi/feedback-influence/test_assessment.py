from collections import Counter
from fractions import Fraction
import itertools
import unittest

import assessment as a
import intervention as m
import readback
import results
from test_intervention import drafts, numeric


class Outcomes(unittest.TestCase):
    def test_all_legal_choices(self):
        seen = Counter()
        for keep, add, undo in itertools.product(range(4), range(-1, 4), range(-1, 4)):
            values = (keep, add, undo)
            for selected in range(3):
                if values[selected] < 0:
                    continue
                category = a.label(values, selected)
                self.assertEqual(category, readback.previous(values, selected))
                self.assertEqual(category == "best", values[selected] == max(values))
                if category.startswith("harm_"):
                    self.assertLess(values[selected], keep)
                if category.startswith("miss_"):
                    self.assertEqual(selected, 0)
                seen[category] += 1
        self.assertEqual(set(seen), set(a.LABELS))

    def test_absent_change_cannot_win(self):
        with self.assertRaises(ValueError):
            a.label((3, -1, 7), 1)

    def test_rank_ties_use_position(self):
        score = readback.manual("2a -1bb")
        for i in range(12):
            self.assertEqual(score([i, [[7]*12]*12]), 27720//(i+1))
        for bad in ("", "1z", "1", "2bcd", "9999b"):
            with self.assertRaises(ValueError):
                readback.manual(bad)

    def test_scores_and_journal_weights(self):
        panels = [numeric(16, 4), numeric(91, 3), numeric(72, 4)]
        for g in (1, 2):
            for i, row in enumerate(panels[g]):
                row["held"] = row["held"][:i+1]
        first = a.reward_cache(panels)
        second = readback.lookup([[r["held"] for r in group] for group in panels])
        for expr in ("10j -7aa", "10j 33i -1ak", "-999ii 999bc", "3c", "1d -1e"):
            formula = m.p.Polynomial.parse("rank", expr)
            for g in range(3):
                self.assertEqual(first(g, formula), second(g, expr))
                if g:
                    self.assertEqual(len(set(first(g, formula))), 1)
        panels[2][0]["held"] = []
        with self.assertRaises(ValueError):
            a.reward_cache(panels)

    def test_one_step_versus_optimism(self):
        row = [0]*len(m.FIELDS)
        event = a.Case(*row)._replace(full=1, tied=2, full_install_memory=1)
        values = dict(zip(a.METRICS, a.counts(event, 1, (30, 50, 30)), strict=True))
        self.assertEqual((values["switch"], values["gain"], values["corrected"]), (1, 1, 1))
        self.assertEqual(values["gain_units"], 20)
        a.validate(list(values.values()))
        loss = a.counts(event, 1, (30, 25, 35))
        a.validate(loss)
        self.assertEqual(loss[11], 1)
        tied = a.counts(event, 1, (30, 25, 25))
        self.assertEqual(tied[9], 1)
        with self.assertRaises(ValueError):
            a.counts(event._replace(full_install_memory=0), 1, (30, 50, 30))

    def test_different_action_is_not_necessarily_correction(self):
        row = a.Case(*([0]*len(m.FIELDS)))._replace(full=1, tied=2, full_install_memory=4)
        values = dict(zip(a.METRICS, a.counts(row, 1, (35, 30, 20)), strict=True))
        self.assertEqual(values["gain"], 1)
        self.assertEqual(values["corrected"], 0)
        self.assertEqual(values["introduced"], 0)

    def test_topic_weighting_is_not_a_sum(self):
        ledger = a.Ledger()
        key = ("matched", "4", "tied")
        for g, n in ((1, 10), (2, 8)):
            row = ledger.total[(m.PANELS[g], *key)]
            row[0] = n
            row[14] = a.UNIT[g]*n*(1 if g == 1 else 0)
            row[15] = a.UNIT[g]*n//4
        calc = results.paired(ledger, m.PANELS[1:], key)
        self.assertEqual(calc[0], Fraction(1, 2))
        self.assertEqual(calc[-1], Fraction(1, 4))

    def test_illegal_paired_summary(self):
        row = [0]*len(a.METRICS)
        a.validate(row)
        for n in (7, 10, 13, 14):
            row[n] = 1
            with self.assertRaises(ValueError):
                a.validate(row)
            row[n] = 0

    def test_recovered_families(self):
        first = drafts()
        fixed = m.data.Reference(numeric(923, 3))
        items = [dict(block=i, arm=a, offers=[v.export() if v is not None else None for v in first[0, a]])
                 for i in range(12) for a in m.ARMS]
        methods, families = readback.banks(dict(fixed=fixed.export(), series=items))
        self.assertEqual(methods[0], [rank.encode() for rank in fixed.fixed])
        for j, arm in enumerate(m.ARMS):
            self.assertEqual(families[11][j][0], [item.rank.encode() for item in m.walk.programs(first[0, arm])])


if __name__ == "__main__":
    unittest.main()
