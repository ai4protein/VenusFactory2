"""Recalculate the support analysis, verify every choice and report the margins."""
import json
from pathlib import Path

import independent
import support


def main():
    recorded = json.loads(Path(__file__).with_name("results.json").read_bytes())
    support.require(recorded == support.compute(), "Reproduction mismatch")
    print(independent.verify(recorded))
    years = recorded["years"]
    blocks = []
    # One more top-ten hit gives ten points. There are four scoring pools.
    factor = 10 / (4 * 60 * 6 * 8)
    for year, record in years.items():
        blocks.extend(record["snapshots"])
        values = {k: round(v*factor/5, 6) for k, v in record["driver_sums"].items()}
        print(year, values, "fixed", [round(x*factor, 6) for x in record["fixed"]],
              "year ceiling", round(record["overall_best"]["score"] * factor, 6))
    same = sum(len({(x["full"]["j"], x["full"]["k"]) for x in b}) == 1 for b in blocks)
    print("Single maximizer selected for all targets", same, "of", len(blocks))
    for i, point in enumerate(support.TARGETS):
        pairs = [block[i] for block in blocks]
        summary = {k: round(sum(x[k]["score"] for x in pairs)*factor/len(years), 6)
                   for k in support.NAMES}
        counts = {key: sum(x["full"][key] for x in pairs)
                  for key in ("benefit", "cost", "changed", "won", "lost")}
        for x in pairs:
            selected = x["full"]
            support.require(selected["benefit"] - selected["cost"] ==
                            selected["score"] - x["start"]["score"], "Loss accounting")
        print("j,k", point, summary, counts)
        for key in ("actions", "errors", "ties"):
            print(key, {name: [sum(x[name][key][a] for x in pairs) for a in range(3)]
                        for name in ("start", "full")})
    print("Screen", recorded["screen"])


if __name__ == "__main__":
    main()
