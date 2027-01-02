"""Apply four frozen expressions without a new writer or any task-specific rank."""
from __future__ import annotations

from dataclasses import replace
from itertools import product
from math import prod
from pathlib import Path
import json
import re
import sys

from acquire import content, digest, encoded, need

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EARLIER = HERE.parent/"revision-alerts"
sys.path.insert(0, str(EARLIER))
sys.path.insert(0, str(ROOT/"src"))

import baselines
import alert_paths
import routing
from study_runtime import audit_policy as p, forecast_review as q, dated_review, feedback

peer = alert_paths.second
alg = peer.alg
for folder, modules in (
    (EARLIER, (baselines, alert_paths, routing)),
    (HERE.parent/"assessment-changes", (peer, feedback)),
    (HERE.parent/"evidence-availability", (alg, baselines.fit)),
    (ROOT/"src"/"agent"/"scientist"/"evidence_lab", (p, q, dated_review)),
):
    for module in modules:
        need(Path(module.__file__).resolve().parent == folder, "Unexpected study module")


def document(root, name, key):
    need(type(key) is str and re.fullmatch("[a-f0-9]{64}", key))
    body = content(root, name, 16*2**20)
    record = json.loads(body)
    need(encoded(record) == body and digest(body) == key, "Changed study receipt")
    return record


def receipt(root, replay):
    """Follow the independent replay back to all 153 slots without opening outcomes."""
    replayed = document(root, "replay.lock", replay)
    need(replayed["matched"] is True)
    prediction = document(root, "prediction.lock", replayed["prediction"])
    source = document(root, "evaluation.lock", prediction["evaluation"])
    gate = document(root, "admission.json", source["admission"])
    plan = document(root, "design.lock", source["design"])
    need(gate["admitted"] is True and gate["failures"] == [] and gate["partition"] == source["split"])
    need(plan["admission"] == source["admission"] and plan["partition"] == source["split"])
    need((plan["blocks"], plan["slots"]) == (9, 153))
    previous = source["last"]
    rows, cost, missed = [], 0, 0
    for g in range(5, 0, -1):
        close = document(root, f"verified_g{g}.lock", previous)
        event = document(root, f"delivery_g{g}.lock", close["closure"])
        packet = document(root, f"packet_g{g}.lock", event["plan"])
        charges = document(root, f"charges_g{g}.json", close["records"])
        need(close["signature"] == packet["signature"] == source["design"])
        need(event["records"] == close["records"])
        need(g == close["generation"] == event["generation"] == packet["generation"] == charges["generation"])
        items = charges["responses"]
        need(len(items) == close["assignments"] == (9 if g == 1 else 36))
        need([[n for n, _ in batch] for batch in packet["order"]] == routing.groups(g))
        need([[r["case"], r["request"]] for r in items] == [v for batch in packet["order"] for v in batch])
        need(all(type(r["usage"]["total_tokens"]) is int and r["usage"]["total_tokens"] >= 0 for r in items))
        need(sum(r["usage"]["total_tokens"] for r in items) == close["tokens"])
        need(digest(encoded([[r["case"], r["rule"]] for r in items])) == close["programs"])
        rows[0:0] = [{k: r[k] for k in ("case", "rule", "status")} for r in items]
        cost += close["tokens"]
        missed += sum(r["rule"] is None for r in items)
        previous = packet["previous"]
    need(previous is None and len(rows) == 153)
    alert_paths.histories(rows)
    summary = dict(replay=replay, design=source["design"], last=source["last"], invalid=missed,
                   programs=digest(encoded(rows)), inherited_tokens=cost, new_requests=0, new_tokens=0)
    return rows, summary


def histories(rows):
    actual, backup = alert_paths.histories(rows)
    first, second = {}, {}
    for case in actual:
        earlier, check = actual[case], backup[case]
        a, b = feedback.current(earlier), peer.fallback(check)
        old, ref = feedback.current(earlier[:1]), peer.fallback(check[:1])
        need(a.export() == b and old.export() == ref)
        first[case], second[case] = (a, old), (b, ref)
    need(len(first) == len(second) == 153)
    return first, second


def points(row, length):
    need(set(row) == ({"x", "y", "split"} if length == 4 else {"x", "y"}))
    need(len(row["y"]) == length and all(type(y) is int and y in (0, 1) for y in row["y"]))
    need(len(row["x"]) == 5)
    out = []
    for j, v in enumerate(row["x"], 2):
        need(len(v) == 9 and all(type(x) is int and -1000 <= x <= 1000 for x in v))
        group, e, f, g, *other = v
        need(g == (j-4)*500 and e in (0, 1000) and (e == 0 or f == 1000))
        need(group == 3*(e//1000)+int(j >= 4)+int(j >= 5))
        need(other == [p.scaled(z, 1000000) for z in (f*f, g*g, e*f, e*g, f*g)])
        out.append(baselines.Point(group, tuple(v[1:])))
    return tuple(out)


def reference(training):
    sample = []
    for key in sorted(training):
        row = training[key]
        sample.extend(zip(points(row, 5), row["y"], strict=True))
    return baselines.fit_model(sample)


def trial(index, model, row):
    need(type(index) is int and index >= 0)
    need(row.get("split") in ("test", "trng", "dev"))
    observations = dict(enumerate(row["y"]))
    values = dict(enumerate(points(row, 4)))
    return baselines.episode(index, 4, (0, 1, 2, 3), values, observations, model)


def fixed(index, ep):
    main = alert_paths.main.forecasts(ep)
    backup = peer.fixed(index, ep)
    need(main == backup)
    rates, common = main
    need(rates.pop("persistence") == 10)
    rates["spelling"] = 990 if ep.cases[-1].features[0] else 10
    need(len(rates) == 9 and len(common) == 4)
    return rates, common


def adjust(ep, probe, flags):
    """The first implementation scores the polynomial on Q = L directly."""
    n = len(flags)
    earlier, target = ep.cases[:n], ep.cases[4]
    errors = [1000*y-x.base for x, y in zip(earlier, flags, strict=True)]
    high = target.base >= target.pooled
    same = [z for x, z in zip(earlier, errors) if (x.base >= x.pooled) == high]
    signals = dict(t=q._nearest(sum(errors), n), x=q._nearest(sum(same), len(same)) if same else 0,
                   h=errors[-1], d=q._nearest(sum(abs(x) for x in errors), n),
                   u=q._nearest(sum(errors), n+2), v=len(same)*250, w=250*n, z=1000 if high else -1000,
                   i=target.rich-target.base, r=target.grouped-target.base, c=2*target.base-1000)
    return q._cap(target.base+q._points(probe, signals))


def writer_view(ep, probe, n):
    weights = [v.grouped for v in ep.cases[:n]]
    outcomes = {}
    numerator = 0
    for marks in product((0, 1), repeat=n):
        prediction = adjust(ep, probe, marks)
        outcomes[marks] = prediction
        numerator += prediction*prod(p if y else 1000-p for p, y in zip(weights, marks))
    return [outcomes[ep.known[:n]], q._nearest(numerator, 1000**n), list(outcomes.values())]


def alternate_view(ep, recipe, n):
    """A second parser, recursive expectation and independent feature calculation."""
    target = ep.cases[-1]
    seen = ep.cases[:n]
    same = [j for j, x in enumerate(seen)
            if (x.base < x.pooled) == (target.base < target.pooled)]
    values = []
    for code in range(1 << n):
        residual = [1000*((code >> (n-1-i)) & 1)-x.base for i, x in enumerate(seen)]
        total = sum(residual)
        mu = alg.nearest
        inputs = {
            "c": target.base*2-1000, "r": target.grouped-target.base, "i": target.rich-target.base,
            "z": -1000 if target.base < target.pooled else 1000, "w": n*250, "v": len(same)*250,
            "h": residual[-1], "u": mu(total, 2+n), "d": mu(sum(map(abs, residual)), n),
            "t": mu(total, n), "x": mu(sum(residual[i] for i in same), max(1, len(same))),
        }
        values.append(alg.bound(target.base+mu(alg.score(recipe, "probe", inputs), 100000)))
    direct = values[int("".join(map(str, ep.known[:n])), 2)]
    layer = values
    for prior in reversed(seen):
        layer = [lo*(1000-prior.grouped)+hi*prior.grouped for lo, hi in zip(layer[::2], layer[1::2])]
    need(len(layer) == 1)
    return [direct, alg.nearest(layer[0], 1000**n), values]


def calls(ep, rule, mode):
    return [s.export() for s in dated_review.advise(rule, ep.path, forget=mode == "M")]


def replay(index, ep, roster, *, alternate=False):
    choices, forecasts = {}, {}
    records = {}
    for name, (current, first) in roster.items():
        _, arm, generation = routing.decode(name)
        counts = (1, 2, 3, 4) if generation == 1 or (arm == "matched" and generation == 5) else (4,)
        scores = []
        for n in counts:
            key = (current["probe"] if alternate else current.probe, n)
            if key not in forecasts:
                forecasts[key] = (alternate_view(ep, current, n) if alternate
                                  else writer_view(ep, current.probe, n))
            scores.append(forecasts[key])
        traces = {}
        for mode in ("J", "M", "H"):
            if alternate:
                judge = current if mode != "H" else dict(current, update=first["update"])
                key = (judge["install"], judge["restore"], judge["update"], mode == "M")
                if key not in choices:
                    behavior = "forget" if mode == "M" else "active"
                    history = alg.journey(ep.known, [list(v) for v in ep.values], [judge],
                                          rotation=index % 4, authority=behavior)
                    choices[key] = alg.entries(history)
            else:
                rule = current if mode != "H" else replace(current, update=first.update)
                key = (rule.install, rule.restore, rule.update, mode == "M")
                if key not in choices:
                    choices[key] = calls(ep, rule, mode)
            traces[mode] = choices[key]
            need(len(traces[mode]) == 4)
        records[name] = [scores, traces]
    return records


def project(index, model, row, roster, *, alternate=False):
    ep = trial(index, model, row)
    fixed_rates, common = fixed(index, ep)
    full = replay(index, ep, roster, alternate=alternate)
    # Retain the commitment to every action, memory state, counterfactual
    # pattern and prefix. The score reader only needs the following values.
    view = {}
    for identifier, (values, traces) in full.items():
        selected = []
        for m in ("J", "M", "H"):
            _, _, _, action, menu = traces[m][-1]
            need(menu[action] is not None and len(menu[action]) == 1)
            selected.append([action, menu[action][0]])
        view[identifier] = [*(x[:2] for x in values), *selected]
    menu, _ = ep.comparison()
    need(0 < len(view) == len(roster) == 153)
    return dict(reference=fixed_rates, comparisons=common, options=menu,
                check=digest(encoded(full)), decisions=view)
