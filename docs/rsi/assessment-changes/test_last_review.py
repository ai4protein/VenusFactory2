"""Paired error interventions on synthetic cases. No terminal publication data."""
from copy import deepcopy
import csv
import io
from unittest import TestCase

import editions as e
import fictional
import last_events as tab
import last_review as credit
import monthly


def blank():
    return {k:dict(J=[], E=[]) for k in monthly.histories()[1:]}


def values():
    # Two qualifying options following one refusal, with different consequences.
    return [[3, 0, 1, "false_refusal", [10, 0, 600], [0, 1, 700], [8, 0, 600]],
            [3, 0, 2, "missed_return", [77, 0, 600], [77, 0, 600], [0, 2, 400]]]


class Recorded(TestCase):
    def test_shared_opportunities(self):
        cases = blank()
        for g in (1, 3, 5):
            cases[monthly.item(4, "paired", g)]["J"] = values()
        cases[monthly.item(6, "paired", 5)]["J"] = values()[:1]
        stats = tab.Counts()
        stats.include(0, cases, 1)
        stats.include(1, cases, 0)
        totals = stats.exposure()
        self.assertEqual(totals["paired.5.J"]["two"], 2)
        self.assertEqual(totals["paired.5.J"]["one"], 2)
        self.assertEqual(totals["matched.5.J"]["two"], 2)
        self.assertEqual(totals["matched.5.J"]["one"], 0)
        self.assertEqual(totals["matched.1.J"], totals["matched.5.J"])
        self.assertEqual(tab.verify(stats.table(), totals, 2), 528)
        for name in ("error", "outcome"):
            self.assertEqual(totals["paired.5.J"][name]["events"], 6)
        rows = list(csv.DictReader(io.StringIO(stats.table().decode())))
        self.assertTrue(all(row["mean_gain"] == "" for row in rows if row["events"] == "0"))
        refusal = next(row for row in rows if row["previous"] == "false_refusal" and
                       row["arm"] == "matched" and row["removed"] == "error")
        self.assertEqual([int(refusal[k]) for k in ("events", "targets", "blocks", "helped", "hurt", "tied")],
                         [2, 2, 1, 1, 1, 0])
        self.assertEqual(float(refusal["mean_gain"]), 0.03)
        wrong = deepcopy(totals)
        wrong["paired.5.J"]["error"]["action"] -= 1
        with self.assertRaises(ValueError):
            tab.verify(stats.table(), wrong, 2)

    def test_inconsistent_credit(self):
        item = blank()
        key = monthly.item(0, "paired", 5)
        item[key]["J"] = [[3, 2, 2, "good_return", [77, 0, 600], [70, 0, 600], [0, 2, 400]]]
        self.assertRaises(ValueError, tab.Counts().include, 0, item, 1)
        item[key]["J"] = values()[:1]*2
        self.assertRaises(ValueError, tab.Counts().include, 0, item, 1)
        item[key]["J"] = [[3, 1, 1, "wrong_install", [77, 0, 600], [77, 0, 601], [0, 2, 400]]]
        self.assertRaises(ValueError, tab.Counts().include, 0, item, 1)

    def test_zero_denominator(self):
        counter = tab.Counts()
        counter.include(0, blank(), 0)
        self.assertEqual(tab.verify(counter.table(), counter.exposure(), 1), 528)
        self.assertTrue(all(r["mean_gain"] == "" for r in csv.DictReader(io.StringIO(counter.table().decode()))))
        self.assertRaises(ValueError, tab.verify, counter.table(), counter.exposure(), 2)

    def test_exposure_before_loss(self):
        data = blank()
        data[monthly.item(0, "swapped", 4)]["E"] = values()
        summary = []
        for y in (None, 0, 1):
            tally = tab.Counts()
            tally.include(0, data, y)
            summary.append(tally.exposure())
            if y is None:
                self.assertRaises(ValueError, tally.table)
        self.assertEqual(summary[0], summary[1])
        self.assertEqual(summary[0], summary[2])


class Replay(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.episodes = fictional.new_cases()[-1][:4]
        cls.p, cls.q = credit.gate.ledger.check_keys(fictional.rules())

    def test_both_methods(self):
        counter = tab.Counts()
        kinds = set()
        for i, episode in enumerate(self.episodes):
            trial = credit.terminal_paths.project(i, episode, self.p)
            a = credit.one_paper(episode, self.p, trial, False)
            b = credit.one_paper(episode, self.q, trial, True)
            self.assertEqual(e.pack(a), e.pack(b))
            counter.include(i, a, i % 2)
            kinds.update(event[3] for source in a.values() for rows in source.values() for event in rows)
        self.assertTrue({"wrong_install", "false_refusal", "wrong_return", "missed_return"} <= kinds)
        self.assertEqual(tab.verify(counter.table(), counter.exposure(), 4), 528)

    def test_original_menu_required(self):
        episode = self.episodes[0]
        trial = credit.terminal_paths.project(0, episode, self.p)
        name = next(iter(trial["programs"]))
        trial["programs"][name]["traces"]["J"][1][3] = 9
        for source, other in ((self.p, False), (self.q, True)):
            self.assertRaises(ValueError, credit.one_paper, episode, source, trial, other)
