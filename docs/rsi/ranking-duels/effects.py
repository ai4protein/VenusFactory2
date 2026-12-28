"""Paired estimates from the locked schedules. No code generates decisions here."""

from random import Random
from fractions import Fraction as Q
from functools import lru_cache

import check_screen
from experiment import check, LIVE, FROZEN, LOCAL, DIRECT


@lru_cache(maxsize=1)
def draw_weights():
    rng = Random(77139)
    result = []
    for _ in range(20000):
        sample = [rng.randrange(8) for _ in range(8)]
        result.append(tuple(sample.count(i) for i in range(8)))
    # Cache repeated multinomial count vectors. Keep their multiplicities.
    from collections import Counter
    return tuple(Counter(result).items())


def effect(delta, den, scale=1):
    check(len(delta) == len(den) == 8 and len(set(den)) == 1 and den[0] > 0)
    estimates = []
    for weights, count in draw_weights():
        estimates.extend([sum(n*x for n, x in zip(weights, delta))]*count)
    estimates.sort()
    divisor = sum(den)*scale
    return dict(estimate=sum(delta)/divisor, lo=estimates[500]/divisor,
                hi=estimates[19499]/divisor, diff=delta, units=scale)


def coverage(streams):
    out = {}
    for action in "HAR":
        total = probes = error = ties = 0
        failures, successes = set(), set()
        for i, stream in enumerate(streams):
            trail = stream["training"]
            for pos, row in enumerate(trail):
                if row["choice"] != action:
                    continue
                total += 1
                check(row["probe"] == (row["result"] is not None))
                if not row["probe"]:
                    continue
                probes += 1
                # Signed outcome of the executed list minus the rival.
                gain = row["labels"][0] - row["labels"][1]
                check(gain == row["result"]*(-1 if action == "H" else 1))
                error += int(gain < 0)
                ties += int(gain == 0)
                if gain > 0:
                    successes.add(i)
                if gain < 0 and pos < len(trail)-1:
                    failures.add(i)
        out[action] = dict(total=total, probes=probes, ties=ties, error=error,
                           success=probes-error-ties, early_error_streams=len(failures),
                           success_streams=len(successes))
    return out


def difference(a, b):
    return [x-y for x, y in zip(a, b, strict=True)]


def endpoint(streams, terminal):
    def rows(i, g, arm):
        r = streams[i]["challenge"][str(g)][arm]
        if terminal:
            r = r[1::2]
            check(all(not x["probe"] and x["paid"] == x["app"] for x in r))
        return r

    def hits(g, arm):
        return [sum(r["paid"] for r in rows(i, g, arm)) for i in range(8)]

    den = [len(rows(i, 4, "full")) for i in range(8)]
    for i, s in enumerate(streams):
        for g in s["challenge"].values():
            check(all(len(r) == len(s["live"]["full"]) for r in g.values()))
    series = {a:[hits(g, a) for g in range(5)]
              for a in (*FROZEN, *DIRECT, "supervised")}
    best = max(DIRECT, key=lambda a: sum(series[a][4]))
    current = series["full"][4]
    alt = {a:v[4] for a, v in series.items() if a != "full"}
    alt["direct"] = alt[best]
    for g in range(4):
        alt[f"g{g}"] = series["full"][g]
    for a in streams[0]["challenge"]["4"]:
        if a not in series:
            alt[a] = hits(4, a)
    local = {}
    for a in LOCAL:
        pairs = [rows(i, 4, "full") for i in range(8)]
        changed = [sum(r["applied"] != r["local"][a]["applied"] for r in records)
                   for records in pairs]
        y = [sum(r["local"][a]["app"] for r in records) for records in pairs]
        raw = [sum(r["app"] for r in records) for records in pairs]
        local[a] = dict(changed=changed, factual=raw, alternative=y,
                        effect=effect(difference(raw, y), den))

    estimates = {k:effect(difference(current, v), den) for k, v in alt.items()
                 if not k.startswith(("del", "shift"))}
    for key, prefix, start, n in (("shifted", "shift", 1, 7), ("deleted", "del", 0, 32)):
        column = [alt[prefix+str(i)] for i in range(start, start+n)]
        estimates[key] = effect([v*n-sum(t) for v, t in zip(current, zip(*column))], den, n)
    s = series["full"]
    estimates["late"] = effect([d+c-b-a for a, b, c, d in zip(*s[1:])], den, 2)
    omitted = [sum(estimates["g0"]["diff"])-x for x in estimates["g0"]["diff"]]
    return dict(den=den, series=series, best=best, comparisons=alt, effect=estimates,
                local=local, omit_one=omitted)


def criteria(summary):
    cover = all(min(d["early_error_streams"], d["success_streams"]) >= 4
                for d in summary["training"].values())
    challenge, late = True, True
    for key in ("generate", "approve"):
        info = summary["terminal"]["local"][key]
        cover &= sum(info["changed"]) >= 4 and sum(bool(n) for n in info["changed"]) >= 3
        challenge &= sum(info["effect"]["diff"]) > 0
    for name in ("paid", "terminal"):
        data = summary[name]
        e = data["effect"]
        for ref in ("g0", "direct"):
            challenge &= Q(sum(e[ref]["diff"]), sum(data["den"])) >= Q(1, 50)
        for ref in ("unconditional", "generate", "approve", "no_return", "rotate",
                    "shifted", "drop_errors", "supervised"):
            challenge &= sum(e[ref]["diff"]) > 0
        late &= min(data["omit_one"]) > 0 and sum(e["late"]["diff"]) > 0
    live = summary["live"]
    return dict(coverage=cover, challenge=challenge, late=late,
                continuation=all(sum(live["full"]["paid"]) > sum(live[a]["paid"])
                                 for a in ("cold", *DIRECT)))


def summarize(streams):
    check(len(streams) == 8)
    def live(arm, field):
        return [sum(row[field] for row in s["live"][arm]) for s in streams]

    out = dict(training=coverage(streams), paid=endpoint(streams, False),
               terminal=endpoint(streams, True),
               live={a:{k:live(a, k) for k in ("paid", "app", "probe")}
                     for a in (*LIVE, *DIRECT)})
    out["criteria"] = criteria(out)
    check(out["criteria"] == check_screen.tally(streams))
    return out
