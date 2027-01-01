"""Paired reconstruction of factual and forced paths on generated inputs."""
from copy import deepcopy
from random import Random
from unittest import TestCase

import access_choices as create
import access_recompute as second
from availability import pack, sha
from test_access_oracle import draft
from test_forecasts import data


def simulated(seed=319):
    rng, rows = Random(seed), []
    for g in range(1, 6):
        for group in create.w.schedule(g):
            for key in group:
                program = draft(rng).export() if rng.random() > 0.08 else None
                rows.append(dict(case=key, rule=program, status="valid" if program else "invalid_expression"))
    return rows


def sample(n=3, size=36):
    ref = create.w.trials.f.fit(data(29100+n, groups=32))
    features, truth = data(319+n, 1)[0]
    records = simulated()
    first, second_rules = create.library(records), second.programs(records)
    own = create.journal(ref, features, truth[:4], n, first[:size])
    raw = [[*q.values, q.band] for q in features]
    other = second.reconstruct(ref.describe(), raw, list(truth[:4]), n, second_rules[:size])
    return own, other


class Rebuild(TestCase):
    def test_all_versions(self):
        first, other = sample()
        self.assertEqual(len(first["results"]), 180)
        for row, reconstructed in zip(first["results"], other["results"], strict=True):
            for label in sorted(row):
                with self.subTest(key=label, block=row["block"], arm=row["arm"], g=row["generation"]):
                    self.assertEqual(pack(row[label]), pack(reconstructed[label]))
        self.assertEqual(sha(pack(first)), sha(pack(other)))

    def test_small(self):
        for rotation in range(4):
            a, b = sample(rotation, 3)
            self.assertEqual(sha(pack(a)), sha(pack(b)))
            for k in ("cold", "direct", "active", "frozen", "empirical", "common", "no_credit"):
                versions = {sha(pack(r[k])) for r in a["results"] if r["generation"] == 1}
                self.assertEqual(len(versions), 1)
            final = a["results"][4]
            self.assertEqual(len(final["branches"]), 4)
            for i, step in enumerate(final["active"]):
                stack, positions, actor, state, action, predictions = step
                options = final["branches"][i]
                self.assertEqual(stack[-1], actor)
                self.assertEqual(tuple(v is None for v in positions), tuple(u is None for u in options))
                self.assertEqual(len(options[action][1]), 3-i)
                self.assertEqual(options[action][0], final["active"][-1][-1][final["active"][-1][-2]])
                if i == 3:
                    self.assertEqual([r[0] if r else None for r in options], predictions)

    def test_rejected_inputs(self):
        ref = create.w.trials.f.fit(data())
        features, truth = data(200, 1)[0]
        records = simulated(299)
        with self.assertRaises(ValueError):
            create.journal(ref, features, truth, 0, create.library(records))
        with self.assertRaises(ValueError):
            second.reconstruct(ref.describe(), [], truth, 0, second.programs(records))
        forged = deepcopy(records)
        forged[3] = records[5]
        for make in (create.library, second.programs):
            with self.assertRaises(ValueError):
                make(forged)

    def test_absent_history(self):
        rows = [dict(r, rule=None, status="invalid_expression") for r in simulated()]
        x, y = create.library(rows), second.programs(rows)
        self.assertTrue(all(z is None for record in x for z in record[2]))
        self.assertTrue(all(r[2][0] == second.oracle.ZERO for r in y))
        for _, _, proposals in x:
            default = create.w.proposals(proposals, training=False)
            self.assertEqual(default[0].export(), second.oracle.ZERO)
            self.assertEqual(default[1:], (None,)*4)
