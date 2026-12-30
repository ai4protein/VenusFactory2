"""Synthetic tests for the boundary at which decisions become irrevocable."""

import unittest
from dataclasses import replace

import eval_inputs as ei
import eval_decisions as d
import eval_paths as paths
import eval_fixture as f
import trial
import succession
from transport import pack


class EvidenceTests(unittest.TestCase):
    def test_schedule_and_carries(self):
        for g in (4, 5):
            src = f.archive()
            result = ei.authors(src, g)
            self.assertEqual(len(result), 24)
            for (b, a), record in result.items():
                self.assertEqual(record, f.make_author(g, a))
        self.assertIsNone(result[0, "absent"].offers[3])
        for bad in ["status", "draft", "changed", "arm", "proposal", "case", "block"]:
            src = f.archive()
            src["transfer"][0][bad] = None
            with self.assertRaises((TypeError, ValueError, KeyError)):
                ei.authors(src, 5)
        src = f.archive()
        src["successor"].pop()
        with self.assertRaises(ValueError):
            ei.authors(src, 4)

    def test_encoding_and_masking(self):
        for g in (4, 5):
            ev = f.make_evidence(g)

            def read(packet, scope=g):
                return ei.decode(packet, "ref", scope, ev.batches, ev.targets)

            blob = ei.encode(ev, "ref")
            self.assertEqual(ev, read(blob))
            with self.assertRaises(ValueError):
                read(blob, 9 - g)
            for key in ("plan", "scope", "oracle", "last"):
                with self.assertRaises((TypeError, ValueError)):
                    read(dict(blob, **{key: "bad"}))
            ep = ei.encode(ev, "ref")
            ep["observations"][-1][1] += ev.data["mrr"][ev.targets[0]][:1]
            with self.assertRaises(ValueError):
                read(ep)
            ep = ei.encode(ev, "ref")
            ep["observations"].reverse()
            with self.assertRaises(ValueError):
                read(ep)

    def test_terminal_unavailable_to_context(self):
        ev = f.make_evidence()
        ev.data["mrr"][ev.targets[0]] += ev.data["mrr"][ev.targets[0]][:1]
        with self.assertRaises(ValueError):
            d.Context(ev)

    def test_all_commitments_and_absent_terminal_features(self):
        material, answers = f.synthetic_full()
        test = answers.pop("test")
        original = ei.evidence(material, answers, 5, [0] * 12)
        self.assertEqual(len(original.extra), 137)
        for j in ei.IDS:
            material[1][j][1][5:] = [object() for k in range(4)]
        self.assertEqual(original, ei.evidence(material, answers, 5, [0] * 12))
        with self.assertRaises(ValueError):
            ei.evidence(material, dict(answers, test=test), 5, [0] * 12)
        with self.assertRaises(ValueError):
            ei.positions(material, answers, 4)
        with self.assertRaises(ValueError):
            ei.positions(material, answers, 5, True)
        self.assertEqual(len(ei.positions(material, dict(answers, test=test), 5, True)), 10713)
        answers["extra"]["rows"][0][3] = (answers["extra"]["rows"][0][3] + 1) % 12
        with self.assertRaises(ValueError):
            ei.positions(material, answers, 5)

    def test_four_wave_mask_and_outcomes(self):
        material, answers = f.synthetic_full(4)
        held = ei.terminal_panels(material, answers, 4, [0] * 12)
        self.assertEqual(len(held), 137)
        self.assertEqual(held[524]["first"][0], (83333,) * 4)
        answers.pop("test")
        for j in ei.IDS:
            material[1][j][1][4:] = [None] * 5
        self.assertIsNone(ei.evidence(material, answers, 4, [0] * 12).extra)

    def test_stages_cannot_reuse_title_or_salt(self):
        for salt in (True, False):
            material, answers = f.synthetic_full()
            j, s, q, k, n = answers["extra"]["rows"][0]
            first = next(row for row in answers["support"]["rows"] if row[:2] == [j, s])
            if salt:
                n = first[4]
            else:
                k = first[3]
            answers["extra"]["rows"][0] = [j, s, q, k, n]
            material[2][j, s, q] = ei.blind.f.bind(material[0]["plan"], j, s, q, k, n)
            with self.assertRaises(ValueError):
                ei.positions(material, answers, 5, True)


class ActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = f.make_evidence()
        cls.ctx = d.Context(cls.ev)

    def test_primary_and_common_contexts(self):
        ctx = self.ctx
        self.assertEqual(ctx.questions["primary"], trial.trials(ctx.view))
        for j in ctx.targets:
            self.assertEqual(ctx.comparisons(j)["selectors"]["keep"], "0" * 24)
            self.assertEqual(ctx.comparisons(j)["selectors"]["install"], "1" * 24)
            self.assertNotEqual(ctx.comparisons(j)["held"], ctx.comparisons(j)["primary"])
        for p in (trial.INITIAL, *f.offers()):
            for method in d.DIRECT:
                t = ctx.evaluate(p, method)
                channel, menu = d.DIRECT[method]
                exact = ctx.practice["reverse" if method == "reverse" else "mrr"].adapt(p, channel)
                self.assertEqual(t.picks, trial.predict(exact, ctx.questions[menu]))
            self.assertEqual(
                ctx.evaluate(p, "approval").picks, succession.apply_gate(p, ctx.gates["approval"])
            )

    def test_no_extra_anchor_changes_earlier_actions(self):
        base = d.Context(replace(self.ev, extra=None))
        versions = {a: succession.drafts(f.make_author(5, a).offers) for a in ei.ARMS}
        reviewers = {a: v[3:5] for a, v in versions.items()}
        for a in ei.ARMS:

            def compute(g, ctx):
                w = f.make_author(g, a)
                return paths.decisions(ctx, a, w, versions[a][: g + 1], reviewers)

            rows, proofs, drops, info = compute(4, base)
            full, all_proofs, more, authority = compute(5, self.ctx)
            self.assertFalse(info)
            self.assertEqual(len(authority), len(base.targets))
            self.assertEqual(drops, more)
            for j in base.targets:
                prior, later = rows[j], full[j]
                for key in ("paths", "choices"):
                    self.assertEqual(prior[key], {k: v[:-1] for k, v in later[key].items()})
                self.assertEqual(proofs[j], {k: v[:-1] for k, v in all_proofs[j].items()})
                for key in ("pair23", "omitted", "hybrid"):
                    self.assertEqual(prior[key], later[key])
                self.assertEqual(prior["reset"], later["reset"][:-1])
                self.assertIsNone(prior["fifth"])
                self.assertEqual(later["fifth"]["fresh"]["native"], later["paths"]["active"][-1])

    def test_no_change_or_omissions_on_flat_outcomes(self):
        ctx = d.Context(f.make_evidence(constant=True))
        initial = ctx.evaluate(trial.INITIAL, "adapted")
        self.assertEqual(set(initial.picks.values()), {(0,) * 24})
        self.assertEqual(ctx.evaluate(trial.INITIAL, "cold").picks, initial.picks)
        for side in range(3):
            v, w, log = d.ablate(ctx.practice["mrr"], trial.INITIAL, side)
            self.assertEqual(v, w)
            self.assertEqual(log, [[(), ()]] * 4)

    def test_exclusion_matches_target_count_and_batch(self):
        t = self.ctx.practice["mrr"]
        for code in range(3):
            p = f.offers()[1]
            u, v, log = d.ablate(t, p, code)
            state = trial.Memory(p)
            for (qs, truth, _), (a, b) in zip(t.batches, log, strict=True):
                decisions = state.decide(qs)
                self.assertEqual(len(a), len(b))
                self.assertEqual(
                    a,
                    tuple(
                        k
                        for k, (answer, r) in enumerate(zip(decisions, truth, strict=True))
                        if answer.action == code and max(r) - r[code] >= 5000
                    ),
                )
                state = d.omit(state, decisions, truth, a)
            self.assertEqual(u, state)
            self.assertEqual(v.program, p)
        initial = trial.Memory(p)
        qs, y, _ = t.batches[0]
        self.assertIs(d.omit(initial, initial.decide(qs), y, range(len(qs))), initial)

    def test_cross_and_declaration_reset(self):
        p, q = f.offers()[1:3]
        self.assertEqual(d.cross(p, q).trees, p.trees[:3] + (q.trees[3], p.trees[4]))
        self.assertEqual(d.reset(p, q, "approve").trees, q.trees[:4] + (p.trees[4],))
        self.assertEqual(d.reset(p, p, "choose"), p)

    def test_fifth_uses_exactly_one_extra_score_per_method(self):
        ctx = self.ctx
        j = f.UNITS[0]
        picks = (1,) * 24
        first = paths.card(ctx, j, picks)
        self.assertEqual(
            first[:4], trial.values(ctx.questions["primary"][j], picks, ctx.view[j][2])
        )
        for k in range(4):
            values = [
                ctx.extra[j][q.methods[1]] for q in ctx.questions["primary"][j][6 * k : 6 * k + 6]
            ]
            self.assertEqual(first[4][k], trial.mean(values))

    def test_bound_and_pairwise_exposure(self):
        info = {
            k: dict(
                exposed=k % 2, legal=1, restore=0, bound=k % 2, differs=dict.fromkeys(ei.ARMS, 1)
            )
            for k in f.UNITS
        }
        logs = {(b, a): info for b in ei.BLOCKS for a in ei.ARMS}
        auth = paths.summarize_audit(logs, 5, f.UNITS)
        self.assertEqual(auth["matched"]["absolute_bound"], [8, 24])
        self.assertTrue(pack(auth))
        with self.assertRaises(ValueError):
            paths.summarize_audit(logs, 4, f.UNITS)
