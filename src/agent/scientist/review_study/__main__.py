"""Seal all strategies and their shadow predictions before looking up article types."""

import argparse
import json
import tempfile
from contextlib import ExitStack
from pathlib import Path

from .data import PROTOCOL, digest, prepare, snapshot
from .inference import ARMS, DOMAINS
from .policy import probabilities, search, train
from .scoring import evaluate

FILES = ("predictions", "children", "history")
SEEDS = range(24)


def encode(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"


def trajectory(domain, seed, datasets):
    key = f"review-v4/{domain}/{seed}"
    sources = {d: data[0] for d, data in datasets.items() if d != domain}
    local, test, roster = datasets[domain]
    root = {"domain": domain, "seed": seed}
    state = {**root, "arms": {}, "application": {}}
    deployed, children = {}, {}
    base = probabilities(test, [[0.0] * 5])[:, 0].round(12).tolist()
    deployed["base"] = [base] * 5
    for arm in ARMS[:-1]:
        policies, steps = train(arm, sources, key)
        state["arms"][arm] = steps
        # A single application tape. Each proposed version, even if rejected, gets one search.
        versions = [policies[0]] + [s["child"] for s in steps]
        runs = [search(p, local["calibration"], key + "/apply") for p in versions]
        state["application"][arm] = runs
        vectors = [probabilities(test, [r["program"]])[:, 0].round(12).tolist() for r in runs]
        if len(vectors) != 5:
            raise ValueError("Incomplete trajectory")
        children[arm] = vectors[1:]
        deployed[arm] = [vectors[0]]
        for step, vector in zip(steps, vectors[1:], strict=True):
            active = vector if step["final"]["action"] == "accept" else deployed[arm][-1]
            deployed[arm].append(active)
    return (
        dict(**root, pmids=roster["test"], predictions=deployed),
        dict(**root, pmids=roster["test"], predictions=children),
        state,
    )


def receipt(folder):
    return {
        "files": {name: digest(folder / name) for name in ["roster.json", *[f"{k}.jsonl" for k in FILES]]},
        "protocol": digest(PROTOCOL),
        "code": {p.name: digest(p) for p in Path(__file__).parent.glob("*.py")},
    }


def seal(inputs, folder):
    folder.mkdir()
    datasets = {d: prepare(d, rows) for d, rows in snapshot(inputs).items()}
    (folder / "roster.json").write_bytes(encode({d: v[2] for d, v in datasets.items()}).encode())
    with ExitStack() as stack:
        streams = [stack.enter_context((folder / f"{name}.jsonl").open("xb")) for name in FILES]
        for domain in DOMAINS:
            for seed in SEEDS:
                for stream, record in zip(streams, trajectory(domain, seed, datasets), strict=True):
                    stream.write(encode(record).encode())
    path = folder / "seal.json"
    path.write_bytes(encode(receipt(folder)).encode())
    return digest(path)


def verify(folder, key):
    path = folder / "seal.json"
    if digest(path) != key or path.read_bytes() != encode(receipt(folder)).encode():
        raise ValueError("Ledger or implementation differs from seal")


def score(inputs, folder, key, output):
    if output.exists():
        raise FileExistsError(output)
    verify(folder, key)
    with tempfile.TemporaryDirectory() as tmp:
        replay = Path(tmp) / "blind"
        if seal(inputs, replay) != key:
            raise ValueError("Blind replay mismatch")
        verify(replay, key)
        # Score only the fresh matching ledger.
        evaluate(snapshot(inputs, reveal=True), replay, output)
    (output / "verified.json").write_text(
        encode({"seal": key, "replay": True, "files": {p.name: digest(p) for p in output.iterdir() if p.is_file()}}),
        encoding="utf8",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("seal", "score"):
        sub = commands.add_parser(mode)
        sub.add_argument("inputs", type=Path)
        sub.add_argument("ledger", type=Path)
        if mode == "score":
            sub.add_argument("digest")
            sub.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    if args.mode == "seal":
        print(seal(args.inputs, args.ledger))
    else:
        score(args.inputs, args.ledger, args.digest, args.output)
        print(args.output / "summary.json")


if __name__ == "__main__":
    main()
