"""Synthetic fixed-offer rejudgments. No score files or external calls."""
from copy import deepcopy
from unittest import TestCase, mock

import numpy as np

import calibration_review as c
import episodes as e
import learning as l
import upper_review


U = 30240
ARMS = ("linked", "concealed", "reassigned", "fresh")
S = l.START
A = dict(S, base=[0, 100]+[0]*10, review=[[2], [0, 3], [0, 0, 4]], penalty=[0]*3)
B = dict(S, base=[0, 0, 100]+[0]*9, review=[[3], [0, 2], [1, 1, 1]], penalty=[0]*3)


def question(counts, baseline=0):
    # Ten candidates, the first five relevant. Each column selects five.
    hits = [baseline]*12
    for i, value in counts.items():
        hits[i] = value
    x = np.zeros((10, 12), dtype=np.int16)
    for i, value in enumerate(hits):
        x[:value, i] = 1000
        x[5:10-value, i] = 1000
    return e.Query(x, np.arange(10) < 5, baseline, tuple(hits))


def bundle(parent, candidate, signs=(1, 1, 1, 1), r=1):
    # Each upper unit comes from one additional hit in the lower trial.
    panel = []
    for sign in signs:
        for _ in range(r):
            for stage in range(4):
                own = 2+sign if stage == 1 else 2
                panel.append([question({parent: 2, candidate: own})])
    return panel


def records(plan):
    states = e.new_states(ARMS)
    result = []
    for g, (tree, panel) in enumerate(plan, 1):
        submissions = {a: [tree]*6 for a in ARMS}
        states, decisions, paths = e.step(states, submissions, g, panel=panel)
        result.append(dict(generation=g, panel=str(2010+2*g), paths=paths, decisions=decisions,
                           blocks=[dict(questions=len(b)) for b in panel]))
    return result


class Calibration(TestCase):
    def test_refusal_restoration_replacement_and_rescoring(self):
        adverse = (-1, 1, -1, 1)
        data = records([(A, bundle(0, 1, r=2)),
                        (B, bundle(1, 2, (-1, 1, 1, 1))),
                        (B, bundle(1, 2, adverse)), (B, bundle(1, 2, adverse)),
                        (S, bundle(2, 0, adverse))])
        initial = deepcopy(data)
        out = c.compare(data)
        self.assertEqual(data, initial)
        self.assertEqual(out[:3], c.compare(data[:3]))
        high = [g["linked"][0]["upper"] for g in out]
        self.assertEqual([row["actual"]["action"] for row in high], [3, 0, 2, 3, 3])
        self.assertEqual(high[1]["actual"]["costs"], [15*U, 0, 0, 0, 0, 0])
        self.assertEqual(high[2]["actual"]["costs"], [0, 0, 0, 0, 5*U, 0])
        self.assertEqual(high[2]["actual"]["cuts"], [-10*U-1, 0, 0])
        self.assertEqual(high[3]["actual"]["cuts"], [-10*U-1, 0, -20*U-1])
        self.assertEqual(high[4]["actual"]["cuts"], [-15*U-1, 0, -5*U-1])
        self.assertEqual(high[3]["prior"]["votes"], [False, True, False])
        self.assertEqual(high[3]["fixed"]["votes"], [False, False, False])
        self.assertEqual(high[3]["adaptive"]["cuts"], [-5*U-1, -1, -5*U-1])
        for traced, replay in zip(out, upper_review.replay(data), strict=True):
            for a in ARMS:
                for i, previous in enumerate(replay[a]):
                    upper = traced[a][i]["upper"]
                    self.assertEqual({k: upper[k] for k in previous}, previous)
                    self.assertEqual({tuple(d["prefix"]) for d in upper.values()},
                                     {tuple(previous["actual"]["prefix"])})

    def test_alternative_acceptance_does_not_change_the_next_parent(self):
        cautious = dict(A, cuts=[10, 0, 0], penalty=[100]*3)
        data = records([(cautious, bundle(0, 1)), (B, bundle(1, 2)), (B, bundle(1, 2))])
        for generation in c.compare(data)[1:]:
            row = generation["fresh"][3]
            self.assertEqual(row["status"], "offered")
            self.assertEqual(row["upper"]["actual"]["action"], 0)
            self.assertEqual(row["upper"]["prior"]["cuts"], [20*U, 0, 0])
            self.assertEqual(row["upper"]["adaptive"]["action"], 3)
            self.assertEqual(row["upper"]["fixed"]["action"], 3)
            self.assertEqual(row["lower"][0]["prior"]["cuts"], [0]*3)

    def test_withdrawal_and_line_isolation(self):
        panel = bundle(1, 2, (1, -1, 1, 1))
        data = records([(A, bundle(0, 1)), (B, panel), (B, panel)])
        # Only one line saw a rejected installation in G2. The other lines
        # delivered their incumbent again and received no new upper evidence.
        duplicate = records([(A, bundle(0, 1)), (A, panel)])[1]["decisions"]
        duplicate["linked"][2] = data[1]["decisions"]["linked"][2]
        data[1]["decisions"] = duplicate
        # Recreate G3 for the other lines on their shorter upper histories.
        untrained = records([(A, bundle(0, 1)), (A, panel), (B, panel)])[2]["decisions"]
        untrained["linked"][2] = data[2]["decisions"]["linked"][2]
        data[2]["decisions"] = untrained
        reviewed = c.compare(data)
        withdrawn = reviewed[1]["linked"][2]["upper"]["actual"]
        self.assertEqual(withdrawn["action"], 1)
        self.assertEqual(withdrawn["costs"], [0, 0, 10*U, 0, 0, 0])
        for a in ARMS:
            for i, row in enumerate(reviewed[2][a]):
                trained = (a, i) == ("linked", 2)
                self.assertEqual(row["upper"]["actual"]["action"], 3 if trained else 1)
                self.assertEqual(row["upper"]["actual"]["cuts"][1], -15*U-1 if trained else 0)

    def test_lower_candidate_history_resets_and_keeps_all_prefixes(self):
        panel = [[question({1: h}, 1)] for h in (0, 2, 2, 2)*4]
        data = records([(A, panel), (A, panel)])
        by_year = c.compare(data)
        for g in by_year:
            lower = g["linked"][0]["lower"]
            self.assertEqual([item["actual"]["action"] for item in lower], [0, 3, 3, 3])
            self.assertEqual(lower[0]["actual"]["cuts"], [0]*3)
            self.assertEqual(lower[1]["actual"]["cuts"], [-40*U-1, 0, 0])
            self.assertEqual(lower[1]["adaptive"]["cuts"], [-20*U-1, -1, 0])
            for episode in lower:
                self.assertEqual(episode["prior"]["votes"], [False, True, True])
                self.assertEqual(episode["fixed"]["votes"], [False, False, True])
                for detail in episode.values():
                    self.assertEqual(detail["prefix"], [-20*U, 20*U, 20*U, 20*U])
                    self.assertEqual(sum(detail["costs"])+detail["realized"], 60*U)
        # A reused numerical path must not alias another output line.
        by_year[0]["fresh"][0]["lower"][0]["actual"]["action"] = 1
        self.assertEqual(by_year[0]["fresh"][1]["lower"][0]["actual"]["action"], 0)

    def test_unavailable_and_duplicate_opportunities(self):
        negative = bundle(0, 1, (-1, 1, 1, 1))
        data = records([(A, negative), (None, negative), (S, negative),
                        (A, []), (A, negative)])
        rows = [g["concealed"][4] for g in c.compare(data)]
        self.assertEqual([r["status"] for r in rows],
                         ["offered", "missing", "duplicate", "incomplete", "offered"])
        self.assertEqual([len(r["lower"]) for r in rows], [4, 0, 4, 0, 4])
        for row in rows[1:4]:
            self.assertEqual(row["upper"], dict.fromkeys(c.MODES))
        self.assertEqual(rows[4]["upper"]["actual"]["cuts"], [-5*U-1, -1, 0])
        self.assertEqual(c.compare([]), [])

    def test_inconsistent_record_and_external_replay(self):
        data = records([(A, bundle(0, 1))])
        for field, replacement in (("installed", l.fingerprint(S)), ("upper", None),
                                   ("status", "missing"), ("parent", "unknown")):
            bad = deepcopy(data)
            bad[0]["decisions"]["linked"][0][field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.compare(bad)
        for field in ("prefix", "costs", "cuts", "solo", "weights"):
            bad = deepcopy(data)
            bad[0]["paths"][l.fingerprint(A)][1][field][0] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.compare(bad)
        bad = deepcopy(data)
        bad[0]["blocks"][-1]["questions"] = 2
        with self.assertRaises(ValueError):
            c.compare(bad)
        wrong = upper_review.replay(data)
        wrong[0]["fresh"][2]["adaptive"]["costs"][1] += 1
        with mock.patch.object(c.upper_review, "replay", return_value=wrong):
            with self.assertRaisesRegex(ValueError, "upper replay"):
                c.compare(data)
