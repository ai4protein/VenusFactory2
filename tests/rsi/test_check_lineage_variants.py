"""Hand-calculated opportunities test memory and identical-state counterfactuals."""
from copy import deepcopy
import json
from unittest import TestCase

from scripts.evidence_lab import check_lineage_variants as check


def pool(a=0, b=0, c=0):
    return [a, b, c] + [0]*13


def blank():
    return [[pool() for _ in range(9)] for _ in range(6)]


def fixture():
    prior = pool(1000, 1000)
    group = blank()
    group[0] = [
        pool(0, 900), pool(10, 20, 30), pool(10, 910, 1510),
        pool(0, 30), pool(1, 7, 13), pool(2, 14, 6),
        pool(), pool(3, 5, 6), pool(5, 8, 11),
    ]
    group[1][:3] = [pool(), pool(5, 10, 15), pool(1, 2, 3)]
    # G1 refuses each X winner, including the first missed gain. G2 tries
    # and withdraws, learning from W instead of R. Its W correction is absent
    # in the shared G1 context, even though it affects G2's own trajectory.
    base = dict(generate=[0, 0, 0, 0, 1, 0, 0, 0], mass=[100, 0, 0, 0],
                trial=[0]*8, review=[0]*9, gate=[0, 50, 0])
    rules = [
        base,
        dict(base, generate=[0, 0, 0, 0, 1, 0, 0, 1], trial=[0]*7+[1]),
        dict(base, generate=[0, 0, 0, 0, 1, 1, 0, 0], trial=[0]*4+[1, 0, 0, 0], review=[0]*8+[1]),
        dict(base, trial=[0]*7+[1], review=[0]*7+[1, 0]),
        dict(base, mass=[50, 50, 0, 0], trial=[0]*7+[1], review=[0]*8+[1]),
    ]
    paths = [str(p) for p in range(1, 13)]
    histories = {p+"-adaptive": [dict(retained=rule) for rule in rules] for p in paths}
    # The scored pools total (37, 976, 1594) across the first three methods when
    # always using a fixed method. Other methods and the second group pay zero.
    half = (37+976)*200
    references = dict(leader=[37*400, 0], uniform=[(37+976+1594)*25, 0],
                      first=[965*400, 0], history=[66*400, 0], local=[970*400, 0])
    common = {p: [[v, 0] for v in (965*400, 965*400, 984*400, 965*400, half)] for p in paths}
    # R's initial residual changes G3's choice at each later opportunity,
    # even on all-zero pools. The zero group still counts G5's 50/50 offer.
    changed = {p: [0, 0, 17, 0, 36] for p in paths}
    variants = {}
    for name, values in (
        ("no_memory", (37, 53, 37, 53)),
        ("no_generator", (37, 53, 55, 65)),
        ("no_decision", (37, 72, 37, 53)),
        ("no_withdraw", (37, 965, 74, 965)),
    ):
        variants[name] = {p: [[v*400, 0] for v in values] + [[half, 0]] for p in paths}
    scores = dict(reference=references, common=common, changed=changed,
                  variants=variants, groups=2, unit=1440000)
    return prior, [group, blank()], dict(histories=histories), scores


class LineageVariantsTest(TestCase):
    def test_credit_and_counts_without_input_mutation(self):
        inputs = fixture()
        original = deepcopy(inputs)
        result = check.verify(*inputs)
        self.assertEqual(original, inputs)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["online_cells"], 6)
        self.assertEqual(result["reference_cells"], 10)
        self.assertEqual(result["anchor_checks"], 432)
        self.assertEqual(result["common_cells"], 120)
        self.assertEqual(result["matched_portfolios"], 2160)
        self.assertEqual(result["variant_cells"], 480)
        self.assertEqual(result["changed_cells"], 60)

    def test_historical_pseudocount_and_tie_order(self):
        case = blank()
        case[0][:6] = [
            pool(3, 0, 0), pool(1, 2, 3), pool(),
            pool(0, 4, 4), pool(10, 20, 30), pool(),
        ]
        scores = check._references(pool(0, 1, 1), case)
        # Prior breaks ties in favour of 1 then 2, and determines the
        # four pseudo-pools. The historical chooser cannot inspect today's X.
        self.assertEqual(scores["leader"], (2+20)*400)
        self.assertEqual(scores["first"], (1+20)*400)
        self.assertEqual(scores["history"], (2+30)*400)
        self.assertEqual(scores["local"], (1+30)*400)

    def test_reject_wrong_references_variants_and_shared_context(self):
        for name in ("first", "history", "local", "leader", "uniform"):
            args = fixture()
            args[-1]["reference"][name][0] += 1
            with self.assertRaisesRegex(ValueError, "Reference "+name):
                check.verify(*args)
        for name in ("no_memory", "no_decision", "no_generator", "no_withdraw"):
            args = fixture()
            args[-1]["variants"][name]["2"][2][0] += 1
            with self.assertRaisesRegex(ValueError, name):
                check.verify(*args)
        args = fixture()
        args[-1]["changed"]["1"][2] = 4
        with self.assertRaisesRegex(ValueError, "Changed portfolios"):
            check.verify(*args)
        args = fixture()
        args[-1]["common"]["1"][1][0] = 72*400
        with self.assertRaisesRegex(ValueError, "Common portfolios"):
            check.verify(*args)

    def test_malformed_inputs(self):
        for edit in (
            lambda x: x[0].__setitem__(5, False),
            lambda x: x[1][0][1].pop(),
            lambda x: x[1][0][2][0].__setitem__(15, 10001),
            lambda x: x[2]["histories"]["1-adaptive"].pop(),
            lambda x: x[2]["histories"]["1-adaptive"][3]["retained"].update(trial=[0]*7),
            lambda x: x[3].update(unit=360000),
            lambda x: x[3]["changed"].pop("12"),
            lambda x: x[3]["common"]["1"][0].__setitem__(1, False),
            lambda x: x[3]["variants"].pop("no_memory"),
        ):
            inputs = fixture()
            edit(inputs)
            with self.assertRaises(ValueError):
                check.verify(*inputs)
