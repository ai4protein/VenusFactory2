"""Synthetic agreement and corruption tests for the independent verifier."""

from copy import deepcopy
from hashlib import sha256
from random import Random
import unittest

from check_forecast import check
from project_panel import build


def sample(seed=761, size=49):
    rng = Random(seed)
    data, train, groups = [], [], {}

    def key(i):
        return sha256(str(i).encode("ascii")).hexdigest()

    def add(training):
        i = len(data)
        # Repeated, occasionally repeated and never-before-seen words.
        features = sorted({0, 2**32 - 1 - i, *rng.sample(range(1, 71), i % 11)})
        labels = [int(i % 5 < 3), int(i % 3 == 2)]
        if training:
            labels.append(i % 2)
        data.append((dict(i=key(i), p=i), (features, labels)))
        return key(i)

    train.extend(add(True) for _ in range(size))
    for j, length in enumerate([15, 16, 25, 17, 16, 18, 23, 16, 3, 16, 19]):
        groups[key(j + 9000)] = [add(False) for _ in range(length)]
    rng.shuffle(train)
    rng.shuffle(data)
    return data, train, groups


class Forecast(unittest.TestCase):
    def test_agreement_and_input_order(self):
        for seed, n in [(9, 7), (37, 127), (72, 1101)]:
            data, train, groups = sample(seed, n)
            panel, flow = build(data, train, groups)
            self.assertEqual(flow["waves"], [3, 2, 2, 2])
            before = deepcopy(panel)
            data.reverse()
            data.append((dict(i="excluded"), object()))
            reordered = dict(reversed(list(groups.items())))
            self.assertIsNone(check(data, train, reordered, panel))
            self.assertEqual(panel, before)
            with self.assertRaises(ValueError):
                check(data, train[::-1], groups, panel)

    def test_exact_predictions_prior_and_labels(self):
        data, train, groups = sample()
        original, _ = build(data, train, groups)
        for endpoint in (0, 1):
            for target in ("prior", "forecast", "label", "bool"):
                panel = deepcopy(original)
                forecast, flags = panel["waves"][3][-1][endpoint]
                if target == "prior":
                    panel["prior"][endpoint] += 1
                elif target == "forecast":
                    forecast[-1] -= 1
                elif target == "label":
                    flags[8] = 1 - flags[8]
                else:
                    flags[0] = bool(flags[0])
                with self.subTest(endpoint=endpoint, target=target), self.assertRaises(ValueError):
                    check(data, train, groups, panel)

    def test_waves(self):
        data, train, groups = sample()
        original, _ = build(data, train, groups)
        for change in ("missing", "extra", "within", "between", "endpoints"):
            panel = deepcopy(original)
            waves = panel["waves"]
            if change == "missing":
                waves.pop()
            elif change == "extra":
                waves[1].append(waves[0][0])
            elif change == "within":
                waves[0].reverse()
            elif change == "between":
                waves[1], waves[2] = waves[2], waves[1]
            else:
                waves[0][0].reverse()
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(data, train, groups, panel)

    def test_membership_and_ignored_labels(self):
        data, train, groups = sample()
        panel, _ = build(data, train, groups)
        for row, (_, flags) in data:
            if row["i"] in train:
                flags[2] ^= 1
        self.assertIsNone(check(data, train, groups, panel))
        for changed in (data[1:], data + data[:1]):
            with self.assertRaises(ValueError):
                check(changed, train, groups, panel)
        with self.assertRaises(ValueError):
            check(data, train + train[:1], groups, panel)
        with self.assertRaises(ValueError):
            check(data, train, groups | {"collision": train[:1]}, panel)
        changed = deepcopy(groups)
        next(g for g in changed.values() if len(g) == 25).reverse()
        with self.assertRaises(ValueError):
            check(data, train, changed, panel)


if __name__ == "__main__":
    unittest.main()
