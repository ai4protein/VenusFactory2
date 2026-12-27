"""Use only exposed anonymous counts to check integration with the replay engine."""
from collections import Counter
import json

from diagnostic import diagnostic, ARMS, ADMISSION, combine, REFERENCE, State, case
from agent.scientist.evidence_lab.offline_replay import Rule
from source import ROOT, need, sha, pack

ORIGINAL = "807d72607aec8daf5135bacd1a9e1235e81beea0e5a1948f89be4d64314cc22f"


def views(data, p, reverse):
    def window(record):
        a, _, b, _, _ = record
        need(type(a) is type(b) is int and 0 <= a <= 2 and 0 <= b <= 2)
        return (b, a) if reverse else (a, b)

    counts = [[window(w) for w in journal[p]] for journal in data["sums"]]
    projected = [[{"scores": [[int(a>b)], [int(a<b)]]} for a,b in windows] for windows in counts]
    return counts, {"groups": projected, "component": data["groups"]}


def direct(counts, signed, result, arm, stage, generation):
    hits = forced = wins = common = 0
    for i, (group, windows, fold) in enumerate(zip(signed["groups"], counts, result["folds"], strict=True)):
        if generation:
            log = result["traces"][arm][fold][generation-1]
            rule = Rule(log["submitted" if stage == "submitted" else "active"])
        else:
            rule = REFERENCE
        if stage == "initial_retention":
            rule = combine(REFERENCE, rule, ADMISSION)
        row = case(i, group)
        entry = State(rule).begin((row.signals,))
        try_it = entry.admit[0]
        keep = entry.trial((row.trial,)).forced[0]
        (_, (a, b), (x, y)) = windows
        hits += (a if try_it else b) + (x if try_it and keep else y)
        forced += x if keep else y
        wins += int(row.trial)*try_it + int(row.audit)*try_it*keep
        common += int(row.audit)*keep
    target = result["totals"][arm][stage][generation]
    need(wins == target["gain"] and common == target["forced_gain"])
    return dict(hits=hits, forced=forced, window_gain=wins, forced_window_gain=common)


def checked(panel):
    n = len(panel["groups"])
    need(n == len(panel["sums"]) == 78 and len(set(panel["groups"])) == 60)
    totals = {arm: {stage: [Counter() for _ in range(4)]
                    for stage in ("submitted", "active", "initial_retention")} for arm in ARMS}
    details = []
    discovery = []
    for p in range(3):
        for reverse in (False, True):
            counts, signed = views(panel, p, reverse)
            result = diagnostic(signed)
            discovery.append(sha(pack(result)))
            scores = {}
            for arm, variants in totals.items():
                scores[arm] = {}
                for stage, aggregate in variants.items():
                    scores[arm][stage] = []
                    for generation in range(4):
                        v = direct(counts, signed, result, arm, stage, generation)
                        aggregate[generation].update(v)
                        scores[arm][stage].append(v)
            details.append(dict(pair=p, reverse=reverse, scores=scores, decisions=result["decisions"],
                                strength=result["strength"], trace_digest=discovery[-1]))
    return dict(journals=n, components=60, scored_papers=n*4, repeated_positions=n*4*6,
                details=details, totals=totals, folds=result["folds"])


def calculate():
    raw = (ROOT.parent/"section-review"/"decisions"/"study.json").read_bytes()
    need(sha(raw) == ORIGINAL)
    return pack(checked(json.loads(raw)["panels"][-1]))


if __name__ == "__main__":
    data = calculate()
    with (ROOT/"historical.json").open("xb") as stream:
        stream.write(data)
    print(sha(data))
    for arm, stages in json.loads(data)["totals"].items():
        print(arm, [(x["hits"], x["forced"]) for x in stages["active"]])
