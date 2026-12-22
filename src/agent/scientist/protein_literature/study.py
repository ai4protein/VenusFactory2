"""Chronological application of the review strategy to new protein literature."""

import json
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path

import numpy as np

from ..review_study import policy
from ..review_study.data import digest, prepare
from ..review_study.govern import close, propose
from . import controller
from .inference import ARMS, DOMAINS

SEEDS = range(24, 48)
PROTOCOL = Path(__file__).resolve().parents[4] / "docs/rsi/PROTEIN_LITERATURE_PLAN.md"
FILES = ("prior.jsonl", "records.jsonl", "history.jsonl", "decisions.json")
STREAMS = ("predictions", "children", "history")


def encode(data):
    return (json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def pinned(folder, name):
    data = (folder / name).read_bytes()
    if f"| {name} | {sha256(data).hexdigest()} |" not in PROTOCOL.read_text(encoding="utf8"):
        raise ValueError(f"Snapshot mismatch for {name}")
    return data


def records(folder, *, reveal=False):
    old = {d: [] for d in ("protein", "imaging", "rehab")}
    fresh = {d: [] for d in DOMAINS}
    seen = set()
    for source, roster in (("prior.jsonl", old), ("records.jsonl", fresh)):
        for line in pinned(folder, source).splitlines():
            row = json.loads(line)
            if (source == "records.jsonl" and row["year"] != 2025) or (
                source == "prior.jsonl" and not 2000 <= row["year"] <= 2024
            ):
                raise ValueError("Wrong publication cohort")
            if (row["year"] >= 2020 and row["year"] < 2025) or (row["year"] == 2025 and not reveal):
                row["review"] = None
            keys = {(k, row[k]) for k in ("title_id", "pmid", "doi") if row[k]}
            if seen & keys or not row["journal"] or not row["pmid"].isdigit():
                raise ValueError("Duplicate or incomplete article")
            seen.update(keys)
            roster[row["domain"]].append(row)
    for name, rows in fresh.items():
        rows.sort(key=lambda r: r["pmid"])
        if not rows or (reveal and any(r["review"] not in (0, 1) for r in rows)):
            raise ValueError(f"Invalid test cohort {name}")
    return old, fresh


def experience(folder):
    outcomes = json.loads(pinned(folder, "decisions.json"))
    gains = {(r["domain"], r["seed"], r["arm"], r["generation"]): r["child_gain"] for r in outcomes}
    if len(gains) != 1440 or len(gains) != len(outcomes):
        raise ValueError("Invalid historical decisions")
    return [
        s for row in pinned(folder, "history.jsonl").splitlines() for s in controller.examples(json.loads(row), gains)
    ]


def train(arm, sources, calibration, models, seed):
    """Only 2000-2019 source blocks, old recipient calibration and historical coefficients."""
    learned = arm in ("veto", "transfer")
    old = "adaptive" if arm == "legacy" else arm
    key = f"protein-literature-v5/{seed}"
    parent = policy.founder()
    deployed = policy.search(parent, calibration, key + "/apply")
    applications = [deployed]
    steps = []
    memory = []
    for i in range(4):
        prefix = f"{key}/{i + 1}"
        child, learn = policy.learn(parent, sources, i, prefix)
        paired = {
            d: [policy.search(p, local["calibration"], f"{prefix}/{d}/verify") for p in (parent, child)]
            for d, local in sources.items()
        }
        shadow = policy.search(child, calibration, key + "/apply")
        applications.append(shadow)
        gate, gate_loss = policy.compare(sources, i, paired, "gate")
        changed = deployed["program"] != shadow["program"]
        context = (True, deployed, shadow, memory, gate)
        before = controller.predict(models["gate"], controller.features(*context))
        preliminary = controller.decide(arm, before, changed) if learned else propose(old, memory, gate)
        audit, audit_loss = policy.compare(sources, i, paired, "audit")
        after = controller.predict(models["audit"], controller.features(*context, audit))
        if learned:
            final = controller.resolve(arm, preliminary, after)
            memory = [*memory, {"gate": gate, "audit": audit}]
        else:
            final, memory = close(old, memory, gate, preliminary, audit)
        incumbent = parent
        if final["action"] == "accept":
            parent, deployed = child, shadow
        steps.append(
            {
                "generation": i + 1,
                "parent": incumbent,
                "child": child,
                "deployed": parent,
                "learn": learn,
                "paired": paired,
                "gate": gate,
                "gate_loss": gate_loss,
                "provisional": preliminary,
                "audit": audit,
                "audit_loss": audit_loss,
                "changed": changed,
                "before": before,
                "after": after,
                "final": final,
            }
        )
    return steps, applications


def designs(past, fresh):
    if any(row["review"] is not None for rows in fresh.values() for row in rows):
        raise ValueError("Unmasked data")
    fit = sorted((r for r in past if r["year"] <= 2009), key=lambda r: (r["year"], r["pmid"]))
    targets = [r for d in DOMAINS for r in fresh[d]]
    x = np.array([r["x"] for r in fit + targets], dtype=float)
    design = policy.basis(x, np.array([r["review"] for r in fit]))[len(fit) :]
    return dict(zip(DOMAINS, np.split(design, np.cumsum([len(fresh[d]) for d in DOMAINS])[:-1]), strict=True))


def predict_arm(design, steps, applications):
    all_pred = [policy.probabilities(design, [run["program"]])[:, 0].round(12).tolist() for run in applications]
    active = [all_pred[0]]
    for step, vector in zip(steps, all_pred[1:], strict=True):
        active.append(vector if step["final"]["action"] == "accept" else active[-1])
    return active, all_pred[1:]


def receipt(folder):
    here = Path(__file__).resolve().parent
    return {
        "protocol": digest(PROTOCOL),
        "code": {
            p.relative_to(here.parent).as_posix(): digest(p)
            for path in (here, here.parent / "review_study")
            for p in path.glob("*.py")
        },
        "files": {f: digest(folder / f) for f in ["models.json", "samples.json", *(s + ".jsonl" for s in STREAMS)]},
    }


def seal(inputs, folder):
    folder.mkdir()
    historical, new = records(inputs)
    donors = {d: prepare(d, historical[d])[0] for d in ("imaging", "rehab")}
    calibration = prepare("protein", historical["protein"])[0]["calibration"]
    matrices = designs(historical["protein"], new)
    samples = experience(inputs)
    models = controller.fit(samples)
    (folder / "samples.json").write_bytes(encode(samples))
    (folder / "models.json").write_bytes(encode(models))
    with ExitStack() as stack:
        files = [stack.enter_context((folder / (name + ".jsonl")).open("xb")) for name in STREAMS]
        for seed in SEEDS:
            runs = {a: train(a, donors, calibration, models, seed) for a in ARMS[:-1]}
            for d, x in matrices.items():
                live, shadow = {}, {}
                for a, (steps, apps) in runs.items():
                    live[a], shadow[a] = predict_arm(x, steps, apps)
                live["base"] = [policy.probabilities(x, [[0.0] * 5])[:, 0].round(12).tolist()] * 5
                header = {"domain": d, "seed": seed, "pmids": [r["pmid"] for r in new[d]]}
                files[0].write(encode({**header, "predictions": live}))
                files[1].write(encode({**header, "predictions": shadow}))
                files[2].write(
                    encode(
                        {
                            "domain": d,
                            "seed": seed,
                            "arms": {a: r[0] for a, r in runs.items()},
                            "applications": {a: r[1] for a, r in runs.items()},
                        }
                    )
                )
    path = folder / "seal.json"
    path.write_bytes(encode(receipt(folder)))
    return digest(path)
