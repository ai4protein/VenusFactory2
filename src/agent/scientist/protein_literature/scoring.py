"""Counterfactual evaluation of a sealed literature transfer ledger."""

import json
import tempfile
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from ..review_study.data import digest
from ..review_study.scoring import _cost, _panel
from .inference import ARMS, DOMAINS, summarize
from .study import SEEDS, STREAMS, encode, receipt, records, seal


def compare(live, child, log, data):
    domain, seed = live["domain"], live["seed"]
    panel = _panel(data)
    if any(x["pmids"] != panel["pmids"] for x in (live, child)):
        raise ValueError("Article roster mismatch")
    scores = {arm: _cost(panel, live["predictions"][arm], 5) for arm in ARMS}
    rows = [
        {"domain": domain, "group": group, "seed": seed, "loss": {a: c[:, j].tolist() for a, c in scores.items()}}
        for j, (group, _) in enumerate(panel["groups"])
    ]
    observations = []
    for arm in ARMS[:-1]:
        c = _cost(panel, child["predictions"][arm], 4)
        path = live["predictions"][arm]
        steps = log["arms"][arm]
        if len(steps) != 4:
            raise ValueError("Missing generation")
        for i, r in enumerate(steps):
            action = r["final"]["action"]
            if action not in ("accept", "reject", "rollback"):
                raise ValueError("Invalid decision")
            chosen = child["predictions"][arm][i] if action == "accept" else path[i]
            if chosen != path[i + 1] or (not r["changed"] and child["predictions"][arm][i] != path[i]):
                raise ValueError("Inconsistent deployment")
            effect = float(np.mean(scores[arm][i] - c[i]))
            sign = round(effect, 10)
            result = "tie" if not sign else "helpful" if (sign > 0) == (action == "accept") else "harmful"
            observations.append(
                {
                    "domain": domain,
                    "seed": seed,
                    "generation": i + 1,
                    "arm": arm,
                    "action": action,
                    "verdict": result,
                    "changed": r["changed"],
                    "child_gain": effect,
                    "forecast": r["before"]["mean"],
                    "se": r["before"]["se"],
                    "revised": r["after"]["mean"],
                    "gate": r["gate"]["gain"],
                    "audit": r["audit"]["gain"],
                }
            )
    k = (len(data) + 4) // 5
    retrieval = []
    for arm, pred in live["predictions"].items():
        for g, vector in enumerate(pred):
            order = np.argsort(-np.array(vector), kind="stable")
            retrieval.append(
                {
                    "domain": domain,
                    "seed": seed,
                    "arm": arm,
                    "generation": g,
                    "budget": k,
                    "found": int(panel["y"][order[:k]].sum()),
                    "reviews": int(panel["y"].sum()),
                }
            )
    return rows, observations, retrieval


def evaluate(fresh, ledger, output):
    pending = {(d, s) for d in DOMAINS for s in SEEDS}
    rows, decisions, retrieval = [], [], []
    by_seed = {}
    with ExitStack() as stack:
        streams = [stack.enter_context((ledger / (name + ".jsonl")).open("rb")) for name in STREAMS]
        for line in zip(*streams, strict=True):
            live, child, log = map(json.loads, line)
            key = live["domain"], live["seed"]
            if key not in pending or any((x["domain"], x["seed"]) != key for x in (child, log)):
                raise ValueError("Unexpected assignment")
            pending.remove(key)
            shared = encode(log["arms"])
            if by_seed.setdefault(key[1], shared) != shared:
                raise ValueError("Policies differ across topics")
            x, y, z = compare(live, child, log, fresh[key[0]])
            rows.extend(x)
            decisions.extend(y)
            retrieval.extend(z)
    if pending:
        raise ValueError("Incomplete assignment")
    output.mkdir()
    for key, values in (
        ("rows", rows),
        ("decisions", decisions),
        ("retrieval", retrieval),
        ("summary", summarize(rows)),
    ):
        (output / (key + ".json")).write_bytes(encode(values))


def score(inputs, folder, key, output):
    if output.exists():
        raise FileExistsError(output)
    path = folder / "seal.json"
    if digest(path) != key or path.read_bytes() != encode(receipt(folder)):
        raise ValueError("Invalid seal")
    with tempfile.TemporaryDirectory() as tmp:
        blind = Path(tmp) / "blind"
        if seal(inputs, blind) != key:
            raise ValueError("Blind replay mismatch")
        evaluate(records(inputs, reveal=True)[1], blind, output)
    verified = {"digest": key, "blind_replay": True, "scores": {p.name: digest(p) for p in output.iterdir()}}
    (output / "verified.json").write_bytes(encode(verified))
