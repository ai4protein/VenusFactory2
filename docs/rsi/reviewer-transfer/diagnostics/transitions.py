"""Exploratory action transitions on two released panels. No refit or new labels."""
from pathlib import Path
import json
import sys
from hashlib import sha256

BASE = Path(__file__).resolve().parent
OUT = BASE / "transitions.json"
CELL = 48 * 6_000_000**2
NAMES = ("keep", "install", "restore")


def need(x):
    if not x:
        raise ValueError("Transition accounting mismatch")


def read(name, pin):
    raw = (BASE.parent / name).read_bytes()
    need(sha256(raw).hexdigest() == pin)
    return json.loads(raw)["periods"]


def changes(cases, source, target, expected):
    buckets = {a + "_" + b: [] for a in NAMES for b in NAMES}
    for row, left, right in zip(cases, source, target, strict=True):
        need(len(row) == len(left) == len(right) == 9)
        for costs, i, j in zip(row, left, right, strict=True):
            buckets[NAMES[i] + "_" + NAMES[j]].append(costs[i]-costs[j])
    scale = 10000/(CELL * len(cases)*9)
    total = sum(map(sum, buckets.values()))
    need(9*total == expected)
    out = {}
    for key, values in buckets.items():
        up, down = sum(x for x in values if x > 0), sum(x for x in values if x < 0)
        out[key] = dict(count=len(values), better=sum(x > 0 for x in values),
                        tied=values.count(0), worse=sum(x < 0 for x in values),
                        positive=up*scale, negative=down*scale, net=sum(values)*scale)
    return dict(gain=total*scale, moves=out)


def compare(paths, results, mode, g):
    scores = results[mode]["losses"]["matched"]
    profiles = []
    for line, values in zip(paths["rules"]["matched"], scores, strict=True):
        a, b = line[g-1][mode], line[g][mode]
        need(line[2][mode] == paths["rules"]["matched"][0][2][mode])
        profiles.append(changes(results["cases"], a, b, sum(values[g-1])-sum(values[g])))
    values = [line["gain"] for line in profiles]
    gain = sum(values)/3
    original = results[mode]["arms"]["matched"]
    need(abs(original[g]["gain"]-original[g-1]["gain"]-gain) < 1e-9)
    # Replace only one revision by its previous choices, holding others fixed.
    return dict(gain=gain, lines=profiles, without_revision=[gain-x/3 for x in values])


def run():
    proposals = read("choices.json", "44a664b51d3d6dd080feb960322660eb326043446848a98a5625bd90a0ec7639")
    results = read("results.json", "2c4ca4d66a860159b2fc9666ef4163047ca51e1459131eb038fce7336941a7ac")
    return [{m: [compare(p, r, m, g) for g in (3, 4)] for m in ("fixed", "adaptive", "free")}
            for p, r in zip(proposals, results, strict=True)]


if __name__ == "__main__":
    need(sys.argv[1:] in (["--create"], ["--check"]))
    raw = json.dumps(run(), allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    if sys.argv[1] == "--create":
        with OUT.open("xb") as f:
            f.write(raw)
    need(OUT.read_bytes() == raw)
    print(sha256(raw).hexdigest())
