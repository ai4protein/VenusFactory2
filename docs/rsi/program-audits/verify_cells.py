"""Independent counts and equal-journal oracle for frozen program menus."""

from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations


def _summarize(journals, full):
    wins, harms, mistakes = [0] * 3, [0] * 3, [0] * 3
    ceiling = Fraction()
    strata = defaultdict(list)
    rows = 0
    for j, cases in enumerate(journals):
        total = 0
        for row in cases:
            v = row["v"]
            total += max(v)
            optimal = tuple(k for k in range(3) if v[k] == max(v))
            if len(optimal) == 1:
                wins[optimal[0]] += 1
            for k in range(3):
                if (max(v) > v[0] if k == 0 else v[k] < v[0]):
                    harms[k] += 1
                    mistakes[k] += row["a"] == k
            if not full:
                # With three size-two sets in eight positions, pairwise and
                # triple intersections determine all eight membership counts.
                p, q, r = map(set, row["pairs"])
                key = row["m"], len(p & q), len(p & r), len(q & r), len(p & q & r)
                strata[key].append((j, optimal))
        rows += len(cases)
        ceiling += Fraction(total, len(cases))
    changed, recipients = 0, set()
    for entries in strata.values():
        shift = max(Counter(j for j, _ in entries).values())
        for pos, (j, best) in enumerate(entries):
            donor, other = entries[(pos + shift) % len(entries)]
            if donor != j and other != best:
                changed += 1
                recipients.add(j)
    return dict(rows=rows, wins=wins, harms=harms, mistakes=mistakes,
                oracle=float(ceiling / len(journals)),
                same_optimal_changes=None if full else changed,
                same_changed_journals=None if full else len(recipients))


def verify(panel, menus) -> dict:
    """Use panel order for journal and block positions and donor rotation."""
    if not panel or len(menus) != 27 or any(a not in range(3) for a in menus):
        raise ValueError("Invalid menu panel")
    designs = {"full": [], "ordinary": [], "diverse": []}
    for j, journal in enumerate(panel):
        if not journal:
            raise ValueError("Empty journal")
        for rows in designs.values():
            rows.append([])
        for b, block in enumerate(journal):
            priorities = []
            for m, (row, move) in enumerate(zip(block, menus, strict=True)):
                pairs = tuple(map(frozenset, row["pairs"]))
                if (row["m"] != m or row["a"] != move or len(pairs) != 3
                        or any(len(p) != 2 for p in pairs) or len(row["v"]) != 3
                        or any(v not in range(3) for v in row["v"])):
                    raise ValueError("Invalid menu cell")
                tie = sha256(f"ordinary/{j}/{b}/{m}".encode("ascii")).digest()
                distance = sum(len(x ^ y) for x, y in combinations(pairs, 2)) // 2
                priorities.append((-len(set(pairs)), -distance, tie, m))
            designs["full"][-1].extend(block)
            ordinary = min((tie, m) for _, _, tie, m in priorities)[1]
            designs["ordinary"][-1].append(block[ordinary])
            designs["diverse"][-1].append(block[min(priorities)[-1]])
    return {name: _summarize(rows, name == "full") for name, rows in designs.items()}
