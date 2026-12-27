"""Compare all historical reset decisions with the order of each fit reversed.

Use the same weights and observations. This diagnostic is sensitive only to
numerical or implementation dependence on the ordering of a fixed history.
"""
from collections import Counter
from hashlib import sha256
import json

from bank import ac, check, HERE, load
from check_returns import histories
from pilot import digest, read, runner


def compare(formula, parent, offers, records):
    first = ac.votes(ac.Update(parent, formula, records), offers)
    last = ac.votes(ac.Update(parent, formula, records[::-1]), offers)
    return first, [(i,a,b) for i,(a,b) in enumerate(zip(first,last,strict=True)) if a != b]


def verify(batch, result):
    cases = Counter()
    first_differences = []
    for parent in ac.PARENTS:
        fits = histories(parent, batch)
        for panel, offset in (("first",40),("second",50)):
            offers = batch(3,range(offset,offset+10)).offers
            for i, formula in enumerate(result["formulas"]):
                for mode in ("linked","reassigned"):
                    h = sha256()
                    for j, records in enumerate(fits[mode]):
                        actions, changes = compare(formula, parent, offers, records)
                        h.update("".join(actions).encode("ascii"))
                        cases["votes"] += len(actions)
                        cases["batches"] += 1
                        cases["differences"] += len(changes)
                        cases["affected_batches"] += int(bool(changes))
                        for pos,a,b in changes[:max(0,100-len(first_differences))]:
                            first_differences.append([panel, parent, i, mode, j, pos, a,b])
                    registered = result[panel]["scores"][parent][str(i)][mode]
                    check(h.hexdigest() == registered["hash"], "Original ballot digest mismatch")
    return dict(counts=dict(cases), first_100=first_differences)


if __name__ == "__main__":
    frozen = read(HERE/"results.json")
    check(frozen["seal"] == digest(HERE/"sealed.json"), "Bad seal")
    verified = verify(load()[0], frozen)
    verified["results"] = digest(HERE/"results.json")
    path = HERE/"stability.json"
    if not path.exists():
        runner.save(path, verified)
    check(read(path) == verified, "Stability changed")
    print(json.dumps(verified["counts"]))
    if verified["counts"]["differences"]:
        raise SystemExit("Report order dependence before interpreting the comparison")
