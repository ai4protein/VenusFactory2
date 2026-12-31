"""Tamper checks for the public accounting, independent of the manuscript and archives."""
from copy import deepcopy
import unittest

import verify_steps as v


def synthetic():
    base = {"same": 5, "other": 8}
    means, scope, effects = {}, [], []
    for panel, n in base.items():
        means[panel] = {(m, arm, g): 0 for arm in v.ARMS for g in range(6) for m in ("N", "D", "F", "S", "Z", "L")}
        for g in range(1, 6):
            for arm in v.ARMS:
                for mode, pieces in v.PARTS.items():
                    for piece in sorted(pieces):
                        k = {"keep": n, "latest": n, "current": n, "installed_vs_draft": n,
                             "first_turn": 3 * n, "together": 12 * n}.get(piece, 0)
                        src = dict(panel=panel, arm=arm, revision=str(g), metric=mode, component=piece, n=k)
                        scope.append(dict(src, different_set=0, different_ranker=0,
                                          replaced_positions=0, contribution_limit=0))
                        effects.append(dict(src, gained=0, lost=0, diff_set_same_hits=0, positive_numerator=0,
                                            negative_numerator=0, denominator=16 * n, net=0))
    return scope, effects, base, means


class Reader(unittest.TestCase):
    def test_displacement(self):
        scope, effects, base, means = synthetic()
        before = v.change(scope, effects, base, means)
        self.assertTrue(all(not any(data.values()) for data in before.values()))
        idx = next(i for i, row in enumerate(scope)
                   if row["revision"] == "3" and row["component"] == "latest" and row["arm"] == "matched")
        scope[idx].update(different_set=1, different_ranker=1, replaced_positions=1, contribution_limit=1/80)
        effects[idx].update(gained=1, positive_numerator=1, net=1/80)
        with self.assertRaises(ValueError):
            v.change(scope, effects, base, means)

    def test_malformed(self):
        original, effects, base, means = synthetic()
        for update in [{"n": original[0]["n"] + 1}, {"component": "unknown"}, {"different_set": 1}]:
            scope = deepcopy(original)
            scope[0].update(update)
            self.assertNotEqual(scope[0], original[0])
            with self.assertRaises((KeyError, ValueError)):
                v.change(scope, effects, base, means)
        invalid = effects[:-1] + effects[:1]
        with self.assertRaises(ValueError):
            v.change(original, invalid, base, means)

    def test_rounding_and_labels(self):
        body = [dict(test=f"T{x}", estimate=0.2, sensitivity=-0.2, qualifies=False) for x in range(32)]
        data = {p: {"rows": body} for p in ("same", "other")}
        table = [dict(panel=p, sample=s, test=row["test"], numerator=1, denominator=5, shared_labels=0.2,
                      within_writer=0.3, pairwise=0.4, minimum_005="False", excluded="False")
                 for p in data for row in body for s in ("full", "author_screen")]
        v.ceiling(table, data)
        for changes in [{"denominator": 10, "shared_labels": 0.1}, {"within_writer": 0.1}, {"numerator": 3}]:
            with self.assertRaises(ValueError):
                v.ceiling([dict(table[0], **changes), *table[1:]], data)
        body[0]["estimate"] = 0.21
        with self.assertRaises(ValueError):
            v.ceiling(table, data)


if __name__ == "__main__":
    unittest.main()
