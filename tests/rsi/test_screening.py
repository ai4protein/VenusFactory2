"""Synthetic admission and screening tests. No study inputs, models or network."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.scientist.evidence_lab import screening as s
from scripts.evidence_lab.screen_scores import scores


def response(program):
    return json.dumps(dict(hypothesis="H", rationale="R", falsifier="F",
                           program=program if isinstance(program, str) else json.dumps(program)))


class Programs(unittest.TestCase):
    def test_integer_bounds_and_nonzero_weights(self):
        p = dict(s.BASE, cut=100, gate=-1000, audit=1000, carry=100, high=[100] * 6)
        self.assertEqual(s.parse(response(p)), p)
        for name, values in (("cut", (0, 101, True)), ("gate", (-1001, 1001, .5)),
                             ("audit", (-1001, 1001, False)), ("carry", (-1, 101, "1")),
                             ("low", ([0]*6, [1]*7, [1]*5, [True]*6, [101]*6)),
                             ("high", (None, [-1]*6, [1.0]*6, "111111", [0]*6))):
            for value in values:
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    s.parse(response({**p, name: value}))

    def test_duplicate_keys_code_and_unknown_fields(self):
        good = response(s.BASE)
        for text in (good[:-1] + ',"hypothesis":"other"}',
                     response(json.dumps(s.BASE)[:-1] + ',"carry":20}'),
                     response("lambda x: x"), response([]), response({"cut": 1}),
                     response(dict(s.BASE, extra="ignored")), good[:-1] + ',"extra":true}',
                     good.replace('"H"', '"   "'), good.replace('"H"', '42'), "null"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                s.parse(text)


def pool():
    """109 tied papers, a known positive outside the lexicographic prefix, and two boundary hits."""
    seed = "https://openalex.org/W999"
    ids = [seed, *sorted(f"https://openalex.org/W{i}" for i in range(108))]
    data = dict.fromkeys(ids, ("same", {"abstract": [0, 1]}))
    labels = {key: int(i in (0, 9, 10, 20, 21, 108)) for i, key in enumerate(ids)}
    ranked = scores(data, labels, seed)
    initial = ranked["prefix"] + ranked["order"]
    lexical = [seed, *ranked["bm25"]]
    features = {key: row for key, *row in ranked["rows"]}
    return [dict(work=key, label=labels[key], initial=initial.index(key), bm25=lexical.index(key),
                 **dict(zip(s.BASIS, features.get(key, [0] * 6)))) for key in ids]


def read(rows, **changes):
    info = dict(n=109, family="study", group="example", positives=6)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "synthetic.csv"
        with path.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(reversed(rows))
        return s.Review.read(path, {**info, **changes})


class BudgetAndOrder(unittest.TestCase):
    def test_seed_in_budget_but_outside_recall_and_exact_cutoffs(self):
        r = read(pool())
        self.assertEqual((r.first, r.budget, r.total, r.pilot_hits), (10, 21, 5, 1))
        self.assertEqual((len(r.features), len(r.labels)), (99, 99))
        for rule in ("static", "bm25", s.BASE, s.primitive(6)):
            self.assertEqual(r.hits(rule), 3)
        self.assertEqual(s.utility([r], s.BASE), 3/5)

    def test_quantized_ties_can_differ_from_raw_orders(self):
        rows = pool()
        rows[20]["initial"], rows[22]["initial"] = 22, 20
        rows[15]["bm25"], rows[21]["bm25"] = 21, 15
        r = read(rows)
        self.assertEqual((r.hits("static"), r.hits(s.BASE), r.hits("bm25")), (2, 3, 4))

    def test_branch_boundary_counts_additional_positives_only(self):
        rows = pool()
        rows[108]["lexical"] = 1000
        rows[20]["lexical"] = 0
        rows[19]["seed"] = 1000
        rows[20]["seed"] = 0
        rows[21]["seed"] = 0
        r = read(rows)
        program = dict(s.BASE, high=s.primitive(1)["high"])
        self.assertEqual(r.hits(program), 3)
        self.assertEqual(r.hits(dict(program, cut=2)), 2)

    def test_bad_counts_ranks_seed_and_features(self):
        rows = pool()
        for info in ({"n": 110}, {"positives": 7}):
            with self.assertRaises(ValueError):
                read(rows, **info)
        for i, key, value in ((1, "work", rows[0]["work"]), (1, "initial", 0), (1, "initial", 109),
                              (1, "bm25", -1), (1, "bm25", 2), (3, "label", 2),
                              (10, "seed", -1), (108, "bayes", 1001), (11, "contrast", "0.5")):
            corrupt = [dict(r) for r in rows]
            corrupt[i][key] = value
            with self.subTest(i=i, key=key, value=value), self.assertRaises(ValueError):
                read(corrupt)
        for key, i in (("bm25", 9), ("label", 3)):
            corrupt = [dict(r) for r in rows]
            corrupt[0][key], corrupt[i][key] = corrupt[i][key], corrupt[0][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                read(corrupt)


def review(direction, family="one"):
    """Nine filler papers, then a choice between two papers for the final slot."""
    old, new = {"gain": (0, 1), "loss": (1, 0), "tie": (0, 0)}[direction]
    labels = (0,) * 9 + (old, new) + (0,) * (76 + old + new) + (1,) * (3 - old - new)
    features = ((1000,) * 6,) * 9 + ((900, 0) * 3, (0, 800) * 3) + ((0,) * 6,) * 79
    return s.Review("fixture", family, "group", 20, 10, 3, 0, labels, features, old, new)


def blocks(gate="gain", audit="gain", feedback="loss"):
    return {"g1-gate": [review(gate)], "g1-audit": [review(audit)], "g1-feedback": [review(feedback)]}


ZERO = dict(gate=0, audit=0, carry=0)
NEXT = dict(gate=-500, audit=-400, carry=40)
PROPOSAL = dict(s.primitive(1), **NEXT)


class Decisions(unittest.TestCase):
    def test_family_macro_average(self):
        reviews = [review("loss"), review("loss"), review("gain", "two")]
        self.assertEqual(s.by_family(reviews, s.BASE), {"one": 1/3, "two": 0})
        self.assertEqual(s.utility(reviews, s.BASE), 1/6)

    def test_basis_points_and_tied_thresholds(self):
        self.assertEqual(s.decision(ZERO, 0, .9), "reject")
        self.assertEqual(s.decision(ZERO, .1, 0), "rollback")
        self.assertEqual(s.decision(dict(ZERO, gate=200), .02, 1), "reject")
        self.assertEqual(s.decision(dict(ZERO, carry=75, audit=125), .02, -.01), "rollback")
        self.assertEqual(s.decision(dict(ZERO, carry=75, audit=124), .02, -.01), "accept")
        self.assertEqual(s.decision(dict(ZERO, carry=100), .01, -.99), "accept")

    def test_error_attribution_and_next_rule_after_rejection(self):
        cases = [("tie", "gain", "gain", "reject", "false_reject"),
                 ("gain", "tie", "gain", "rollback", "false_rollback"),
                 ("gain", "gain", "loss", "accept", "false_accept"),
                 ("loss", "gain", "loss", "reject", "correct"),
                 ("gain", "loss", "loss", "rollback", "correct"),
                 ("gain", "gain", "gain", "accept", "correct")]
        for gate, audit, feedback, action, event in cases:
            with self.subTest(action=action, event=event):
                r = s.advance(blocks(gate, audit, feedback), 1, s.BASE, ZERO, PROPOSAL, None, "feedback")
                self.assertEqual((r["action"], r["event"]), (action, event))
                self.assertEqual(r["active"], PROPOSAL if action == "accept" else s.BASE)
                self.assertEqual(r["next_rule"], NEXT)
                self.assertEqual(s.mistake(action, 1e-14), "tie")
        self.assertEqual(s.decision(NEXT, 0, 0), "accept")

    def test_feedback_is_shadow_only_and_fixed_rule_never_learns(self):
        for arm in ("feedback", "masked", "fixed"):
            outputs = [s.advance(blocks(feedback=outcome), 1, s.BASE, ZERO, PROPOSAL, None, arm)
                       for outcome in ("gain", "tie", "loss")]
            self.assertEqual([x["event"] for x in outputs], ["correct", "tie", "false_accept"])
            self.assertEqual(outputs[0]["controls"], [0, 1/3, 0, 1/3, 0, 1/3, 0])
            self.assertEqual(outputs[-1]["gains"], dict(gate=1/3, audit=1/3, feedback=-1/3))
            for x in outputs:
                self.assertEqual(x["action"], "accept")
                self.assertEqual(x["active"], PROPOSAL)
                self.assertEqual(x["next_rule"], ZERO if arm == "fixed" else NEXT)

    def test_rule_is_applied_one_round_later_even_after_rejection(self):
        cohorts = blocks("tie", "tie", "gain")
        cohorts.update({k.replace("g1", "g2"): v for k, v in blocks("tie", "tie", "loss").items()})
        for arm in ("feedback", "masked", "fixed"):
            one = s.advance(cohorts, 1, s.BASE, ZERO, PROPOSAL, None, arm)
            self.assertEqual((one["action"], one["active"]), ("reject", s.BASE))
            two = s.advance(cohorts, 2, one["active"], one["next_rule"], s.primitive(3), None, arm)
            expected = ("reject", "correct") if arm == "fixed" else ("accept", "false_accept")
            self.assertEqual((two["action"], two["event"]), expected)

    def test_failure_preserves_state_and_unknown_arms_rejected(self):
        r = s.advance({}, 2, s.BASE, NEXT, None, "invalid", "feedback")
        self.assertEqual((r["action"], r["event"], r["error"]), ("failed", "missing", "invalid"))
        self.assertEqual((r["active"], r["next_rule"]), (s.BASE, NEXT))
        for arm, proposal, error in (("unknown", PROPOSAL, None), ("fixed", None, None),
                                     ("feedback", PROPOSAL, "invalid")):
            with self.subTest(arm=arm), self.assertRaises(ValueError):
                s.advance(blocks(), 1, s.BASE, ZERO, proposal, error, arm)
