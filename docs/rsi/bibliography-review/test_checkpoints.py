"""Synthetic checks for common starts, frozen gates and paired contrasts."""

from copy import deepcopy
from itertools import product
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import checkpoints as cp
import episodes
import learning as l


ARMS = ("linked", "concealed", "reassigned", "fresh")
TAGS = ("prior_fit", "prior_fixed", "default_fit", "default_fixed", "prior_selected")
FIRST = dict(l.START, base=[95] + [0] * 11, pairs=[[0, 0, 1]])
LATER = dict(l.START, base=[0, 100] + [0] * 10, pairs=[[1, 1, 2]],
             update=["pos", "mean", ["add", 80, "n"], 0],
             review=[[2], [1, 2], [1, 1, 2]], cuts=[20, 2, -2], penalty=[3, 4, 5])


def history():
    # G1 is shared. Line 0 installs the reference again at G2 and never
    # installs its G3 proposal. Only line 1 supplies useful external ranks.
    rows = []
    for g in range(1, 6):
        year = {}
        for arm in ARMS:
            year[arm] = []
            for i in range(6):
                p = installed = l.START
                if i == 0 and g == 1:
                    p = installed = FIRST
                if i == 0 and arm == "linked" and g in (3, 5):
                    p = LATER if g == 3 else None
                if i == 1 and g in (3, 5):
                    p = LATER
                year[arm].append(dict(program=p, installed=l.fingerprint(installed)))
        rows.append(year)
    return rows


def panel(reverse=False):
    # Four items always survive. Row 0 beats row 5 on the count feature
    # but loses once column 1 has weight 82. All other columns tie.
    x = np.zeros((6, 12), dtype=np.int16)
    x[1:5, :2] = 1000
    x[0, 0] = 700
    x[5, 1] = 1000
    blocks = []
    for j in range(16):
        baseline = int(reverse and j >= 8)
        y = np.zeros(6, dtype=np.int16)
        y[0 if baseline else 5] = 1
        solo = (baseline, 1 - baseline) + (baseline,) * 10
        blocks.append([episodes.Query(x, y, baseline, solo)])
    return blocks


def pick(out, g, kind):
    return next(r for r in out["rows"] if (r["generation"], r["kind"], r["line"], r["arm"])
                == (g, kind, 0, "linked"))


class Checkpoints(TestCase):
    def test_factorial_exchange(self):
        before = deepcopy((FIRST, LATER))
        for bits in product((0, 1), repeat=3):
            out = cp.assemble(FIRST, LATER, bits)
            for bit, keys in zip(bits, (("base", "pairs"), ("update",),
                                        ("review", "cuts", "penalty")), strict=True):
                for k in keys:
                    self.assertEqual(out[k], before[bit][k])
        self.assertEqual((FIRST, LATER), before)
        for bad in ((0, 1), (1, 2, 0), (1, 0, 1, 0)):
            with self.assertRaises(ValueError):
                cp.assemble(FIRST, LATER, bad)

    def test_checkpoint_integrity_and_fallback(self):
        rows = history()
        versions = cp.frozen_programs(rows)
        self.assertEqual(len(versions), 3 * 4 * 6)
        self.assertEqual(versions[3, "linked", 0], (LATER, l.START, True))
        self.assertEqual(versions[5, "linked", 0], (l.START, l.START, False))
        with self.assertRaises(ValueError):
            cp.frozen_programs(rows[:-1])
        rows[0]["fresh"][2]["program"] = FIRST
        with self.assertRaisesRegex(ValueError, "different G1"):
            cp.frozen_programs(rows)
        rows = history()
        rows[1]["fresh"][2]["installed"] = l.fingerprint(LATER)
        with self.assertRaisesRegex(ValueError, "unknown installed"):
            cp.frozen_programs(rows)

    def test_installation_must_follow_own_line_and_arm(self):
        # A valid submission may persist across generations where it is not
        # proposed again, including a missing submission at a checkpoint.
        rows = history()
        rows[1]["linked"][3]["program"] = FIRST
        for year in rows[1:]:
            year["linked"][3]["installed"] = l.fingerprint(FIRST)
        rows[2]["linked"][3]["program"] = None
        self.assertEqual(cp.frozen_programs(rows)[3, "linked", 3], (l.START, FIRST, False))
        # The fingerprint exists, but each proposed installation below would
        # bypass the local incumbent and this generation's actual submission.
        for arm, line, g in (("linked", 4, 2), ("fresh", 3, 3), ("linked", 0, 4)):
            with self.subTest(arm=arm, line=line, g=g):
                forged = deepcopy(rows)
                forged[g - 1][arm][line]["installed"] = l.fingerprint(FIRST)
                with self.assertRaises(ValueError):
                    cp.frozen_programs(forged)
        # A rejected G3 proposal must not appear at G5 without resubmission.
        rows[4]["linked"][0]["installed"] = l.fingerprint(LATER)
        with self.assertRaises(ValueError):
            cp.frozen_programs(rows)

    def test_no_self_or_feeder_and_equal_mass_even_with_duplicate_programs(self):
        versions = {(g, a, i): ((g, a, i), "installed", True)
                    for g in (1, 3, 5) for a in ARMS for i in range(6)}
        for line in range(6):
            for reduced in (False, True):
                sources = set(range(6)) - {line}
                if reduced:
                    sources.remove((line + 1) % 6)
                items = list(cp.offers(versions, line, reduced))
                expected = {(g, a, i): 1 / (len(sources) * (3 if g == 1 else 12))
                            for i in sources for g in (1, 3, 5)
                            for a in (ARMS[:1] if g == 1 else ARMS)}
                self.assertEqual(len(items), 36 if reduced else 45)
                self.assertEqual(dict(items), expected)
        # Retain the G5 missing slot and every identical reference.
        offers = list(cp.offers(cp.frozen_programs(history()), 5))
        self.assertEqual(sum(p == l.START for p, _ in offers), 35)
        self.assertAlmostEqual(sum(w for p, w in offers if p == LATER), 9 / 60)

    def test_update_applied_once_without_transplanting_other_modules(self):
        prefix = episodes.lower(panel(), FIRST, adapt=False, relearn=False)[:2]
        shared = cp.prior_history(prefix)
        with patch.object(l, "weights", wraps=l.weights) as weights:
            updated = cp.once(LATER, FIRST, shared)
            weights.assert_called_once_with(dict(FIRST, update=LATER["update"]), shared)
        self.assertEqual(updated, dict(FIRST, base=[95, 82] + [0] * 10))
        prefix[0]["action"] = 3
        with self.assertRaisesRegex(ValueError, "default behavior"):
            cp.prior_history(prefix)

    def test_end_to_end_prefix_isolation_and_actual_installation(self):
        plus = cp.experiment(panel(), history())
        minus = cp.experiment(panel(True), history())
        self.assertEqual((plus["episodes"], plus["width"]), (4, 1))
        self.assertEqual(len(plus["rows"]), 108)
        sub = pick(plus, 3, "submitted")
        kept = pick(plus, 3, "installed")
        self.assertEqual(sub["program"], l.fingerprint(LATER))
        self.assertEqual(kept["program"], l.fingerprint(l.START))
        self.assertFalse(pick(plus, 5, "submitted")["valid"])
        self.assertEqual(kept["common"]["mean"], 0)
        self.assertEqual(kept["actual"], dict(forced=0, realized=0, loss=0))
        self.assertEqual(sub["actual"]["forced"], 20)
        self.assertEqual(len(set(sub["factors"].values())), 8)
        for name, pid in sub["factors"].items():
            self.assertEqual(plus["programs"][pid],
                             cp.assemble(FIRST, LATER, tuple(map(int, name))))
            self.assertIn(pid, plus["paths"])
        for tag, start, w in (("common", l.START, 100), ("line_start", FIRST, 95)):
            after = dict(start, base=[w, 82] + [0] * 10)
            for out, sign in ((plus, 1), (minus, -1)):
                score = pick(out, 3, "submitted")[tag]
                self.assertEqual(score, dict(before=l.fingerprint(start),
                                             after=l.fingerprint(after),
                                             gains=[sign * 20 * l.UNIT] * 8,
                                             mean=sign * 20))
                self.assertEqual([r["weights"] for r in out["paths"][score["after"]]],
                                 [after["base"]] * 4)
        # Only the feeder contributes, at two of three checkpoints.
        # Its gross gain of 20 is realized on 3 of every 4 scheduled stages.
        for row in (sub, kept):
            self.assertEqual(row["gate"]["default_fixed"]["payoff"], [2, 2])
            self.assertEqual(row["reduced"]["default_fixed"]["payoff"], [0, 0])
            self.assertEqual(row["initial"]["default_fixed"]["payoff"], [0, 0])
        self.assertEqual(sub["gate"]["prior_fixed"]["payoff"], [0, 0])
        self.assertEqual(kept["gate"]["prior_fixed"]["payoff"], [2, 2])

    def test_weighted_episode_units_and_regret(self):
        def fixture(k):
            return {tag: [dict(realized=t * k * l.UNIT, costs=[l.UNIT] * 6)
                          for t in (i, -i)] for i, tag in enumerate(TAGS, 1)}

        out = cp.gate_effects([(fixture(4), .25), (fixture(12), .75)])
        for i, tag in enumerate(TAGS, 1):
            self.assertEqual(out[tag], dict(payoff=[2.5 * i, -2.5 * i], loss=[1.5, 1.5]))
        with self.assertRaisesRegex(ValueError, "offer weights"):
            cp.gate_effects([(fixture(4), .75)])
        path = [dict(prefix=[l.UNIT] * 4, realized=2 * l.UNIT, costs=[0] * 6),
                dict(prefix=[-2 * l.UNIT] * 4, realized=-l.UNIT, costs=[l.UNIT] * 6)]
        self.assertEqual(cp.moments(path), dict(forced=-.5, realized=.125, loss=.75))


def mock_row(g, arm, line, z, kind="submitted"):
    def gate(x):
        return dict(prior_fit=dict(payoff=[9 + 3 * x, 11 + 3 * x], loss=[4, 10]),
                    prior_fixed=dict(payoff=[8 + x, 12 + x]),
                    default_fit=dict(payoff=[10, 20]),
                    default_fixed=dict(payoff=[1, 2]),
                    prior_selected=dict(payoff=[7, 11]))
    return dict(generation=g, arm=arm, line=line, kind=kind,
                gate=gate(z), reduced=gate(-z), common=dict(mean=2 + z),
                line_start=dict(mean=-z), actual=dict(realized=-4, forced=8))


class Contrasts(TestCase):
    def test_indicators_respect_matched_prior_and_sensitivity_inputs(self):
        row = mock_row(3, "linked", 2, 3)
        self.assertEqual(cp.indicators(row),
                         dict(update=5, calibration=6, absolute=19, over_default=4,
                              prior=13, default=15, loss=7, actual=-4, forced=8, selected=9))
        self.assertEqual(cp.indicators(row, "reduced", "line_start"),
                         dict(update=-3, calibration=-6, absolute=1, over_default=-14,
                              prior=7, default=15, loss=7, actual=-4, forced=8, selected=9))

    def test_all_28_signed_contrasts_and_shared_initial(self):
        shifts = {"linked": (3, 2), "concealed": (1, -2),
                  "reassigned": (-1, 2), "fresh": (0, 5)}
        rows = []
        for line in range(6):
            rows.append(mock_row(1, "linked", line, line))
            for arm, (third, fifth) in shifts.items():
                rows.append(mock_row(3, arm, line, line + third))
                rows.append(mock_row(5, arm, line, line + fifth))
        rows.extend([dict(r, kind="installed", common=dict(mean=-10)) for r in rows])
        profiles = cp.profile(rows[::-1])
        for arm in ARMS:
            self.assertEqual(profiles[arm]["1"]["update"], 4.5)
        self.assertEqual(cp.profile(rows, lines=(0, 2))["linked"]["3"]["update"], 6)
        self.assertEqual(cp.profile(rows, kind="installed")["linked"]["5"]["update"], -10)
        with self.assertRaisesRegex(ValueError, "checkpoint duplicate"):
            cp.profile(rows + rows[:1])
        # Signed changes in z, independently tabulated from the four paths.
        changes = {"1_3": 3, "1_3_vs_concealed": 2, "1_3_vs_reassigned": 4,
                   "1_3_vs_fresh": 3, "3_5": -1, "3_5_vs_concealed": 2,
                   "3_5_vs_reassigned": -4, "3_5_vs_fresh": -6}
        expected = {f"{name}_{suffix}": scale * change
                    for name, scale in (("update", 1), ("calibration", 2), ("absolute", 3))
                    for suffix, change in changes.items()}
        expected.update(update_5=6.5, calibration_5=9, absolute_5=23.5, over_default_5=8.5)
        self.assertEqual(len(expected), 28)
        self.assertEqual(cp.contrasts(profiles), expected)
