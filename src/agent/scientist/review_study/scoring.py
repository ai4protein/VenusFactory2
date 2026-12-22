"""Journal-clustered Brier loss and target counterfactuals."""

import json
from collections import Counter
from contextlib import ExitStack

import numpy as np

from .inference import ARMS, DOMAINS, summarize


def _panel(records):
    seen = {r["journal"] for r in records if r["year"] <= 2009}
    test = sorted((r for r in records if r["year"] >= 2020), key=lambda r: r["pmid"])
    journals, ids, counts = np.unique([r["journal"] for r in test], return_inverse=True, return_counts=True)
    return {
        "groups": [(str(j), "seen" if j in seen else "unseen") for j in journals],
        "pmids": [r["pmid"] for r in test],
        "years": np.array([r["year"] for r in test]),
        "y": np.array([r["review"] for r in test]),
        "ids": ids,
        "counts": counts,
    }


def _cost(panel, p, versions):
    pred = np.asarray(p)
    if pred.shape != (versions, len(panel["y"])) or not np.all((0 <= pred) & (pred <= 1)):
        raise ValueError("Invalid prediction")
    return np.stack([np.bincount(panel["ids"], weights=(v - panel["y"]) ** 2) / panel["counts"] for v in pred])


def _recalls(panel, predictions):
    for year in range(2020, 2025):
        idx = np.flatnonzero(panel["years"] == year)
        y = panel["y"][idx]
        k = (len(idx) + 4) // 5
        for arm, vectors in predictions.items():
            for g, pred in enumerate(vectors):
                order = np.argsort(-np.asarray(pred)[idx], kind="stable")
                yield {
                    "year": year,
                    "arm": arm,
                    "generation": g,
                    "budget": k,
                    "reviews": int(y.sum()),
                    "found": int(y[order[:k]].sum()),
                }


def _dump(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, sort_keys=True, allow_nan=False, separators=(",", ":"))


def evaluate(records, ledger, out):
    panels = {d: _panel(rr) for d, rr in records.items()}
    pending = {(d, s) for d in DOMAINS for s in range(24)}
    rows, decisions, retrieval = [], [], []
    failures = {a: Counter() for a in ARMS[:-1]}
    with ExitStack() as stack:
        streams = [
            stack.enter_context((ledger / (name + ".jsonl")).open(encoding="utf8"))
            for name in ("predictions", "children", "history")
        ]
        for lines in zip(*streams, strict=True):
            live, child, history = map(json.loads, lines)
            domain, seed = live["domain"], live["seed"]
            panel = panels[domain]
            if (domain, seed) not in pending or any(
                (r["domain"], r["seed"]) != (domain, seed) for r in (child, history)
            ):
                raise ValueError("Misaligned trajectories")
            pending.remove((domain, seed))
            if live["pmids"] != panel["pmids"] or child["pmids"] != panel["pmids"]:
                raise ValueError("Incorrect article roster")
            scores = {a: _cost(panel, live["predictions"][a], 5) for a in ARMS}
            for i, (group, shift) in enumerate(panel["groups"]):
                rows.append(
                    {
                        "domain": domain,
                        "seed": seed,
                        "group": group,
                        "shift": shift,
                        "loss": {a: cost[:, i].tolist() for a, cost in scores.items()},
                    }
                )
            retrieval.extend(dict(domain=domain, seed=seed, **r) for r in _recalls(panel, live["predictions"]))
            for a in ARMS[:-1]:
                steps = history["arms"][a]
                if len(steps) != 4:
                    raise ValueError("Missing round")
                shadow = _cost(panel, child["predictions"][a], 4)
                for i, r in enumerate(steps):
                    action = r["final"]["action"]
                    if action not in ("accept", "reject", "rollback"):
                        raise ValueError("Unknown decision")
                    expected = child["predictions"][a][i] if action == "accept" else live["predictions"][a][i]
                    if live["predictions"][a][i + 1] != expected:
                        raise ValueError("Incorrect policy restoration")
                    gain = float(np.mean(scores[a][i] - shadow[i]))
                    delta = round(gain, 10)
                    verdict = "tie" if not delta else "helpful" if (delta > 0) == (action == "accept") else "harmful"
                    decisions.append(
                        {
                            "domain": domain,
                            "seed": seed,
                            "arm": a,
                            "generation": i + 1,
                            "action": action,
                            "verdict": verdict,
                            "child_gain": gain,
                            "gate": r["final"]["gate_gain"],
                            "audit": r["final"]["audit_gain"],
                        }
                    )
                    counter = failures[a]
                    counter[f"{action}_{verdict}"] += 1
                    for run in r["learn"].values():
                        counter["learning_probes"] += len(run["learn_points"])
                        counter["nonpositive_probes"] += sum(round(v, 8) <= 0 for v in run["learn_points"])
    if pending:
        raise ValueError("Missing trajectories")
    out.mkdir()
    _dump(out / "rows.json", rows)
    _dump(out / "decisions.json", decisions)
    _dump(out / "retrieval.json", retrieval)
    _dump(out / "diagnostics.json", failures)
    summary = summarize(rows)
    summary["governance_supported"] = all(
        summary["contrasts"][a + "_minus_adaptive"]["positive"] for a in ("always", "veto", "static")
    )
    _dump(out / "summary.json", summary)
