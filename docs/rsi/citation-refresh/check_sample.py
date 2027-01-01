"""Check the published stop without reading article-level data. Standard library only."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULT = "925c9e115911978e977eb470cb828d4d8f37908303bedeec1da6c3cf99dd08a7"
OLD = "ffaeb016218a402b647505d9c81c4c4a35e5075d4c3b3478bfeb028e645ed67b"
NAMES = "b7aa2ea104716a5810428573caeea4be64fc711d424b291d31b852254b39bf86"
SIZES = dict(fit=256, wave1=128, wave2=128, wave3=128, wave4=128, title=256, byline=256)


def check(cond):
    if not cond:
        raise ValueError("inconsistent citation sample")


def payload(path, pin):
    check(path.is_file() and not path.is_symlink())
    data = path.read_bytes()
    check(sha256(data).hexdigest() == pin)
    return data


def integer(n):
    return type(n) is int and n >= 0


def verify(report):
    source = report["source"]
    counts = source["version_counts"]
    check(all(i.isdigit() and int(i) >= 2 and integer(n) for i, n in counts.items()))
    check(sum(counts.values()) == source["deposits"])
    check(sum(int(i)*n for i, n in counts.items()) == source["rows"])
    hit = report["flow"]
    first, affected = hit["first"], hit["affected"]
    check(set(first) == set(affected) | {"retained"} and len(first) == 9)
    check(sum(first.values()) == source["deposits"] and all(map(integer, first.values())))
    check(all(integer(v) and first[k] <= v <= source["deposits"] for k, v in affected.items()))
    check(len(hit["sources"]) == 14 and {"additional", "additional_intake"} <= set(hit["sources"]))
    check(all(integer(n) and n <= affected["history"] for n in hit["sources"].values()))
    check(sum(hit["sources"].values()) >= affected["history"])
    sample = report["sample"]
    sizes = sample["sizes"]
    check(sample["minimum"] == SIZES and set(sizes) == set(SIZES))
    check(all(integer(n) for group in sizes.values() for n in group.values()))
    check(all(group["works"] >= max(group["protein"], group["days"]) for group in sizes.values()))
    check(sizes["title"]["works"] - sizes["byline"]["works"] in (0, 1))
    n = sum(g["works"] for g in sizes.values())
    check(n == sample["total"] == first["retained"])
    cumulative = 0
    for i, name in enumerate(tuple(SIZES)[:5], 2):
        cumulative += sizes[name]["works"]
        check(10*cumulative >= n*i)
    missing = [k for k, threshold in SIZES.items() if sizes[k]["works"] < threshold]
    check(sample["unmet"] == missing and sample["sufficient"] is (not missing))
    return n, sum(SIZES.values()), tuple(missing)


def audit(root=HERE):
    report = json.loads(payload(root / "intake.json", RESULT))
    check(report["plan"] == NAMES)
    original = json.loads(payload(root / "intake.lock", OLD))
    repaired = json.loads(payload(root / "intake_names.lock", NAMES))
    for k in ("source", "previous", "protection", "previous_code"):
        check(original[k] == repaired[k])
    for name, pin in repaired["code"].items():
        payload(root / name, pin)
    check({k for k, h in original["code"].items() if h != repaired["code"][k]} == {"intake.py"})
    check(json.loads((root / "source.json").read_bytes())["sha256"] == repaired["source"])
    result = verify(report)
    check(result == (1213, 1280, tuple(SIZES)))
    return result


if __name__ == "__main__":
    count, minimum, short = audit()
    print("Stopped before grading,", count, "of", minimum, "required works,", len(short), "groups short")
