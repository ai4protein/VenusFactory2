"""Manual synthetic controls for comparing historical learners with new offers."""
from hashlib import sha256
from unittest import TestCase

from scripts.evidence_lab import check_operator_supervision as check


ACTIONS = ("reject", "accept", "rollback")
OFFERS = ("paired", "mixed", "pooled")
EMPTY = dict.fromkeys(ACTIONS)
RULE = {a: [1, 100, 1000, 20, 0, 0] for a in ACTIONS}
ZERO = [(0, 0, 0)]*3
# + and - calibration cases have the same magnitude for each action's
# potential correction. For the third test packet, the first trial ends on a tie.
POS = [(0, 1000, 1000), (1000, 0, -2000), (1000, -1000, 2000)]
NEG = [(0, -2000, 1000), (1000, 0, 2000), (1000, -1000, -2000)]
EXTRA = [(-1000, 1000, -1000), (1000, 1000, 0), (1000, -1000, 0)]


def histories():
    data = {}
    for p in range(1, 13):
        parent = EMPTY
        track = data[str(p)] = []
        for g in range(1, 6):
            dead = p == 12
            candidate = None if dead else RULE
            selected = EMPTY if dead else RULE
            track.append(dict(before=parent, proposal=candidate, retained=selected,
                              error="timeout" if dead else None,
                              action="failed" if dead else "initialize" if g == 1 else "reject",
                              old=[{"loss": 0}]*3, trial=[{"loss": 0}]*3, savings=[0, 0, 0],
                              slot=f"g{g}-p{p}"))
            parent = selected
    return data


def costs():
    result = {k: {} for k in (*OFFERS, "parent", "empirical")}
    for i in range(1, 61):
        bucket = (i-1)//12
        pattern = (POS, NEG, POS, NEG, EXTRA)[bucket]
        prior = -1000 if bucket in (1, 3) else 1000
        result["parent"][str(i)] = [5000]*202
        result["empirical"][str(i)] = [4000]*202
        for method, values in zip(OFFERS, pattern):
            calibration = list(values)*10 if i <= 24 else [333]*30
            assessment = [777]*150 if i <= 24 else list(values)*49+[0]*3
            differences = [prior]*20+calibration+assessment+[4000, -4000]
            result[method][str(i)] = [5000-x for x in differences]
    return result


def expected(path):
    switched = {}
    for key in ACTIONS:
        # Independently count signs reassigned to each of the two cells.
        prefix = f"vf-operator-permute-v1|{path}|{key}|"
        order = sorted(range(240), key=lambda j: sha256((prefix+str(j)).encode()).hexdigest())
        switched[key] = [sum(j < 120 for j in subset) > 60 for subset in (order[:120], order[120:])]

    def score(mode, g, empty):
        code = ""
        gap = 0
        for k, pattern in enumerate((POS, NEG, EXTRA)):
            positive = k != 1
            for x, y, z in (ZERO if empty else pattern):
                b, c = x > 0, x > 0 and x+y > 0
                key = "reject" if not b else "accept" if c else "rollback"
                if mode == "prior20":
                    adjustment = 120 if positive else -120
                    b = x/160+adjustment > 0
                    c = b and (x+y)/160+adjustment > 0
                elif mode in ("all", "none"):
                    b = c = mode == "all"
                elif mode == "empirical" or (mode != "empty" and g and path != "12"):
                    change = switched[key][int(not positive)] if mode in (key, "shuffled") else positive
                    if change and not b:
                        b, c = True, x+y > 0
                    elif change:
                        c = not c
                code += "A" if c else "W" if b else "R"
                gain = b*y+c*z
                gap += max(0, y, y+z)-gain
        return code, gap/160/200/9

    return score


def archive():
    modes = ("aligned", "shuffled", *ACTIONS, "empty", "empirical", "prior20", "all", "none")
    levels, choices = {k: {} for k in modes}, {k: {} for k in modes}
    for p in map(str, range(1, 13)):
        score = expected(p)
        for mode in modes:
            levels[mode][p], choices[mode][p] = [], []
            for g in range(6):
                code, loss = score(mode, g, False)
                last, rest = score(mode, g, True)
                levels[mode][p].append([loss]*49+[rest])
                choices[mode][p].append([code]*49+[last])
    return histories(), costs(), levels, choices


class VerificationTests(TestCase):
    def test_all_cells_and_support(self):
        inputs = archive()
        summary = check.verify(*inputs)
        self.assertEqual((summary["groups"], summary["triples"], summary["unused"]), (202, 50, 2))
        self.assertEqual(summary["adaptation"], 720)
        self.assertEqual(summary["verified_choices"], 324000)
        self.assertEqual(summary["verified_losses"], 36000)
        self.assertEqual(summary["support"], {k+"_"+s: 49 for k in ACTIONS for s in ("positive", "negative")})
        self.assertEqual(set(summary["action_counts"]), set("RAW"))

    def test_prior_rounding_and_separation(self):
        data = costs()
        # Sums of the first twenty differences give 2.5, -3.5 and 3.5 bp.
        for k, total in zip(OFFERS, (8000, -11200, 11200)):
            data[k]["1"][:20] = [5000-total//20]*20
        _, learn, test = check._episodes(data)
        self.assertEqual(learn[:30], [(2, *POS[0])]*10+[(-4, *POS[1])]*10+[(4, *POS[2])]*10)
        self.assertEqual(test["1"][0], [(6, *v) for v in POS]+[(-6, *v) for v in NEG]+[(6, *v) for v in EXTRA])
        self.assertEqual(len(test["12"]), 50)
        self.assertTrue(all(v[1:] == (0, 0, 0) for v in test["12"][-1]))
        data["paired"]["1"][50] = 0
        data["pooled"]["25"][25] = 0
        data["mixed"]["60"][-1] = 1
        self.assertEqual(check._episodes(data)[1:], (learn, test))

    def test_fractional_units_and_feasible_cost(self):
        spec = check._scale([8, 33, 1000, 1, 6, 1])
        self.assertEqual(spec, (8, 33, 160000, 1, 960, 1))
        case = (0, 0, -1000, 2000)
        self.assertEqual(check._regret(case, "R"), 1000)
        self.assertEqual(check._regret(case, "W"), 2000)
        self.assertEqual(check._regret(case, "A"), 0)
        self.assertEqual(check._action("prior20", None, (1, -3200, 5000, 0)), "R")
        self.assertEqual(check._action("prior20", None, (1, -3000, -200, 999)), "W")
        self.assertEqual(check._action("prior20", None, (1, -3000, -199, -999)), "A")

    def test_detects_changed_action_even_at_equal_regret(self):
        h, data, levels, choices = archive()
        choices["aligned"]["1"][0][-1] = "A"*9
        with self.assertRaisesRegex(ValueError, "Decision mismatch"):
            check.verify(h, data, levels, choices)

    def test_detects_changed_cost_and_wrong_initialization(self):
        h, data, levels, choices = archive()
        levels["aligned"]["1"][0][0] += 1e-6
        with self.assertRaisesRegex(ValueError, "Regret mismatch"):
            check.verify(h, data, levels, choices)
        h["12"][0]["retained"] = RULE
        with self.assertRaisesRegex(ValueError, "Incorrect inheritance"):
            check.verify(h, data, levels, choices)

    def test_rejects_corrupt_input(self):
        for bad in (5000.0, False, -1, 1600001):
            data = costs()
            data["paired"]["1"][3] = bad
            with self.assertRaisesRegex(ValueError, "Invalid raw"):
                check._episodes(data)
        for key in ("parent", "empirical"):
            data = costs()
            data[key]["60"][0] += 1000
            with self.assertRaisesRegex(ValueError, "changed"):
                check._episodes(data)
        data = costs()
        for panel in data.values():
            for row in panel.values():
                del row[199:]
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            check._episodes(data)
