"""Test whether the old development panel can distinguish all three review errors."""
import json
import sys

from folds import (ARCHIVE, HERE, AUDIT, SHRUNK, DEN, CACHE, PER_ARTICLE, Selector,
                   digest, need, pack, profile, signal, save, read_cases)

OUT = HERE / "qualification.json"
PANEL = "225c3a4b1d6669f9aa71aa54d9f80caa98b2200886a1a817e0825f058600f86a"
PROBES = "7ab6a47436ce2868c794ec7b839b2cb95bc05811c070358e8faa19581584b7de"


def sources():
    body = (ARCHIVE / "judges.json").read_bytes()
    raw = CACHE.read_bytes()
    need(digest(body) == PROBES and digest(raw) == PANEL)
    probes = []
    for line in json.loads(body)["lines"]:
        for event in line["events"]:
            need(event["status"] == "valid")
            probes.append(Selector(event["rule"]["program"]))
    need(len(probes) == 36)
    return probes, json.loads(raw)


def cost(row, cases):
    return sum(c.losses[k] for c, k in zip(cases, row.actions, strict=True))


def best(q):
    return tuple(i for i, z in enumerate(q) if z == min(q))


def count(values, altered, action, unit):
    optimal = best(values)
    decisive = {i for i, v in enumerate(values)
                if (min(values[:i]+values[i+1:])-v)*10000 >= unit}
    harm = values[action] - (min(values) if action == 0 else values[0])
    return decisive, ({action} if harm*10000 >= unit else set()), optimal != best(altered)


def records(probes, wave, cases):
    rows = []
    for journal, real, rotated in zip(wave, *cases, strict=True):
        unit = len(journal) * DEN
        need(len(journal) == 18)
        p = {r: profile(r, journal) for r in set(probes) | {AUDIT, SHRUNK}}
        items = []
        for r in probes:
            if r in (AUDIT, SHRUNK):
                items.append(None)
                continue
            profiles = p[AUDIT], p[r], p[SHRUNK]
            x = signal(*profiles, len(journal)*PER_ARTICLE)
            action = AUDIT.choose(x)
            losses = [tuple(cost(q, group) for q in profiles) for group in (real, rotated)]
            items.append((x, action, *losses))
        rows.append((unit, items))
    return rows


def inspect(waves):
    win = [0]*3
    error = [0]*3
    acted = [0]*3
    used = [0]*3
    changed = skipped = n = total = 0
    for wave in waves:
        for unit, opportunities in wave:
            n += 1
            choices, decisive, harmed = set(), set(), set()
            shifted = False
            for offer in opportunities:
                total += 1
                if offer is None:
                    skipped += 1
                    continue
                _, a, q, rotated = offer
                good, bad, other = count(q, rotated, a, unit)
                choices.add(a)
                used[a] += 1
                decisive |= good
                harmed |= bad
                shifted |= other
            for group, selected in ((win, decisive), (error, harmed), (acted, choices)):
                for k in selected:
                    group[k] += 1
            changed += shifted
    return dict(journals=n, slots=total, repeated=skipped, selected=used, exercised=acted,
                win=win, error=error, rotated=changed, advance=min(*win, *error, changed) >= 8)


def compute():
    probes, panel = sources()
    waves = [records(probes, data, targets) for data, targets in zip(panel, read_cases(), strict=True)]
    need(len(waves) == 4 and all(len(w) == 27 for w in waves))
    out = inspect(waves)
    out.update(distinct_probes=len(set(probes)), signature=digest(pack(waves)),
               periods=[inspect([w]) for w in waves])
    need(sum(out["selected"]) + out["repeated"] == out["slots"] == 108*36)
    return out


if __name__ == "__main__":
    need(sys.argv[1:] in (["--write"], ["--check"]))
    result = compute()
    if sys.argv[1] == "--write":
        save(OUT, result)
    need(pack(result) == OUT.read_bytes())
    print(OUT.read_text("ascii"))
