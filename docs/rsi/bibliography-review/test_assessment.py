"""Synthetic checkpoint diagnostics, including a fully mocked five-round run."""

from copy import deepcopy
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import numpy as np

import assessment as audit
import bank
import checkpoints as cp
import interpretation as interp
import learning as l
import test_experiment as dry
from tally import digest, wire


ARMS = ("linked", "concealed", "reassigned", "fresh")
TAGS = ("prior_fit", "prior_fixed", "default_fit", "default_fixed", "prior_selected")


def gate(blocks):
    """A single complete second-half offer with two evaluation episodes."""
    def entry(x):
        return dict(blocks=x, payoff=[sum(x[:4]) / 4, sum(x[4:]) / 4], loss=[0, 0])
    return {tag: entry(blocks if tag == "prior_fit" else [0] * 8) for tag in TAGS}


def constructed():
    # Every row gets a separate offset so a factor comparison that mixes lines
    # or comparisons that pool installed and submitted programs are detectable.
    rows, paths = [], {}
    scores = {"000": 0, "100": 2, "010": -3, "001": 5, "110": 6,
              "101": -4, "011": 15, "111": -4}
    for kind in ("submitted", "installed"):
        for g in (1, 3, 5):
            for a in (ARMS if g != 1 else ("linked",)):
                for i in range(6):
                    offset = (10 if kind == "installed" else 0) + i + g + ARMS.index(a)
                    factors = {}
                    for code, score in scores.items():
                        key = (kind, g, a, i, code)
                        factors[code] = key
                        paths[key] = [dict(realized=4 * l.UNIT * (offset + score),
                                           prefix=[0] * 4, costs=[0] * 6)]
                    valid = (g, a, i) not in ((3, "fresh", 1), (5, "concealed", 5))
                    gains = [0] * 8
                    pay = [0] * 8
                    if (kind, g, a) == ("submitted", 5, "linked"):
                        gains = [-1] * 8
                        if i == 0:
                            gains[-1] = 95
                        pay = [0, 4, -4, 8, 0, 0, 0, 0]
                    rows.append(dict(generation=g, arm=a, line=i, valid=valid, kind=kind,
                                     common=dict(gains=[v * l.UNIT for v in gains],
                                                 mean=sum(gains) / 8),
                                     actual=dict(realized=offset, forced=0), factors=factors,
                                     line_start=dict(mean=i), gate=gate(pay),
                                     reduced=gate([0, 8, 0, 0] * 2),
                                     initial=gate([0, -4, 0, 0] * 2)))
    return dict(rows=rows, paths=paths)


class Interpretation(unittest.TestCase):
    def test_occurrence_denominator_and_digest_tie(self):
        # Repeated within-question mentions contribute a single occurrence.
        rows = [[2, 3, 3, 1], [], [2, 3, 4], [5]]
        out, modal = interp.concentrate(rows, {2, 4, 9})
        wanted = min((2, 3), key=lambda k: sha256(str(k).encode("ascii")).digest())
        self.assertEqual(modal, wanted)
        self.assertEqual(out, dict(items=5, links=7, repeated=4 / 7, maximum=2 / 7,
                                   concentration=11 / 49, prior=3 / 7))
        self.assertEqual(interp.concentrate([[], []]),
                         (dict(items=0, links=0, repeated=None, maximum=None,
                               concentration=None, prior=None), None))

    def test_three_factor_reference_and_complete_line_filter(self):
        example = constructed()
        expected = {"100": 2, "010": -3, "001": 5, "110": 7,
                    "101": -11, "011": 13, "111": -17}
        for kind in ("submitted", "installed"):
            report = interp.analyze(example, kind)
            self.assertEqual(report["complete_lines"], [0, 2, 3, 4])
            self.assertEqual(len(report["lines"]), 6)
            self.assertEqual(len(report["factorial"]), 8)
            self.assertEqual(len(report["influence"]), 28)
            for cell in report["factorial"]:
                start = (10 if kind == "installed" else 0) + cell["generation"]
                start += ARMS.index(cell["arm"]) + 2.5
                self.assertEqual(cell["effects"], expected)
                self.assertEqual(cell["cells"]["000"], start)
                self.assertEqual(cell["cells"]["111"], start - 4)
            for arm in ARMS:
                self.assertEqual(report["profile"][arm]["1"], report["profile"]["linked"]["1"])
                self.assertEqual(report["alternate_start"][arm]["3"]["update"], 2.5)
                self.assertEqual(report["no_donor"][arm]["3"]["absolute"], 2)
                self.assertEqual(report["single"][arm]["3"]["absolute"], -1)
                for g in ("1", "3", "5"):
                    full = report["profile"][arm][g]["actual"]
                    self.assertEqual(report["complete"][arm][g]["actual"], full - .25)
        for row in example["rows"]:
            if row["generation"] == 1:
                row["valid"] = False
        report = interp.analyze(example, "installed")
        self.assertEqual(report["complete_lines"], [])
        self.assertIsNone(report["complete"])

    def test_delete_one_scored_block_or_one_receiver_without_refitting(self):
        rows = constructed()["rows"]
        before = deepcopy(rows)
        with patch.object(cp.challenge, "compare", side_effect=AssertionError("refit")):
            info = interp.influence(rows, "submitted")
        self.assertEqual(before, rows)
        # Forty-eight units at -1 plus a single +96 shift. Removing one
        # column leaves 42 units and dropping one receiving line leaves 40.
        update = info["update_5"]
        self.assertEqual(update["value"], 1)
        for key, high in (("block", 9 / 7), ("line", 1.4)):
            self.assertEqual(update[key]["low"], -1)
            self.assertAlmostEqual(update[key]["high"], high)
            self.assertEqual(update[key]["largest"], 2)
            self.assertTrue(update[key]["unstable"])
        for key in ("calibration_5", "absolute_5", "over_default_5"):
            self.assertEqual(info[key]["value"], 1)
            self.assertEqual(info[key]["line"], dict(low=1, high=1, largest=0, unstable=False))
            self.assertEqual(info[key]["block"]["low"], 0)
            self.assertAlmostEqual(info[key]["block"]["high"], 12 / 7)
            self.assertTrue(info[key]["block"]["unstable"])
        with self.assertRaisesRegex(ValueError, "window size"):
            interp.leave_block(rows[0], 8)
        rows[0]["gate"]["prior_fit"]["blocks"].pop()
        with self.assertRaisesRegex(ValueError, "window size"):
            interp.leave_block(rows[0], 0)

    def test_fixed_action_paths_pay_only_reached_stages(self):
        def trajectory(actions):
            entries = []
            for j in actions:
                stages = [99, 3, -2, 5]
                entries.append(dict(action=j, costs=[0] * 6,
                                    prefix=[z * l.UNIT for z in stages],
                                    realized=sum(stages[1:j + 1]) * l.UNIT))
            return {name: entries for name in TAGS}

        result = cp.gate_effects([(trajectory([0, 1]), .25), (trajectory([2, 3]), .75)],
                                 by_block=True)
        for value in result.values():
            self.assertEqual(value["blocks"], [0, 2.25, -1.5, 0, 0, 3, -1.5, 3.75])
            self.assertEqual(value["payoff"], [.75 / 4, 5.25 / 4])


class Assessment(unittest.TestCase):
    def setUp(self):
        dry.Integration.setUp(self)
        root = self.vault
        # This run uses a temporary template and the fake writer from the dry run.
        prompt = root / "stub"
        prompt.write_bytes(b"synthetic")
        self.enterContext(patch.multiple(dry.w, PROMPT=prompt, TEXT=digest(b"synthetic")))
        previous = list(range(5, 31))
        mask = dry.store(root / "masks.json", dict(previous=previous, excluded=[], probes=[]))
        self.enterContext(patch.object(dry.rel, "MASK", mask))
        self.enterContext(patch.multiple(audit.exposure, MASK=mask, BLIND=dry.rel.BLIND))
        # Stage an independent synthetic bank with at most four recommendations.
        filtered = root / "sensitivity"
        filtered.mkdir()
        index = {}
        for path in (root / "numeric").glob("*.bin"):
            raw = path.read_bytes()
            table = bank.decode(raw, digest(raw))
            keep = [i for i, item in enumerate(table.items) if item < 5]
            items = tuple(table.items[i] for i in keep)
            reduced = bank.encode(bank.f.Table(items, table.raw[keep, :]))
            (filtered / path.name).write_bytes(reduced)
            index[path.stem] = digest(reduced)
        pin = dry.store(filtered / "index.json", index)
        lock = dry.store(filtered / "summary.json", dict(manifest=pin, blind=dry.rel.BLIND,
                                                       mask=mask))
        self.enterContext(patch.object(audit, "PREVIOUS", lock))

    def test_early_rejection_and_all_three_frozen_conditions(self):
        root = self.vault
        with patch.object(audit, "labels", side_effect=AssertionError("early outcome access")):
            with self.assertRaises(ValueError):
                audit.evaluate(root)
            for g in range(1, 6):
                dry.tr.advance(root, g - 1, next_live=True)
                dry.rel.isolate(root, g, False)
                dry.ev.evaluate(root, g)
                if g == 5:
                    with self.assertRaises(ValueError):
                        audit.evaluate(root)
                stamp = digest((root / f"closed-{g}.json").read_bytes())
                dry.store(root / f"verified-{g}.json", dict(stamp=stamp))
        self.assertFalse((root / "diagnostic-report.json").exists())
        self.assertFalse((root / "scoring" / "diagnostic.json").exists())
        self.assertEqual(self.calls.call_count, 102)
        dry.rel.isolate(root, 5, True)
        with self.assertRaisesRegex(ValueError, "projection authority"):
            audit.labels(root, "diagnostic", "wrong")
        with patch.object(audit.baselines, "fit", wraps=audit.baselines.fit) as refit:
            out = audit.evaluate(root)
        self.assertEqual(refit.call_count, 1)
        self.assertEqual(self.calls.call_count, 102)
        self.assertEqual((root / "diagnostic-report.json").read_bytes(), wire(out))
        self.assertEqual(out["exposure"], audit.PREVIOUS)
        self.assertEqual(set(out["conditions"]), {"original", "popularity", "prior_removed"})
        for name, condition in out["conditions"].items():
            raw = (root / f"contrasts-{name}.json").read_bytes()
            self.assertEqual(digest(raw), condition["counterfactuals"])
            self.assertEqual(len(json.loads(raw)["rows"]), 108)
            for kind in ("submitted", "installed"):
                result = condition[kind]
                self.assertEqual(result["complete_lines"], list(range(6)))
                self.assertEqual(result["complete"], result["profile"])
                self.assertEqual(len(result["contrasts"]), 28)
                self.assertEqual(len(result["factorial"]), 8)
                for arm in ARMS:
                    self.assertEqual(result["profile"][arm]["1"], result["profile"]["linked"]["1"])
        self.check_concentration(out)
        self.check_conditions(out["conditions"])

    def check_concentration(self, out):
        root = self.vault
        _, _, panels = dry.rel.inputs(root)
        earlier = set()
        total = []
        for name in ("fit", *dry.rel.PANELS, "diagnostic"):
            answers = json.loads((root / "scoring" / (name + ".json")).read_bytes())
            rows = [answers[str(k)] for b in panels[name] for k in b]
            hidden = [k for row in rows for k in row]
            info = out["overlap"][name]
            self.assertEqual(info["items"], len(set(hidden)))
            self.assertEqual(info["links"], len(hidden))
            self.assertEqual(info["prior"], sum(k in earlier for k in hidden) / len(hidden))
            earlier.update(hidden)
            total += hidden
        self.assertEqual(out["overlap"]["all"]["links"], len(total))
        seen = {k for row in rows[:8] for k in row}
        second = [k for row in rows[8:] for k in row]
        self.assertEqual(out["overlap"]["second_half"]["prior"],
                         sum(k in seen for k in second) / len(second))

    def check_conditions(self, conditions):
        main, pop, alt = [conditions[k] for k in ("original", "popularity", "prior_removed")]
        self.assertEqual(main["reference"], pop["reference"])
        self.assertIsNone(pop["alternative"])
        answers = json.loads((self.vault / "scoring" / "diagnostic.json").read_bytes())
        ordered = dry.rel.inputs(self.vault)[2]["diagnostic"]
        counts = {k: sum(k in q for q in answers.values()) for k in range(1, 21)}
        modal = min(counts, key=lambda k: (-counts[k], sha256(str(k).encode()).digest()))
        self.assertGreater(counts[modal], 0)
        self.assertEqual(sum(row["excluded_credit"] for row in pop["blocks"]), counts[modal])
        for j, (base, edited, masked) in enumerate(zip(main["blocks"], pop["blocks"],
                                                       alt["blocks"], strict=True)):
            answer = answers[str(ordered[j][0])]
            for key in ("questions", "available", "hidden", "empty_hidden", "ties"):
                self.assertEqual(base[key], edited[key])
            self.assertEqual(edited["excluded_credit"], int(modal in answer))
            self.assertEqual(edited["reachable"], base["reachable"] - int(modal in answer))
            self.assertEqual(masked["hidden"], sum(k < 5 for k in answer))
            self.assertEqual(masked["empty_hidden"], int(not masked["hidden"]))
            self.assertLess(masked["available"], 5)
            self.assertEqual(masked["raw"], [masked["hidden"]] * 15)
        aux = alt["alternative"]
        self.assertEqual(len(aux["slopes"]), 3)
        self.assertEqual(len(aux["fit"]), 2)
        self.assertEqual(aux["previous_reference"], main["reference"])
        self.assertEqual(aux["previous_hits"], sum(b["hidden"] for b in alt["blocks"]))


class SeparateHistories(unittest.TestCase):
    def test_overlap_calendars_and_diagnostic_halves_have_distinct_histories(self):
        panels = {name: [[1]] for name in ("fit", *dry.rel.PANELS)}
        panels["diagnostic"] = [[1], [2]]
        projections = {name: {"1": [3, 4]} for name in dry.rel.PANELS}
        projections["fit"] = {"1": [1]}
        projections["diagnostic"] = {"1": [1, 2], "2": [2, 3, 4]}
        with patch.object(audit.tr, "permissions", return_value="fake"), \
                patch.object(audit, "labels", side_effect=lambda _, name, gate: projections[name]):
            out, most = audit.overlap(None, panels, "test")
        self.assertEqual(most, 2)
        self.assertEqual(out[dry.rel.PANELS[0]]["prior"], 0)
        self.assertEqual(out[dry.rel.PANELS[1]]["prior"], 1)
        self.assertEqual(out["all"]["links"], 16)
        self.assertEqual(out["diagnostic"]["prior"], 3 / 5)
        self.assertEqual(out["second_half"]["prior"], 1 / 3)

    def test_ridge_refit_selects_on_fit_even_if_diagnostic_rewards_original(self):
        matrix = np.zeros((6, 12), dtype=np.int64)
        matrix[:5, 0] = 10
        matrix[1:, 1] = 10
        table = bank.f.Table(tuple(range(1, 7)), matrix)
        old = dict(reference=12, slopes=[[0, 1000] + [0] * 10] * 3)
        fit, held = frozenset({1}), frozenset({6})

        def projected(vault, name, answers, pin, prior):
            self.assertEqual(answers, fit if name == "fit" else held)
            self.assertEqual((pin, prior), ("stub", {7}))
            yield 0, table, answers

        self.enterContext(patch.object(audit, "PREVIOUS", "stub"))
        self.enterContext(patch.object(audit.tr, "permissions", return_value="fake"))
        self.enterContext(patch.object(audit, "labels", side_effect=[fit, held]))
        self.enterContext(patch.object(audit.exposure, "masked", return_value=({7}, None)))
        self.enterContext(patch.object(audit.exposure, "examples", side_effect=projected))
        self.enterContext(patch.object(audit.ev, "examples", return_value=[(0, table, held)]))
        main, pop, alt = list(audit.conditions(None, "test", 6, old))
        self.assertEqual([q[0] for q in (main, pop, alt)],
                         ["original", "popularity", "prior_removed"])
        self.assertEqual([q[2] for q in (main, pop, alt)], [12, 12, 0])
        self.assertEqual([q[1][0][0][0].hit for q in (main, pop, alt)], [1, 0, 0])
        self.assertEqual(pop[1][1][0]["hidden"], 1)
        self.assertEqual(pop[1][1][0]["empty_hidden"], 0)
        self.assertEqual(pop[1][1][0]["excluded_credit"], 1)
        self.assertEqual(alt[3]["previous_hits"], 1)
        self.assertEqual(alt[3]["fit"][0]["raw"][:2], [1, 0])
        self.assertEqual(alt[1][1][0]["raw"][:2], [0, 1])
        self.assertNotEqual(old["slopes"], alt[3]["slopes"])
