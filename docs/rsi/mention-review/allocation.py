"""Assign roles, remove raw terms and separate the last identifier before fitting."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction

from acquire import encoded, digest, need
from records import NLM, MM, PARTITIONS, hashed, retained


def scaled(num, denominator):
    need(type(num) is int and type(denominator) is int and denominator > 0)
    magnitude = (2000*abs(num)+denominator)//(2*denominator)
    need(magnitude <= 1000)
    return -magnitude if num < 0 else magnitude


def pairs(name):
    need(name.isalnum())
    return set(zip("^"+name, name+"$"))


def features(current, previous):
    j = len(previous)+1
    need(2 <= j <= 6)
    e = 1000*int(current in previous)
    newer = pairs(current)
    peak = max(Fraction(2*len(newer & x), len(newer)+len(x)) for x in map(pairs, previous))
    f = scaled(2*peak.numerator-peak.denominator, peak.denominator)
    g = (j-4)*500
    second = [scaled(i, 1000000) for i in (f*f, g*g, e*f, e*g, f*g)]
    group = (3 if e else 0)+(0 if j <= 3 else 1 if j == 4 else 2)
    return [group, e, f, g, *second]


def episode(spans, order, training):
    need(len(spans) >= 6)
    names = [s.name for s in spans[:6]]
    x = [features(names[i], names[:i]) for i in range(1, 6)]
    labels = [t.identity for t in spans[:6 if training else 5]]
    y = [int(k in labels[:i]) for i, k in enumerate(labels) if i > 0]
    need(len(y) == (5 if training else 4))
    if training:
        return {"x": x, "y": y}, None
    # Link tokens cannot be compared across articles. The last token lives
    # only in the separate file that is unavailable to the forecaster.
    secret = [hashed("mention39/id/"+order+"/"+t.identity) for t in spans[:6]]
    return {"x": x, "y": y}, secret


def plan(items, query, excluded):
    need(set(excluded) <= set(query))
    seen, profile = set(), {c+"_"+p: Counter() for c, p in PARTITIONS}
    fit, policy, hidden = {}, {NLM: {}, MM: {}}, {NLM: {}, MM: {}}
    for record in items:
        key = record.ticket
        need(key not in seen and query.get(key) == sorted(record.aliases), "Identity mismatch")
        seen.add(key)
        a = profile[record.corpus+"_"+record.period]
        a["records"] += 1
        if key in excluded:
            a["excluded"] += 1
            continue
        spans, counts = retained(record)
        a.update(counts)
        if len(spans) < 6:
            a["short"] += 1
            continue
        a["eligible"] += 1
        if record.corpus == MM:
            a["with_T116"] += int(any(v.protein_type for v in spans[:6]))
            a["sixth_T116"] += int(spans[5].protein_type)
        training = (record.corpus, record.period) == (NLM, "train")
        k = record.order
        need(k not in fit and k not in policy[NLM] and k not in policy[MM])
        row, tokens = episode(spans, k, training)
        if training:
            need(tokens is None)
            fit[k] = row
        else:
            row["split"] = record.period
            policy[record.corpus][k] = row
            hidden[record.corpus][k] = tokens
    need(seen == set(query), "Incomplete projection")
    for row in profile.values():
        need(row["eligible"]+row["short"]+row["excluded"] == row["records"])
    counts = Counter(y for row in fit.values() for y in row["y"])
    need(sum(counts.values()) == 5*len(fit))
    failures = []
    for name, n, floor in (("fitting", len(fit), 120), ("nonrepeats", counts[0], 30),
                            ("repeats", counts[1], 30), ("NLM", len(policy[NLM]), 50),
                            ("MedMentions", len(policy[MM]), 120)):
        if n < floor:
            failures.append(name)
    summary = dict(counts={k: dict(v) for k, v in profile.items()},
                   fit=[counts[0], counts[1]], failures=failures, admitted=not failures,
                   articles=len(fit), targets={k: len(v) for k, v in policy.items()},
                   fingerprints={n: digest(encoded(data)) for n, data in
                                 (("fit", fit), ("policy", policy), ("hidden", hidden))})
    return summary, fit, policy, hidden
