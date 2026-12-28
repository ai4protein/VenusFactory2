"""Independent arithmetic checks on stored trajectories and sensitivity results."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import permutations, product
from math import factorial
import json
from pathlib import Path


def need(ok):
    if not ok:
        raise ValueError("Outcome audit failed")


def read(filename):
    return json.loads(Path(__file__).with_name(filename).read_bytes())


def digest(history):
    return sha256(json.dumps(history, separators=(",", ":")).encode()).hexdigest()


def deletion(task, i, history, rows):
    groups = {a:[] for a in "HAR"}
    for j, h in enumerate(history):
        groups[("H" if h[1]["choice"] == "H" else h[0][0])].append(j)
    profiles = set()
    observed = [r for r, _ in history if not r[-1]]
    need(digest(observed) == rows["drop_errors"][0]["history"])
    for d in range(32):
        retained = []
        for seq in groups.values():
            removed = sum(history[j][0][-1] for j in seq)
            key = lambda j: sha256(f"duel/{task}/{i}/{d}/{j}".encode()).digest()
            retained.extend(sorted(seq, key=key)[removed:])
        profile = digest([history[j][0] for j in sorted(retained)])
        need(profile == rows[f"del{d}"][0]["history"])
        profiles.add(profile)
    return len(profiles)


def check_allocations(audit, probes):
    m = len(probes)
    table = audit["subsets"]
    need(2**m == len(table))
    totals = [[0, 0] for _ in probes]
    for order in permutations(range(m)):
        j = 0
        for bit in order:
            idx = j + 2**bit
            for x in (0, 1):
                totals[bit][x] += table[idx][x]-table[j][x]
            j = idx
    for i, entry in enumerate(audit["attribution"]):
        need([Fraction(n, factorial(m)) for n in totals[i]] ==
             [Fraction(s) for s in entry["value"]])
    observed = tuple(p[0][5] for p in probes)
    need(set(permutations(observed)) == {tuple(p) for p, _ in audit["permutations"]})


def verify():
    report = read("audit.json")
    for name in ("calendar", "blocks"):
        detail = report[name]
        paths = []
        count = 0
        for i, s in enumerate(detail["streams"]):
            row = read(f"{name}{i}.json")
            r = row["challenge"]["4"]
            probes = list(zip(row["checkpoints"][4],
                              [p for p in row["training"] if p["probe"]], strict=True))
            deletion(name, i, probes, r)
            check_allocations(s, probes)
            count += len(probes)
            paths.append([r[f"del{j}"][0]["history"] for j in range(32)])
            for g, stage in [("0", "start"), ("4", "end")]:
                p = row["challenge"][g]["full"]
                info = s[stage]
                need(info["total"] == sum(sum(y["labels"]) for y in p))
                need(info["terminal"] == sum(sum(y["labels"]) for y in p[1::2]))
                need(info["application"] + info["displacement"] == info["total"])
            for q in row["challenge"].values():
                for arm in q.values():
                    for j, a in enumerate(arm):
                        need(len(set(a["read"])) == 2 and a["paid"] == sum(a["labels"]))
                        if j % 2 or j == len(arm)-1:
                            need(a["applied"] == a["read"] and a["paid"] == a["app"])
        print(name, count, "probes", len(set(zip(*paths))), "distinct deletion profiles")
        # Combine two independent half-tables without materializing the full product.
        for j, ep in enumerate(("paid", "terminal")):
            scores = [[v[j] for _, v in s["permutations"]] for s in detail["streams"]]
            first = Counter(map(sum, product(*scores[:4])))
            last = Counter(map(sum, product(*scores[4:])))
            hist = Counter()
            for k in first:
                for l in last:
                    hist[k+l] += first[k]*last[l]
            stats = detail["summary"][ep]
            need(dict(hist) == dict(stats["frequencies"]))
            need(hist.total() == stats["size"])
            need(sum(freq for key, freq in hist.items() if key >= stats["observed"]) ==
                 stats["at_least"])


if __name__ == "__main__":
    verify()
