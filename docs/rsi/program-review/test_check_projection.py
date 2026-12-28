"""Synthetic projection checks with a small dense forecasting reference."""

from copy import deepcopy
from hashlib import sha256
from math import exp, sqrt
import unittest

from check_projection import check


def digest(s):
    return sha256(s.encode("ascii")).hexdigest()


def dense(fit, endpoint):
    # Explicitly shrink every coordinate at every step on the tiny vocabulary.
    weights = [0.] * 10
    bias = 0.

    def prob(x):
        score = bias + sum(weights[j] for j in x) / sqrt(len(x))
        return 1 / (1 + exp(-score))

    t = 0
    for epoch in range(5):
        for i in sorted(range(len(fit)), key=lambda k: digest(f"{epoch}:{k}")):
            x, y = fit[i]
            rate = 0.2 / sqrt(1 + t / 1000)
            step = rate * (y[endpoint] - prob(x))
            bias += step
            for j in range(10):
                weights[j] *= 1 - 0.001 * rate
                if j in x:
                    weights[j] += step / sqrt(len(x))
            t += 1
    return lambda x: round(1_000_000 * prob(x))


def fixture(n=23):
    train = sorted([digest("fit" + str(i)) for i in range(13)],
                   key=lambda k: digest("judge-train/" + k))
    records = {key: [[i % 5, 5 + i % 4], [int(i % 4 == 1), i % 2]]
               for i, key in enumerate(train)}
    fit = [records[key] for key in train]
    models = [dense(fit, k) for k in range(2)]
    prior = [round(1e6 * sum(y[k] for _, y in fit) / len(fit)) for k in range(2)]
    groups, projected = {}, {}
    for j in range(n + 1):
        title = digest("journal" + str(j))
        groups[title] = []
        for t in range(19 if j == n else 20 + j % 4):
            key = digest(f"paper-{j}-{t}")
            groups[title].append(key)
            records[key] = None
            if j < n and t < 20:
                records[key] = [[(j+t) % 5, 5 + (j+2*t) % 5],
                                [(j >> (t % 5)) & 1, int((j+t) % 3 == 1)]]
        if j < n:
            batch = [records[key] for key in groups[title][:20]]
            projected[title] = [[[models[k](x) for x, _ in batch],
                                 [y[k] for _, y in batch]] for k in range(2)]
    entries = [projected[j] for j in sorted(projected, key=lambda s: digest("judge-order/" + s))]
    support = [entries.pop(0) for _ in range(n // 5)]
    slots = [[] for _ in range(8)]
    for i, entry in enumerate(entries):
        slots[i % 8].append(entry)
    data = [[{"i": k}, v] for k, v in reversed(list(records.items()))]
    data.append([{"i": digest("excluded")}, None])
    return data, train, groups, dict(prior=prior, support=support, waves=slots[:4]), slots[4:]


class Projection(unittest.TestCase):
    def test_independent_fit_and_allocation(self):
        for n in (3, 20, 23):
            data, train, groups, panel, held = fixture(n)
            original = deepcopy((data, train, groups, panel, held))
            self.assertIsNone(check(data, train, groups, panel, held))
            self.assertEqual(original, (data, train, groups, panel, held))
            self.assertIsNone(check(data[::-1], train, dict(reversed(list(groups.items()))),
                                    panel, held))

    def test_predictions_labels_priors_and_counts(self):
        args = fixture()
        for where in ("support", "waves", "held"):
            for k in range(2):
                for field in ("prediction", "label", "boolean", "short", "swap"):
                    data, train, groups, panel, held = deepcopy(args)
                    batch = {"support": panel["support"], "waves": panel["waves"][-1],
                             "held": held[-1]}[where]
                    p, y = batch[0][k]
                    if field == "prediction":
                        p[19] -= 1
                    elif field == "label":
                        y[19] ^= 1
                    elif field == "boolean":
                        y[1] = bool(y[1])
                    elif field == "short":
                        p.pop()
                    else:
                        batch[0].reverse()
                    with self.subTest(where=where, k=k, field=field), self.assertRaises(ValueError):
                        check(data, train, groups, panel, held)

    def test_assignment(self):
        for kind in ("leak", "prior", "overlap", "order", "fit", "waves",
                     "missing", "extra", "within", "between", "duplicate"):
            data, train, groups, panel, held = fixture()
            if kind == "leak":
                panel["held"] = held
            elif kind == "prior":
                panel["prior"][0] += 1
            elif kind == "overlap":
                next(iter(groups.values()))[0] = train[0]
            elif kind == "order":
                sample = next(iter(groups.values()))
                sample[1], sample[5] = sample[5], sample[1]
            elif kind == "fit":
                train.reverse()
            elif kind == "waves":
                panel["waves"].pop()
            elif kind == "missing":
                held.pop()
            elif kind == "extra":
                panel["waves"][0].append(held[0][0])
            elif kind == "within":
                held[0].reverse()
            elif kind == "between":
                panel["waves"][3], held[0] = held[0], panel["waves"][3]
            else:
                data.append(next(row for row in data if row[0]["i"] == train[0]))
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                check(data, train, groups, panel, held)


if __name__ == "__main__":
    unittest.main()
