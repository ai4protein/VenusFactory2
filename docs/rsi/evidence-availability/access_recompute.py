"""Numerical readback of blinded paths, using only the standard library."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
from functools import lru_cache

import access_oracle as oracle
from access_oracle import check


def programs(rows):
    lookup = {}
    for record in rows:
        prefix, b, s, g = record["case"].split("-")
        k = (int(b), s, int(g))
        check(prefix == "coverage29" and b == f"{int(b):02}" and g in "12345" and k not in lookup)
        if record["status"] == "valid":
            lookup[k] = oracle.canonical(record["rule"])
        else:
            check(record["status"] == "invalid_expression" and record["rule"] is None)
            lookup[k] = None
    check(len(lookup) == 156)
    output = []
    for block in range(12):
        for arm in ["paired", "displaced", "withheld"]:
            versions = [lookup[block, "shared", 1] or oracle.ZERO]
            versions.extend(lookup[block, arm, g] for g in range(2, 6))
            output.append((block, arm, versions))
    return output


def conventional(parameters, articles, flags):
    def discrete(value):
        if type(value) is Fraction:
            return oracle.bound(oracle.nearest(value.numerator*1000, value.denominator))
        return oracle.bound(int((value*1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))

    n = parameters["count"]
    pooled = Fraction(parameters["hits"]+1, n+2)
    cases, series = [], [[] for _ in range(5)]
    check(len(articles) == 8 and len(flags) == 4)
    with localcontext() as ctx:
        ctx.prec = 38
        for t, row in enumerate(articles):
            check(len(row) == 9 and all(type(x) is int and abs(x) <= 1000 for x in row))
            raw, band = row[:8], row[8]
            check(band in range(4))
            out = []
            for code in ("basic", "rich"):
                weights = parameters[code]
                predictor = weights[0]*1000 + sum(k*x for k, x in zip(weights[1:], raw))
                out.append(discrete(1/(1+(-Decimal(predictor)/10**12).exp())))
            hits, observed = parameters["bands"][band]
            out.append(discrete((hits+16*pooled)/(observed+16)))
            cases.append(out+[discrete(pooled)]+list(raw))
            revealed = flags[:t]
            for k in (Fraction(2), Fraction(*parameters["strength"])):
                out.append(discrete((sum(revealed)+k*pooled)/(len(revealed)+k)))
            for i, z in enumerate(out):
                series[i].append(z)
    references = {key: values[4:] for key, values in zip(
        ("basic", "rich", "binned", "fixed_update", "fitted_update"), series, strict=True)}
    references["pooled"] = [discrete(pooled)]*4
    return references, cases, series


def mask(draft):
    if draft is None:
        return None
    new = [term for term in draft["update"].split() if not set(term) & set("ylej")]
    return oracle.canonical(dict(draft, update=" ".join(new) or "0"))


def expand(path, conventional=None, flags=None):
    history, records = [0], []
    for i, (record, _) in enumerate(path, 1):
        tags, who, memory, action, future = record
        check(tags[0] == history[-1] and tags[2] == (history[-2] if len(history) > 1 else None))
        records.append([history.copy(), tags, who, memory, action, future])
        if conventional is not None:
            action = min((oracle.loss(conventional[k][:i], flags[:i]), j)
                         for j, k in enumerate(tags) if k is not None)[1]
        if action == 1:
            history.append(tags[action])
        elif action == 2:
            history.pop()
    return records


def branch(steps, predictions, versions, known, index, alternate):
    """Reconstruct one intervention from the factual prefix, then compute all later decisions."""
    stack = [0]
    past = []
    for i, (rec, observed) in enumerate(steps[:index+1]):
        places, _, _, selected, future = rec
        action = selected if i < index else alternate
        if action == 1:
            stack.append(i+1)
        elif action == 2:
            stack.pop()
        check(places[action] == stack[-1])
        if i < 3:
            past.append((observed, action, future, [known[i+1]]))
    end = steps[index][0][-1][alternate]
    remainder = []
    for i in range(index+2, 5):
        ix = [stack[-1], i if versions[i] else None, stack[-2] if len(stack) > 1 else None]
        tracks = [None if k is None else predictions[k] for k in ix]
        future, observed, _ = oracle.compare(tracks, known[:i], i)
        actor = versions[stack[-1]]
        memory = oracle.remember(actor, past)
        scores = {0: 0}
        for j, features in observed.items():
            scores[j] = oracle.score(actor, ("", "install", "restore")[j],
                                     dict(features, m=memory[j-1], n=memory[2-j]))
        action = max(scores, key=lambda k: (scores[k], -k))
        end = future[action]
        remainder.append([ix, stack[-1], memory, action, future])
        if i < 4:
            past.append((observed, action, future, [known[i]]))
        if action == 2:
            stack.pop()
        if action == 1:
            stack.append(i)
    if alternate == steps[index][0][3]:
        check(remainder == oracle.entries(steps)[index+1:])
        check(end == steps[-1][0][4][steps[-1][0][3]])
    return [end, remainder]


def reconstruct(parameters, features, flags, index, panel):
    check(len(flags) == 4 and all(type(x) is int and x in (0, 1) for x in flags))
    baseline, cases, fixed = conventional(parameters, features, flags)

    @lru_cache(maxsize=512)
    def estimates(rank, probe):
        view = dict(rank=rank, probe=probe)
        return oracle.estimate(cases, flags, view)[:2]

    def sequence(offer, cold=False):
        return [None if item is None else estimates(item["rank"], item["probe"])[int(not cold)] for item in offer]

    records = []
    for b, arm, history in panel:
        last = None
        for g in range(1, 6):
            proposals = history[:g]+[None]*(5-g)
            last = history[g-1] or last
            check(last is not None)
            base, direct = estimates(last["rank"], last["probe"])
            forecasts = sequence(proposals)
            active = oracle.journey(flags, forecasts, proposals)
            row = dict(block=b, arm=arm, generation=g, cold=base[4:], direct=direct[4:], active=expand(active))
            for name, credit, who in (("common", last, "active"), ("common_no_credit", last, "forget"),
                                      ("common_no_outcomes", mask(last), "active")):
                advisory = oracle.journey(flags, fixed, [credit], authority=who, rotation=index % 4)
                row[name] = expand(advisory, fixed, flags)
            for name, mode in (("frozen", "frozen"), ("empirical", "empirical"), ("no_credit", "forget")):
                row[name] = expand(oracle.journey(flags, forecasts, proposals, authority=mode))
            row["no_outcomes"] = expand(oracle.journey(flags, forecasts, list(map(mask, proposals))))
            row["no_adaptation"] = expand(oracle.journey(flags, sequence(proposals, cold=True), proposals))
            if g == 5:
                row["branches"] = [
                    [None if k is None else branch(active, forecasts, proposals, flags, i, j)
                     for j, k in enumerate(step[0][0])] for i, step in enumerate(active)]
            records.append(row)
    return dict(reference=baseline, index=index, results=records)
