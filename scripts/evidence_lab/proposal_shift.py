"""Post hoc paired decomposition of the locked G2 to G3 proposal contrast.

No new calls, policy ranking on 2025, parameter optimization or admission changes.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from itertools import permutations
import math
from pathlib import Path
from statistics import fmean

if __package__:
    from . import run_feedback as runner
else:
    import run_feedback as runner

fb, engine, check = runner.fb, runner.fb.engine, runner.check
BASE = runner.BASE
SECTIONS = ("all", "A-references", "A-supplement", "B-references", "B-supplement", "draw-1", "draw-2")
FEATURES = ("partition", "cutoff", "smoothing")
MEASURES = ("g2", "g3", "shift", "switched", "unchanged", "parent", *FEATURES)


def close(a, b, label):
    check(abs(a - b) <= 1e-12, f"{label} differs from archived arithmetic")


def diff(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def pooled(pairs):
    """Balance repeated endpoint/draw observations before clustering by journal."""
    articles = defaultdict(list)
    journals = {}
    for held, vector in pairs:
        for article, value in zip(held, vector, strict=True):
            check(journals.setdefault(article.id, article.journal) == article.journal, "Journal mismatch")
            articles[article.id].append(value)
    check(len({len(v) for v in articles.values()}) == 1, "Unbalanced repetitions")
    sums = defaultdict(float)
    sizes = Counter(journals.values())
    for uid, values in articles.items():
        sums[journals[uid]] += fmean(values)
    n, k = len(articles), len(sizes)
    check(k > 1, "Need at least two journals")
    total = math.fsum(sums.values())
    mean = total / n
    ss = math.fsum((x - mean * sizes[j])**2 for j, x in sums.items())
    leave_out = [(total - x) / (n - sizes[j]) for j, x in sums.items()]
    return dict(gain=mean, se=math.sqrt(ss * k / (k - 1)) / n, n=n, journals=k,
                minimum=min(leave_out), maximum=max(leave_out))


def allocate(losses):
    """Average marginal loss reductions across all six orders of replacement."""
    terms = {key: [] for key in FEATURES}
    for order in permutations(FEATURES):
        current = frozenset()
        for key in order:
            new = current | {key}
            terms[key].append(diff(losses[current], losses[new]))
            current = new
    return {key: tuple(map(fmean, zip(*vectors, strict=True))) for key, vectors in terms.items()}


def evaluate_path(sample, trials, archived):
    train = [r for r in sample if r.year < fb.HOLDOUT - 1]
    held = [r for r in sample if r.year == fb.HOLDOUT]
    parent, proposal, spec = [], [], []
    for t in trials:
        candidate = t["parent"] if t["decision"] == "failed" else t["proposed"]
        p, _ = engine.search(sample, fb.HOLDOUT, t["parent"])
        q, trace = engine.search(sample, fb.HOLDOUT, candidate)
        parent.append(tuple(engine.squared(p(r) - r.label) for r in held))
        proposal.append(tuple(engine.squared(q(r) - r.label) for r in held))
        spec.append(dict(partition=trace["selected"], cutoff=trace["cutoff"], smoothing=candidate["prior"]))
        row = archived[t["slot"]]
        check(row["final_choice"] == trace["selected"] and row["decision"] == t["decision"], "Selection mismatch")
        close(fmean(diff(parent[-1], proposal[-1])), float(row["proposal_gain"]), t["slot"])

    # Hold the observed choice of predictor fixed for each endpoint. Mixed
    # predictors are arithmetic checks, never candidates for another search.
    mixed = {}
    for mask in range(8):
        new = frozenset(k for i, k in enumerate(FEATURES) if mask & (1 << i))
        part, cutoff, prior = (spec[int(k in new)][k] for k in FEATURES)
        fitted = engine.fit(train, "" if part == "constant" else part, cutoff, prior)
        mixed[new] = tuple(engine.squared(fitted(r) - r.label) for r in held)
    check(mixed[frozenset()] == proposal[0] and mixed[frozenset(FEATURES)] == proposal[1],
          "Fixed predictor does not reproduce observed loss")
    g2, g3 = (diff(p, q) for p, q in zip(parent, proposal, strict=True))
    shift = diff(g3, g2)
    switch = spec[0]["partition"] != spec[1]["partition"]
    zero = (0.0,) * len(held)
    data = dict(g2=g2, g3=g3, shift=shift, switched=shift if switch else zero,
                unchanged=zero if switch else shift, parent=diff(parent[1], parent[0]), **allocate(mixed))
    for values in zip(*(data[k] for k in ("shift", "parent", *FEATURES)), strict=True):
        close(values[0], math.fsum(values[1:]), "Article allocation")
    return held, data, spec


def summarize(paths, tasks, arm, section, draw):
    grouped = defaultdict(list)
    transitions = []
    switches = 0
    for task in tasks:
        held, v, left = paths[task, "visible"]
        other, m, right = paths[task, "masked"]
        check(held == other, "Unpaired observations")
        for key in MEASURES:
            values = diff(v[key], m[key]) if arm == "difference" else (v if arm == "visible" else m)[key]
            grouped[key].append((held, values))
        for label, parts in (("visible", left), ("masked", right)):
            if arm in (label, "difference"):
                old, new = (s["partition"] for s in parts)
                switches += old != new
                if len(tasks) == 1:
                    transitions.append(f"{label} {old} -> {new}")
    result = dict(section=section, draw=draw, arm=arm, pairs=len(tasks), switched_paths=switches,
                  selections=" | ".join(transitions))
    for key, pairs in grouped.items():
        metric = pooled(pairs)
        result.update(n=metric["n"], journals=metric["journals"])
        result[key] = metric["gain"]
        result[key + "_se"] = metric["se"]
        if key == "shift":
            result.update(omit_journal_min=metric["minimum"], omit_journal_max=metric["maximum"])
    return result


def unique_table(path, keys):
    with path.open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    index = {tuple(row[k] for k in keys): row for row in rows}
    check(len(index) == len(rows), "Duplicate archived row")
    return index


def analyze(base=BASE):
    base = Path(base)
    check((base / "locked.json").is_file(), "Study is not locked")
    histories, calls = runner.run(base)
    decisions = unique_table(base / "decisions.csv", ("slot",))
    check(len(calls) == 56 and set(calls) == {k[0] for k in decisions}, "Wrong slot set")
    archived = {k[0]: v for k, v in decisions.items()}
    controls = unique_table(base / "contrasts.csv", ("section", "checkpoint"))
    paths = {}
    for panel in fb.PANELS:
        for endpoint in fb.ENDPOINTS:
            sample = fb.load(base, panel, endpoint, locked=True)
            for draw in (1, 2):
                task = panel, endpoint, draw
                for arm in fb.ARMS:
                    paths[task, arm] = evaluate_path(sample, histories[task, arm][1:3], archived)
    output = []
    for section in SECTIONS:
        tasks = [t for t in runner.SERIES if section in ("all", "-".join(t[:2]), f"draw-{t[2]}")]
        for arm in (*fb.ARMS, "difference"):
            row = summarize(paths, tasks, arm, section, "pooled")
            for g in (2, 3):
                original = controls[section, str(g)]
                for suffix in ("", "_se"):
                    close(row[f"g{g}{suffix}"], float(original[f"proposal_{arm}{suffix}"]), section)
            output.append(row)
            if section not in ("all", "draw-1", "draw-2"):
                output.extend(summarize(paths, [task], arm, section, task[2]) for task in tasks)
    return output


if __name__ == "__main__":
    from io import StringIO
    rows = analyze()
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    check((BASE / "proposal_shift.csv").read_text(encoding="utf8") == out.getvalue(), "Changed proposal shifts")
    print("verified", len(rows), "paired estimates")
