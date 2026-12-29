"""Independent accounting by expanding each selector to the methods it actually chose."""

from collections import Counter
from eval_alt_ranks import ARMS, D, METRICS, REFERENCES, identical, require

FORCED = (
    "successor/common",
    "successor/vs_reassigned",
    "successor/vs_absent",
    "successor/authority",
)
AUTHORITY = ("always", "audit", "margin", "no_return", "stale", "suppressed")


class Counterfactuals:
    """Only method frequencies and their original four observations enter a retrieval sum."""

    def __init__(self, menu, truth):
        self.menu = menu
        self.terminal = {k: [sum(row) for row in truth[k]] for k in METRICS}
        self.references = {name: self.simple(choice) for name, choice in menu["selectors"].items()}
        self.singles = {k: [weight * 576 for weight in row] for k, row in self.terminal.items()}

    def simple(self, selected, table="primary", name="mrr"):
        offers = self.menu[table]
        require(len(offers) == 24, "menu size")
        weights = Counter(int(s[int(v)]) for s, v in zip(offers, selected, strict=True))
        return 24 * sum(n * self.terminal[name][i] for i, n in weights.items())

    def price(self, key, choices):
        if key in ("approval", "stale_gate"):
            counts = Counter()
            for order, k in zip(self.menu["approval"], choices, strict=True):
                rule = REFERENCES[int(order[int(k)])]
                for opts, x in zip(self.menu["primary"], self.menu["selectors"][rule], strict=True):
                    counts[int(opts[int(x)])] += 1
            require(sum(counts.values()) == 576, "gate expansion")
            return sum(n * self.terminal["mrr"][i] for i, n in counts.items())
        if key == "reverse":
            return self.simple(choices, "reverse", "reverse")
        if key == "held":
            return self.simple(choices, "held")
        return self.simple(choices)

    def multiple(self, entries):
        return {k: self.price(k, encoded) for k, encoded in entries.items()}

    def evaluate(self, data):
        series = {
            key: [self.price(key, s) for s in array] for key, array in data["choices"].items()
        }
        for name in METRICS[1:]:
            series["fixed_" + name] = [
                self.simple(s, name=name) for s in data["choices"]["adapted"]
            ]
        y = series["adapted"]

        def priced(record, t):
            old, previous, action, after, scores = record
            chosen = {"keep": old, "install": t, "restore": previous, "failed": old, "repeat": old}[
                action
            ]
            require(chosen == after and 0 <= chosen <= t, "action recipient")
            return y[chosen]

        paths = {}
        for key, h in data["paths"].items():
            paths[key] = [y[0]] + [priced(item, t) for t, item in enumerate(h, 1)]
        pair = [[priced(item, t) for item in seq] for t, seq in enumerate(data["pair23"], 3)]
        reset = [None if item is None else self.multiple(item) for item in data["reset"]]
        hybrids = {k: self.multiple(items) for k, items in data["hybrid"].items()}
        dropped = {k: [self.simple(code) for code in pair] for k, pair in data["omitted"].items()}
        fifth = None
        if data["fifth"] is not None:
            fifth = {}
            for key, audit in data["fifth"].items():
                forced = {a: [priced(r, 5) for r in seq] for a, seq in audit["forced"].items()}
                controls = {k: priced(r, 5) for k, r in audit["controls"].items()}
                fifth[key] = dict(
                    native=priced(audit["native"], 5),
                    actor=audit["native"][0],
                    forced=forced,
                    controls=controls,
                )
        return dict(
            scores=series,
            paths=paths,
            reset=reset,
            hybrid=hybrids,
            omitted=dropped,
            pair23=pair,
            fifth=fifth,
        )


def differences(references, observations, scope):
    """Calculate the 53 or 57 effects from complete generation histories, before averaging."""
    main, left, right = ARMS
    values = {}
    for a, p in observations.items():
        vals = dict(p["scores"], native=p["paths"]["active"])
        for key, control in (("learning", "cold"), ("link", "rotated")):
            vals[key] = [y - x for y, x in zip(vals["adapted"], vals[control], strict=True)]
        values[a] = vals
    v = values[main]
    out = {"learn/benefit": v["learning"][4], "learn/link": v["link"][4]}
    for key in ("learning", "adapted", "approval", "native"):
        tag = ("judge/" if key in ("native", "approval") else "learn/") + key
        z = v[key]
        out[tag + "_root"] = z[4] - z[0]
        out[tag + "_change"] = z[4] - z[1]
        for a in (left, right):
            gaps = [u - w for u, w in zip(z, values[a][key], strict=True)]
            out[f"{tag}_final_{a}"] = gaps[4]
            out[f"{tag}_change_{a}"] = gaps[4] - gaps[1]
        for g in range(4):
            out[f"step/{key}_{g + 1}"] = z[g + 1] - z[g]
    out["learn/link_change"] = v["link"][4] - v["link"][1]
    for method in ("audit", "ridge", "joint", "method"):
        out["learn/selector_" + method] = v["adapted"][4] - references[method]
    for strategy in AUTHORITY:
        out["judge/authority_" + strategy] = (
            v["native"][4] - observations[main]["paths"][strategy][4]
        )
    require(len(out) == 53, "base contrast count")
    if scope == 5:
        deltas = {a: [] for a in ARMS}
        authority = 0
        for source in ARMS:
            actual = observations[source]["fifth"]["fresh"]
            for judge, (before, after) in actual["forced"].items():
                deltas[judge].append(after - before)
            if source == main and actual["actor"] == 4:
                authority = 3 * (actual["native"] - actual["forced"][main][0])
        first = sum(deltas[main])
        out.update(
            zip(
                FORCED,
                (first, first - sum(deltas[left]), first - sum(deltas[right]), authority),
                strict=True,
            )
        )
    require(all(type(x) is int and abs(x) <= 8 * D for x in out.values()), "contrast range")
    return out


def check(ledger, entries, scored, points, scope):
    records = {arm: ledger.evaluate(entries[arm]) for arm in ARMS}
    identical(records, scored, "all utility numerators")
    identical(differences(ledger.references, records, scope), points, "all paired differences")
