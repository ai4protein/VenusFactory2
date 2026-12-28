"""Independent synthetic checks of the selective transfer trace."""

from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations
from random import Random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import trial


_COLUMNS = [tuple(120 * (j == k) for j in range(6)) for k in range(6)]
_START = (_COLUMNS[-1], None)
_ARMS = ("linked", "shuffled", "blind")
_ALT = trial.Program(dict(sample=["add", 1, ["mul", ["mul", 2, 6], "h"]],
                          edit=["sub", 2, "j"], gate=["add", "g", ["mul", 0.125, "t"]]))
_ROLL = trial.Program(dict(sample=1, edit=["sub", 2, "j"], gate=["ifpos", "t", 2, 1]))


def _data(seed):
    rng = Random(seed)
    pools = []
    for _ in range(14):
        ranks = [rng.sample(range(8), 8) for _ in range(6)]
        pools.append([list(row) + [rng.randrange(2)] for row in zip(*ranks)])
    return pools[:10], pools[10:]


def _policies():
    return [dict(line=i, arm=arm, programs=[p.export() for p in
                 (trial.G0, _ALT, _ROLL, trial.G0, _ALT)])
            for i in range(3) for arm in _ARMS]


def _top(pool, weights):
    keys = [(sum(x*w for x, w in zip(row[:6], weights, strict=True)), -i)
            for i, row in enumerate(pool)]
    return {-i for _, i in sorted(keys)[-2:]}


def _yield(pools, weights):
    return sum(pool[i][6] for pool in pools for i in _top(pool, weights))


def _sample(pools, seed, parent, offer, sampler):
    """Draw directly from the 28 integer masses and sum them for inclusion."""
    h, r = parent
    out = []
    for pool, s in zip(pools, seed, strict=True):
        a0, a1, a2 = [_top(pool, rule or h) for rule in (h, offer, r)]
        if sampler == "alt":
            tickets = [13 if i in a0 else 1 for i in range(8)]
        elif sampler == "uniform":
            tickets = [1] * 8
        else:
            tickets = [1 + 8 * ((i in a0 ^ a1) + (i in a0 ^ a2)) for i in range(8)]
            tickets = [min(16, w) for w in tickets]
        products = {p: tickets[p[0]] * tickets[p[1]] for p in combinations(range(8), 2)}
        z = sum(products.values())
        mass = {p: z + 84*v for p, v in products.items()}
        total = sum(mass.values())
        draw = Random(s).randrange(total)
        bound = 0
        for pair, size in mass.items():
            bound += size
            if draw < bound:
                break
        pi = [F(sum(v for p, v in mass.items() if i in p), total) for i in pair]
        out.append((pool, pair, pi, [pool[i][-1] for i in pair]))
    return out


def _readings(history):
    for pool, pair, pi, labels in history:
        for i, p, y in zip(pair, pi, labels, strict=True):
            yield pool, i, F(2*y - 1, 2) / p


def _weights(old, history, direct=False):
    values = [sum(w * F(2*pool[i][j] - 7, 14) for pool, i, w in _readings(history))
              for j in range(6)]
    if not direct:
        values = [round(x * 10**6 / len(history)) for x in values]
    positive = [max(0, x) for x in values]
    if not sum(positive):
        return old
    quotas = [F(120*x, sum(positive)) for x in positive]
    if not direct:
        quotas = [(w + q)/2 for w, q in zip(old, quotas)]
    return _apportion(quotas)


def _apportion(quotas):
    rounded = [int(q) for q in quotas]
    for _ in range(120 - sum(rounded)):
        i = max(range(6), key=lambda j: quotas[j] - rounded[j])
        rounded[i] += 1
    return tuple(rounded)


def _manual(pools, seed, parent, mode, replay=None, sampler=None, alternative_gate=False):
    """Recompute the initial and synthetic alternative policies without the DSL."""
    rng = Random(seed)
    seeds = [rng.getrandbits(64) for _ in pools]
    split = len(pools)//2
    h, r = parent
    first = replay[:split] if replay is not None else _sample(
        pools[:split], seeds[:split], parent, None, sampler or mode)
    a = _weights(h, first) if mode == "g0" else _apportion(
        [F(x + y, 2) for x, y in zip(h, _COLUMNS[0])])
    second = replay[split:] if replay is not None else _sample(
        pools[split:], seeds[split:], parent, a, sampler or mode)
    scores = [F(0)]
    for j, weights in enumerate((a, r)):
        if weights is None or (j == 0 and a in (h, r)):
            scores.append(F(-100))
            continue
        gain = sum(w * (int(i in _top(pool, weights)) - int(i in _top(pool, h)))
                   for pool, i, w in _readings(second)) / len(second)
        if j and (mode == "alt" or alternative_gate):
            gain += F(1, 8)
        scores.append(gain)
    win = scores.index(max(scores))
    return SimpleNamespace(active=(h, a, r)[win], offer=a,
                           action=("hold", "adopt", "revert")[win], history=first+second)


def _after(initial):
    return initial.active, _START[0] if initial.action == "adopt" else None


class TrialTests(unittest.TestCase):
    def test_independent_crossed_and_inherited_paths(self):
        paths = trial.prepare(_policies())
        separated = set()
        for seed, episode, rep in [(i, 2*i + 1, i % 8) for i in range(12)]:
            support, target = _data(seed)
            result = trial.comparisons(paths, support, episode, rep, trial.target_reader(target))
            prefix, rest = support[:4], support[4:]
            first_seed = 800000 + 100*episode + 2*rep
            s = first_seed + 1
            lead = _manual(prefix, first_seed, _START, "g0")
            parent = _after(lead)
            base = _manual(rest, s, parent, "g0")
            changed = _manual(rest, s, parent, "alt")
            updater = _manual(rest, s, parent, "alt", replay=base.history)
            origin = _manual(rest, s, parent, "g0", replay=changed.history)
            gated = _manual(rest, s, parent, "g0", replay=base.history, alternative_gate=True)
            own_lead = _manual(prefix, first_seed, _START, "alt")
            both = _manual(rest, s, _after(own_lead), "alt")
            swapped = []
            rng = Random(970000 + 100*episode + rep)
            for pool, pair, pi, flags in base.history:
                swapped.append((pool, pair, pi, flags[::-1] if rng.randrange(2) else flags))
            altered = _manual(rest, s, parent, "alt", replay=swapped)

            common = result["common"]
            fixed = _COLUMNS + [(20,)*6, _weights(parent[0], base.history, True), parent[0]]
            self.assertEqual(common["fixed"], [_yield(target, w) for w in fixed])
            self.assertEqual(common["prior"], lead.action)
            self.assertEqual(common["flips"], sum(a[-1] != b[-1] for a, b in zip(base.history, swapped)))
            line = result["paths"]["0"]
            # This policy always adopts in stage one and actually restores
            # the original column in stage two on its own trajectory.
            roll = line["linked"][2]
            self.assertEqual((roll["both_first"], roll["both_last"], roll["both"]),
                             ("adopt", "revert", _yield(target, _START[0])))
            self.assertEqual(roll["actual"]["allow_r"], parent[1] is not None)
            if parent[1] is not None:
                self.assertEqual((roll["action"], roll["retained"]), ("revert", _START[0]))
            zero, item = line["linked"][0], line["linked"][4]
            self.assertEqual({zero[k] for k in ("yield_hits", "updater", "origin", "both")},
                             {_yield(target, base.active)})
            self.assertEqual(zero["log"], common["fixed_log"])
            self.assertEqual((item["action"], item["proposal"], item["retained"]),
                             (changed.action, changed.offer, changed.active))
            self.assertEqual((item["both_first"], item["both_last"]), (own_lead.action, both.action))
            self.assertEqual(item["gate"]["action"], gated.action)
            self.assertEqual(item["gate"]["selected"], _yield(target, gated.active))
            self.assertEqual(item["actual"]["selected"], item["yield_hits"])
            for key, outcome in (("yield_hits", changed), ("updater", updater), ("origin", origin),
                                 ("both", both), ("unordered", altered)):
                self.assertEqual(item[key], _yield(target, outcome.active))
                if item[key] != item["yield_hits"]:
                    separated.add(key)
            for key, sampler in (("original", "g0"), ("uniform", "uniform")):
                alternate = _manual(rest, s, parent, "alt", sampler=sampler)
                self.assertEqual(line["live"][key], _yield(target, alternate.active))
            for trace, outcome in ((common, base), (item, changed)):
                support_hits = sum(sum(row[-1]) for row in lead.history + outcome.history)
                self.assertEqual(trace["support"], support_hits)
            for arm in ("blind", "shuffled"):
                for k, v in line[arm][4].items():
                    self.assertEqual(v, item[k])
        self.assertEqual(separated, {"updater", "origin", "both", "unordered"})

    def test_inverting_all_target_bits_cannot_change_decisions(self):
        support, target = _data(49)
        complement = [[row[:6] + [1-row[6]] for row in pool] for pool in target]
        a, b = [trial.evaluate_episode(1, support, t, _policies()) for t in (target, complement)]
        self.assertEqual((len(a), len(b)), (8, 8))
        for x, y in zip(a, b):
            for key in ("prior", "support", "flips", "warm_log", "fixed_log"):
                self.assertEqual(x["common"][key], y["common"][key])
            self.assertEqual(x["common"]["fixed"], [8-v for v in y["common"]["fixed"]])
            for line in ("0", "1", "2"):
                left, right = x["paths"][line], y["paths"][line]
                for arm in _ARMS:
                    for row, inv in zip(left[arm], right[arm], strict=True):
                        for k in ("action", "support", "log"):
                            self.assertEqual(row[k], inv[k])
                        for k in ("yield_hits", "updater", "origin"):
                            self.assertEqual(row[k] + inv[k], 8)
                        if arm != "linked":
                            self.assertNotIn("delayed", row)
                            continue
                        for k in ("both_first", "both_last", "proposal", "retained"):
                            self.assertEqual(row[k], inv[k])
                        for k in ("both", "unordered"):
                            self.assertEqual(row[k] + inv[k], 8)
                        for name in ("actual", "gate"):
                            for k in ("action", "allow_a", "allow_r"):
                                self.assertEqual(row[name][k], inv[name][k])
                            for k in ("hold", "adopt", "revert", "selected", "no_return"):
                                self.assertEqual(row[name][k] + inv[name][k], 8)
                        self.assertEqual(row["delayed"]["gain"], -inv["delayed"]["gain"])
                for k in ("original_log", "uniform_log", "law", "jitter", "changed"):
                    self.assertEqual(left["live"][k], right["live"][k])

    def test_perturb_never_requested_support_labels(self):
        support, target = _data(13)
        slots = {id(pool): set() for pool in support}
        run = trial.run

        def record(program, state, source, *args, **kwargs):
            result = run(program, state, source, *args, **kwargs)
            for row, entry in zip(source, result[0], strict=True):
                slots[id(row)].update(entry.request.pair)
            return result

        plans = trial.prepare(_policies())
        with patch.object(trial, "run", record):
            before = trial.comparisons(plans, support, 1, 3, trial.target_reader(target))
        changed = deepcopy(support)
        unseen = 0
        for original, altered in zip(support, changed):
            for i in set(range(8)) - slots[id(original)]:
                altered[i][-1] ^= 1
                unseen += 1
        self.assertGreater(unseen, 0)
        self.assertEqual(before, trial.comparisons(plans, changed, 1, 3, trial.target_reader(target)))

    def test_costs_and_real_predecessor(self):
        start = trial.Versions()
        state = start.change("adopt", trial.COLUMNS[0])
        offer = trial.COLUMNS[1]
        options = [{"allowed": True, "score": F(1)}, {"allowed": True, "score": F(2)}]
        for action, values, expected in (
                ("hold", (3, 4, 8), (0, 5, 0, 5)),
                ("adopt", (3, 1, 6), (2, 0, 0, 5)),
                ("revert", (5, 7, 1), (0, 0, 4, 6)),
                ("revert", (3, 4, 6), (0, 0, 0, 0)),
                ("adopt", (5, 5, 5), (0, 0, 0, 0))):
            totals = dict(zip((state.active, offer, state.previous), values))
            selected = state.change(action, offer)
            row = trial.menu(selected, state, offer, options, totals.__getitem__)
            self.assertEqual(tuple(row[k] for k in ("bad_adopt", "missed", "bad_revert", "regret")),
                             expected)
            self.assertEqual(row["no_return"], values[1])
            if action == "revert":
                self.assertEqual((selected.active, selected.previous), (start.active, None))
        options[0]["score"] = F()
        row = trial.menu(state.change("revert", offer), state, offer, options,
                         {state.active: 1, offer: 4, state.previous: 6}.__getitem__)
        self.assertEqual(row["no_return"], 1)
        disabled = [{"allowed": False, "score": None}] * 2
        row = trial.menu(start.change("hold", start.active), start, start.active, disabled,
                         {start.active: 3}.__getitem__)
        self.assertEqual([row[k] for k in ("hold", "adopt", "revert", "no_return")], [3]*4)
        self.assertEqual(row["regret"], 0)

    def test_equal_law_different_draws(self):
        def r(ticket, pair):
            return SimpleNamespace(request=SimpleNamespace(weights=ticket, pair=pair))
        base = r((1,)*8, (0, 3))
        other = [r((3,)*8, (1, 4)), r((1,)*7 + (2,), (0, 3)), r((1,)*7 + (2,), (0, 2))]
        self.assertEqual(trial.sample_changes(other, [base]*3),
                         dict(law=2, jitter=1, changed=2))


if __name__ == "__main__":
    unittest.main()
