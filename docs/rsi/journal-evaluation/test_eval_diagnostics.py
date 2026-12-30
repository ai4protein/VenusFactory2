"""Check sign conventions, denominators and correctly retained opportunities."""

import unittest
from collections import Counter
from eval_inputs import ARMS, BLOCKS, study
from eval_examples import simulation
from eval_fixture import make_author
import eval_diagnostics as audit
import eval_errors as errors
import eval_mechanisms as mechanisms
import eval_paths as paths
import eval_resources as resources
import eval_scores as scores
from transport import digest, pack


class LocalTests(unittest.TestCase):
    def test_distinguish_opportunities_and_regret(self):
        den = scores.SLOT_DEN
        y = {0: 40_000_000, 1: 40_000_000 + den // 200, 2: 40_000_000 + den // 200 - 1}
        counts, values = errors.local(y, 0, den)
        self.assertEqual(counts["any_missed_both"], 1)
        self.assertEqual(counts["material_missed_both"], 0)
        self.assertEqual(counts["material_missed_install"], 1)
        self.assertEqual(counts["material_missed_return"], 0)
        self.assertEqual(values["material_regret_keep"], den // 200)
        c, _ = errors.local(y, 2, den)
        self.assertEqual(c["any_error_restore"], 1)
        self.assertEqual(c["any_harm_restore"], 0)
        self.assertEqual(c["material_error_restore"], 0)
        bad, y2 = errors.local({0: den, 1: 100, 2: 0}, 2, den)
        self.assertEqual(bad["material_harm_restore"], 1)
        self.assertEqual(y2["material_loss_restore"], den)
        self.assertEqual(y2["gain"], -den)

    def test_keep_and_decline_cases(self):
        y = [(9, 11, 10), (8, 10, 9), (2, 1, 3)]
        choices = (0, 1, 0)
        self.assertEqual(mechanisms.aim_value("decline", {}, choices, y), -3)
        self.assertEqual(mechanisms.aim_value("restore", {}, choices, y), 0)
        self.assertEqual(mechanisms.aim_value("install", {}, choices, y), 0)
        self.assertEqual(mechanisms.aim_value("learning", dict(adapted=5, cold=8), choices, y), -3)
        c, y = errors.local({0: 0}, 0, scores.DEN, None, "failed")
        self.assertEqual(c["slots"], 1)
        self.assertEqual(c["opportunities"], 0)
        self.assertEqual(c["best_tie"], 0)
        self.assertEqual(y["regret"], 0)

    def test_symmetric_components(self):
        self.assertEqual(
            mechanisms.split(3, 7, 5, 6),
            dict(
                total=3,
                first_update=4,
                first_choice=2,
                interaction=-3,
                twice_update=5,
                twice_choice=1,
            ),
        )
        result = mechanisms.split(-10, -9, 10, -11)
        self.assertEqual(result["twice_choice"] + result["twice_update"], -2)

    def test_meter_nulls(self):
        y = resources.quantitative([2, None, 7])
        self.assertEqual(y["measured_only"], 9)
        self.assertEqual(y["median"], [9, 2])
        self.assertIsNone(y["total"])
        self.assertIsNone(resources.quantitative([None])["measured_only"])
        self.assertEqual(resources.quantitative([0])["total"], 0)

    def test_fifth_counts_even_if_excluded(self):
        source = {}
        for phase in ("transfer", "successor"):
            rows = []
            for batch in study.design.schedule(phase):
                for b, a, g in batch:
                    case = study.design.case(phase, b, a, g)
                    ok = g != 5 or a != "matched"
                    rows.append(
                        dict(
                            case=case,
                            receipt_digest=digest(pack(case)),
                            usage=dict.fromkeys(study.delivery.COUNTS, 10 if ok else None),
                            cost_usd=None,
                            total_source="reported" if ok else "unknown",
                            status="valid" if ok else "failed_delivery",
                            requested=study.delivery.RUNTIME,
                            effort=study.delivery.EFFORT,
                            deadline=1200,
                            observed_model=False,
                            observed_effort=False,
                            version="synthetic",
                            issues=[] if ok else ["timeout"],
                            reconnections=0,
                            seconds=5,
                        )
                    )
            source[phase] = rows
        result = resources.report(source, 4)
        self.assertEqual(len(result["failed"]), 8)
        self.assertEqual(result["groups"]["analyzed"]["slots"], 96)
        self.assertEqual(result["groups"]["all"]["slots"], 120)
        self.assertIsNone(result["groups"]["all"]["usage"]["total_tokens"]["total"])
        self.assertEqual(result["groups"]["all"]["usage"]["total_tokens"]["measured_only"], 1120)

    def test_truth_labels_by_active_version(self):
        for scope, flat in ((4, False), (5, True), (5, False)):
            evidence, menus, entries, ratings, truth = simulation(scope, flat)
            targets = evidence.targets
            books = {j: scores.prices(menus[j], truth[j]) for j in targets}
            writers = {(b, a): make_author(scope, a) for b in BLOCKS for a in ARMS}
            stats = audit.Audit(targets, writers, scope)
            logs = []
            counts = {}
            for b in BLOCKS:
                for j in targets:
                    verdict, points = scores.component(books[j], entries[j], ratings[j], scope)
                    stats.add(b, books[j], entries[j], ratings[j], verdict, points)
                for a in ARMS:
                    logs.append(
                        dict(
                            block=b,
                            arm=a,
                            drops={k: [[[], []]] * 4 for k in ("install", "keep", "restore")},
                        )
                    )
                    counts[b, a] = {}
                    if scope == 5:
                        for j in targets:
                            item = entries[j][a]["fifth"]["fresh"]
                            n = audit.exercise(item)
                            by_arm = {k: n["changes_" + k] for k in ARMS}
                            counts[b, a][j] = dict(
                                exposed=n["exposed"],
                                legal=n["legal"],
                                restore=n["restore"],
                                differs=by_arm,
                                bound=n["exposed"] * by_arm[a],
                            )
            auth = paths.summarize_audit(counts, scope, targets)
            prior = dict(scope=scope, blocks=8, components=3, fifth=auth)
            output = stats.summarize(books, prior, logs)
            self.assertEqual(len(output["claims"]), 24 * scope)
            for declaration in output["claims"]:
                info = declaration["statistics"]
                if not declaration["valid"]:
                    self.assertEqual(info["native_failed"], 3)
                elif not declaration["changed"]:
                    self.assertFalse(declaration["direction_supported"])
            levels = output["terminal_errors"]
            self.assertEqual(len(levels), 3 * (4 * scope + 3))
            for aggregate in levels:
                n = Counter(aggregate["counts"])
                self.assertEqual(n["slots"], 24 if aggregate["level"] == "native_gate" else 576)
                self.assertEqual(aggregate["denominator"], 24 * scores.DEN)
                if flat:
                    self.assertEqual(n["any_errors"], 0)
            if scope == 5:
                for x in output["authority"].values():
                    if not x["exposed"]:
                        self.assertIsNone(x["conditional_on_exposure"])
                if flat:
                    self.assertTrue(all(not r["exposed"] for r in output["authority"].values()))
                prior["fifth"]["matched"]["overall"]["legal"] += 1
                with self.assertRaises(ValueError):
                    stats.attribution(prior)
            else:
                self.assertIsNone(output["authority"])
            self.assertTrue(pack(output))
