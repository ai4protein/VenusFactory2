"""Evaluate the eligibility of early decision problems under the fixed root only."""

import sys

import heading_blind as b
import heading_review as review
import heading_features as f
import feasibility
import retrieval
from transport import digest, need, pack, write

ROOT = b.ROOT
ANSWER = ROOT / "early.json"
SCREEN = ROOT / "capacity.json"


def inputs(name, item, material):
    """Use the exact stage addresses, never the unissued part of a panel."""
    manifest, matrices, commitments = material
    need(set(item) == {"phase", "rows", "plan"})
    need(item["plan"] == manifest["plan"] and item["phase"] == name)
    disclosed = f.decode(manifest["plan"], name, item["rows"], commitments, manifest["size"])
    y = f.keys(disclosed)
    x = {j: f.panel_without_extra(matrices[j]) for j in y}
    if name == "support":
        for j in x:
            if j >= 224:
                first, second = x[j]
                need(len(y[j][1]) == 4)
                x[j] = first, [*second[:4], None, None, None, None]
    return x, y


def training(material, item):
    x, y = inputs("early", item, material)
    groups = b.a.role.group_sizes(b.load(b.LOCK)["counts"])
    expected = set(groups["fit"])
    for wave in groups["waves"]:
        expected.update(wave["assess"])
        for batch in wave["learn"]:
            expected.update(batch)
    need(set(y) == expected == set(range(164)))
    need(len(groups["target"]) == material[0]["size"] - 224)
    beta = retrieval.fit(x, y, groups["fit"])
    table = retrieval.outcomes(x, y, beta)["mrr"]
    return groups, table, beta


def assess(material, item):
    groups, table, beta = training(material, item)
    result = feasibility.summary(table, groups)
    result.update(
        design=digest(pack(material[0])),
        disclosed=digest(pack(item)),
        coefficients=beta,
        origin=digest(pack(table)),
    )
    return result


def check(require=False):
    material = b.public()
    review.receipt(material[0])
    item = b.load(ANSWER)
    result = assess(material, item)
    need(b.plain(SCREEN).read_bytes() == pack(result))
    if require:
        need(result["qualified"] is True)
    return result


def release(pin):
    need(not any(p.exists() or p.is_symlink() for p in (ANSWER, SCREEN)))
    material = b.public()
    review.receipt(material[0])
    need(f.hexadecimal(pin) and digest(pack(material[0])) == pin)
    item = b.load(b.labels("early"))
    inputs("early", item, material)
    write(ANSWER, item)
    write(SCREEN, assess(material, item))


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--early":
        b.prevent_private([b.labels("early")])
        release(args[1])
    elif args != ["--check"]:
        raise SystemExit("Use --early with design digest or --check")
    b.prevent_private()
    result = check()
    print("eligibility", result["qualified"], "evaluation components", result["target_n"])
    for name, record in result["screen"].items():
        print(name, record["available"], record["journals"])
    print(digest(pack(result)))
