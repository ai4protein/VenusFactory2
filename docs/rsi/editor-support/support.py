"""Test the support for editing a literature rule on historical reviews only."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.evidence_lab import operator_episodes as panels

TARGETS = ((20, 0), (0, 0), (10, 0), (10, 2), (10, -2))
GRID = [(j, k) for j in range(21) for k in range(-4, 5)]
NAMES = ("start", "axis", "full", "rotate", "ceiling")
PLAN = "af25c15081f00ba4c73c1e0150fa42214c602cbffa264076e511ac5d51b2c14f"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def observations(year, index, split):
    """Columns are G sum, A sum, B sum and C sum, expressed in integer hits."""
    def hits(topics):
        raw = np.array([index[t] for t in topics], dtype=np.int64)
        require(raw.shape == (len(topics), 6, 9, 16) and not (raw % 1000).any(), "Hit scale")
        return raw // 1000

    prior = hits(split["prior"])
    groups = split["adaptation"] + split["training"]
    require(len(prior) == 17 and len(groups) == 70 and
            len(set(groups + split["prior"])) == 87, "Split overlap")
    totals = prior.sum(axis=(0, 1, 2))
    actual = hits(groups)
    indices = np.empty((70, 6, 16), dtype=np.int64)
    for pos, topic in enumerate(groups):
        for query in range(6):
            prefix = f"vf-editor-support|{year}|{topic}|{query}|".encode("ascii")
            indices[pos, query] = sorted(range(16), key=lambda i: sha256(prefix + str(i).encode()).digest())
    order = np.take_along_axis(actual, indices[:, :, None, :], axis=3)
    gap = order[..., 1::2] - order[..., ::2]
    previous = totals[indices[..., 1::2]] - totals[indices[..., ::2]]
    values = np.stack((previous, gap[:, :, :5].sum(axis=2), gap[:, :, 5:7].sum(axis=2),
                       gap[:, :, 7:].sum(axis=2)), axis=-1)
    return np.split(values.reshape(70, 48, 4), [10, 22, 34, 46, 58])


def decisions(rows):
    g, a, b, _ = rows.reshape(-1, 4).T
    j, k = np.array(GRID, dtype=np.int64).T[:, :, None]
    admission = 5*j*g + (20-j)*918*a + 5*k*abs(5*g-918*a)
    retention = 7*j*g + (20-j)*918*(a+b)
    return np.where(admission > 0, 1+(retention > 0), 0)


def relabel(c, actions):
    """Give each decision the next final result of its own action in the group."""
    out = c.copy()
    for group in range(0, c.size, 48):
        for code in range(3):
            loc = group + np.flatnonzero(actions[group:group+48] == code)
            out[loc] = np.roll(c[loc], -1)
    return out


def returns(actions, trial, terminal):
    return (actions > 0)*trial + (actions == 2)*terminal


def best(totals, target, single=False):
    j, k = target
    order = [i for i, (_, r) in enumerate(GRID) if not single or r == k]
    return min(order, key=lambda i: (-int(totals[i]), abs(j-GRID[i][0])+5*abs(k-GRID[i][1]), i))


def metrics(index, before, acts, rewards, c):
    j, k = GRID[index]
    selected = acts[index]
    change = rewards[index] - rewards[before]
    bad = np.where(selected == 2, c < 0, c > 0)

    def counts(codes):
        return np.bincount(codes, minlength=3).tolist()

    return dict(j=j, k=k, score=int(rewards[index].sum()), actions=counts(selected),
                errors=counts(selected[bad]), ties=counts(selected[c == 0]),
                changed=int((selected != acts[before]).sum()), won=int((change > 0).sum()),
                lost=int((change < 0).sum()), benefit=int(change[change > 0].sum()),
                cost=-int(change[change < 0].sum()))


def snapshot(train, test):
    fit_b, fit_c = train.reshape(-1, 4).T[2:]
    b, c = test.reshape(-1, 4).T[2:]
    past, now = decisions(train), decisions(test)
    historical = returns(past, fit_b, fit_c).sum(axis=1)
    rewards = returns(now, b, c)
    scores = rewards.sum(axis=1)
    reports = []
    for target in TARGETS:
        start = GRID.index(target)
        sham = relabel(fit_c, past[start])
        scrambled = returns(past, fit_b, sham).sum(axis=1)
        require(historical[start] == scrambled[start], "Changed target return")
        choices = dict(start=start, axis=best(historical, target, True), full=best(historical, target),
                       rotate=best(scrambled, target), ceiling=best(scores, target))
        reports.append({k: metrics(i, start, now, rewards, c) for k, i in choices.items()})
    return reports, scores, int((b+c).sum())


def year_report(blocks):
    total = np.zeros(len(GRID), dtype=np.int64)
    snapshots = []
    always = 0
    for train, test in zip(blocks[:-1], blocks[1:], strict=True):
        records, scores, forced = snapshot(train, test)
        snapshots.append(records)
        total += scores
        always += forced
    winner = int(np.argmax(total))
    j, k = GRID[winner]
    drivers = {key: sum(target[key]["score"] for block in snapshots for target in block)
               for key in NAMES}
    starts = [sum(block[t]["start"]["score"] for block in snapshots) for t in range(len(TARGETS))]
    require(sum(starts) == drivers["start"] and drivers["ceiling"] >= 5*int(total[winner]),
            "Reference scores")
    checks = dict(rotation=drivers["full"] > drivers["rotate"],
                  axis=drivers["full"] > drivers["axis"],
                  fixed=drivers["full"] > 5*max(starts))
    return dict(snapshots=snapshots, overall_best=dict(j=j, k=k, score=int(total[winner])),
                always=always, driver_sums=drivers, fixed=starts, checks=checks)


def compute():
    protocol = (HERE/"PROTOCOL.md").read_bytes().replace(b"\r\n", b"\n")
    require(sha256(protocol).hexdigest() == PLAN, "Check protocol version")
    old = panels._history()
    split = panels.development()[0]["splits"]
    years = {y: year_report(observations(y, old[y], split[y])) for y in sorted(old)}
    return dict(protocol=PLAN, sources=panels.SOURCES, targets=[list(t) for t in TARGETS],
                years=years, screen=all(all(rec["checks"].values()) for rec in years.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = compute()
    out = HERE/"results.json"
    if args.write and not out.exists():
        with out.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
    require(json.loads(out.read_bytes()) == result, "Historical diagnostic differs")
    for y, report in result["years"].items():
        print(y, report["driver_sums"], report["fixed"], report["overall_best"], report["checks"])
    print("Joint screen", result["screen"])


if __name__ == "__main__":
    main()
