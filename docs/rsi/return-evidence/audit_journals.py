"""Separate journal reconstruction and exact integer quota checks."""
from collections import Counter, defaultdict
import sys

from archive_client import HERE, document, home, need, order, pack, put, read, sha
from prior_pool import other

QUOTA = {"fit": 15, "first": 384, "second": 384}
ASSESS = ("keyword", "title")


def schedule(rows, previous):
    need(all(1920 % x == 0 for x in QUOTA.values()))
    registry, authors = {}, {}
    by, linked = other.journals(rows)
    old = {linked[name] for name in previous["venues"] if name in linked}
    group = defaultdict(list)
    all_aliases = Counter(a for item in rows for a in item["keys"])
    extras = {v for key in ("identities", "expanded", "additional", "web", "common_edit") for v in previous[key]}
    for r in rows:
        key = order("article", r["number"])
        need(key not in registry and r["key"] == key)
        registry[key] = r
        if r["reason"] == "eligible":
            need(r["flags"] == [] and r["reasons"] == [] and r["venues"] and r["people"])
            need(all(all_aliases[v] == 1 and v not in extras for v in r["keys"]))
            journal = linked[r["venues"][0]]
            need(all(linked[k] == journal for k in r["venues"]))
            group[journal].append(key)
            authors[key] = set(r["people"])
    queue = {}
    for h, keys in group.items():
        keys.sort()
        n = min(len(keys) // 2, 6)
        if n:
            queue[h] = [(keys[k], keys[k + 1]) for k in range(0, 2 * n, 2)]
    ranked = sorted(queue, key=lambda name: (int(name not in old), -len(queue[name]), order("assignment", name)))
    tags = (*QUOTA, *ASSESS)
    counts, sets = Counter(), Counter()
    assigns = []
    training = set(previous["people"])
    for h in ranked:
        q = [(counts[tag] * (1920 // total), t, tag) for t, (tag, total) in enumerate(QUOTA.items())
             if counts[tag] < total]
        if q:
            tag = min(q)[2]
            take = min(2, QUOTA[tag] - counts[tag])
        elif h in old:
            continue
        else:
            tag = min((counts[name], sets[name], k, name) for k, name in enumerate(ASSESS))[3]
            take = 6
            need(set(by[h]).isdisjoint(previous["venues"]))
        sets[tag] += 1
        for x, y in queue[h][:take]:
            counts[tag] += 1
            if tag in QUOTA:
                training.update(authors[x], authors[y])
                omit = False
            else:
                omit = not training.isdisjoint(authors[x] | authors[y])
            assigns.append(dict(group=h, role=tag, support=x, target=y, omit=omit, order=order("pair", x, y)))
    return sorted(assigns, key=lambda row: (tags.index(row["role"]), row["order"]))


def validate(case, previous, status):
    roster = schedule(case["records"], previous)
    need(pack(roster) == pack(case["roster"]))
    pubs = [row[k] for row in roster for k in ("support", "target")]
    need(len(set(pubs)) == len(pubs) == 2 * status["pairs"])
    need(len({row["group"] for row in roster}) == status["journals"])
    counts, unmet = {}, []
    for role in (*QUOTA, *ASSESS):
        rows = [r for r in roster if r["role"] == role]
        n, j = len(rows), len({r["group"] for r in rows})
        left = [r for r in rows if not r["omit"]]
        k, g = len(left), len({r["group"] for r in left})
        if role in QUOTA:
            if n < QUOTA[role] or j * 2 < QUOTA[role]:
                unmet.append(role + "_teaching")
        else:
            if n < 48 or j < 24:
                unmet.append(role + "_primary")
            if k < 24 or g < 12:
                unmet.append(role + "_sensitivity")
        counts[role] = dict(pairs=n, journals=j, retained=k, retained_journals=g)
        need(all(status["roles"][role][key] == v for key, v in counts[role].items()))
    need(status["unmet"] == unmet and status["capacity"] == (not unmet))
    return dict(pairs=len(roster), counts=counts, unmatched=unmet, order_digest=sha(pack(roster)))


def run(args):
    import study_sample
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    status = document(study_sample.TABLE, args[1])
    case = document(home() / "allocation.json", status["private"])
    report = validate(case, study_sample.old(), status["sample"])
    source = {name: sha(read(HERE / name)) for name in
              ("audit_journals.py", "split_journals.py", "test_split_journals.py")}
    result = dict(sample=args[1], code=source, **report)
    print("assignment", report["counts"], report["unmatched"])
    print("verified", put(HERE / "allocation.lock", pack(result), args[0] == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
