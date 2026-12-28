"""Post hoc attribution. Never propose a change to the locked design."""
from fractions import Fraction as F
from itertools import combinations
import json
import sys

from evaluate import BASE, block, clean, indices, read
from inventory import HERE, digest, pack, require, save

AUDIT = "8e3b929ab5e09ccbc29b4683d6c0125b4818703dcef2315dc604f802fff3a83b"
PAIRS = list(combinations(range(8), 2))


def controls(y, selected):
    """Linear coefficients on the eight rows. Use exact rational arithmetic."""
    s = sum(y[i] for i in selected)
    m = sum(y) - s
    if s == 2 or not m:
        return (F(0),)*8, (F(0),)*8
    observed = tuple((F(1, 2)-F(1-flag, 2-s) if i in selected else F(flag, m)-F(1, 6))
                     for i, flag in enumerate(y))
    multiplier = F(6-m, 6)+F(s, 2)
    expected = tuple(multiplier*(F(1, s+m) if flag else -F(1, 8-s-m)) for flag in y)
    return observed, expected


def matched(history, parent):
    """The mean pre-normalization signal conditional on article flags and yield."""
    from agent.scientist.evidence_lab.reading_editor import blend
    import math
    joint, generic = [F(0)]*6, [F(0)]*6
    for matrix, label in history:
        observed, expected = controls(label, indices(parent, matrix))
        for j, rank in enumerate(zip(*matrix.ranks)):
            for coef, result in ((observed, joint), (expected, generic)):
                result[j] += sum(x*c for x, c in zip(rank, coef))
    def revise(numbers):
        scale = math.lcm(*(v.denominator for v in numbers))
        return blend(parent, tuple(int(v*scale) for v in numbers), 60)
    return revise(joint), revise(generic), revise([a-b for a,b in zip(joint, generic)])


def count(rule, data):
    return sum(sum(y[i] for i in indices(rule, p)) for p, y in data)


def collect(panel, decisions):
    cells = []
    for w in range(1, 5):
        for s in range(8):
            example = block(panel, w, s)
            training = list(map(read, example.history))
            assessed = list(map(read, example.test))
            order = sorted(range(7), key=lambda i: -count(BASE[i], training))
            for j, parent in enumerate(BASE):
                joint, generic, residue = matched(training, parent)
                stored = decisions[(w-1)*8+s][j]
                require(list(joint.weights) == stored["paired"][0]["w"])
                ranks = dict(frozen=parent, paired=joint, conditional=generic, residual=residue)
                hits = {k: count(p, assessed) for k, p in ranks.items()}
                changes = sum(set(parent.choose(m)) != set(joint.choose(m)) for m,y in assessed)
                cells.append(dict(period=w+1, stream=s, parent=j+1, prior_rank=order.index(j)+1,
                                  trials=len(assessed), changed=changes, hits=hits))
    return cells


def average(cells):
    results = {}
    for key in ("paired", "conditional", "residual"):
        increments = [x["hits"][key]-x["hits"]["frozen"] for x in cells]
        results[key] = sum(F(g, x["trials"]) for g,x in zip(increments, cells))/len(cells)
        results[key+"_net"] = sum(increments)
    results["count"] = sum(x["trials"] for x in cells)
    results["changed"] = sum(x["changed"] for x in cells)
    return results


def summary(cells):
    # Break earlier-yield ties by the same lower index convention as the selector.
    return clean(dict(overall=average(cells),
                      parent=[average([c for c in cells if c["parent"] == i]) for i in range(1,8)],
                      prior=[average([c for c in cells if c["prior_rank"] in ranks])
                             for ranks in ((1,2), (3,4,5), (6,7))],
                      detailed=cells))


def inputs():
    def pinned(name, checksum):
        raw = (HERE/name).read_bytes()
        require(digest(raw) == checksum)
        return json.loads(raw)
    lock = pinned("analysis.lock", AUDIT)
    earlier = pinned("projection.lock", lock["projection"])
    return (pinned("panel.json", earlier["panel"]), pinned("decisions.json", lock["decisions"]),
            pinned("summary.json", lock["summary"]))


def main():
    panel, decisions, _ = inputs()
    data = summary(collect(panel, decisions))
    path = HERE/"conditioning.json"
    if sys.argv[1:] == ["--save"]:
        save(path, data)
    else:
        require(len(sys.argv) == 1)
    require(path.read_bytes() == pack(data))
    print({k:v for k,v in data.items() if k != "detailed"})
    print(digest(pack(data)))


if __name__ == "__main__":
    main()
