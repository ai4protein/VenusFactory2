"""Feasibility only. Reuse exposed pools to size a future direct ranking study."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path


def summarize(rows):
    result = Counter(groups=len(rows), trials=0, offers=0, positive_groups=0, negative_groups=0,
                     positive=0, negative=0, tied=0)
    harm = missed = 0
    for row in rows:
        signs = set()
        for pools in row:
            if len(pools) != 9 or any(len(p) != 16 or any(type(v) is not int or not 0 <= v <= 10000
                                                          for v in p) for p in pools):
                raise ValueError("Invalid ranking credits")
            for start in (0, 3, 6):
                for j in range(1, 16):
                    x, y, z = (pool[j]-pool[0] for pool in pools[start:start+3])
                    result["offers"] += 1
                    if x <= 0:
                        continue
                    result["trials"] += 1
                    signs.add((z > 0)-(z < 0))
                    result["positive" if z > 0 else "negative" if z < 0 else "tied"] += 1
                    harm += max(-z, 0)*(x+y > 0)
                    missed += max(z, 0)*(x+y <= 0)
        result["positive_groups"] += 1 in signs
        result["negative_groups"] += -1 in signs
    if not result["offers"]:
        raise ValueError("Empty panel")
    fraction = Fraction(harm+missed, result["offers"]*200)
    return dict(result, false_continuation_bp=harm, missed_after_withdrawal_bp=missed,
                perfect_review_bound_pp=float(fraction), exceeds_margin=fraction > Fraction(1, 100))


def assess(root):
    def read(folder):
        return json.loads((root/folder/"panel.json").read_bytes())
    inputs = {key: [row["reviews"] for row in read(key)["rows"]]
              for key in ("trial-learning", "generator-inheritance", "index-transfer")}
    old = read("passage-transfer")
    for part in ("train", "test"):
        inputs["passage_"+part] = [[r["pools"]] for r in old[part]]
    current = read("review-inheritance")
    for endpoint in ("expert", "index09"):
        inputs[endpoint] = [row["reviews"] for row in current[endpoint]["rows"]]
    return {k: summarize(v) for k, v in inputs.items()}


if __name__ == "__main__":
    print(json.dumps(assess(Path(__file__).resolve().parents[2]), indent=2, sort_keys=True))
