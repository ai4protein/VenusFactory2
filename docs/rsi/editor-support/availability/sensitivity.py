"""Post hoc sensitivity to the definition of a link between questions."""
from collections import Counter, defaultdict
import json
from itertools import combinations
from pathlib import Path
import sys

import projection as p

HERE = Path(__file__).resolve().parent


def partition(adjacency):
    groups = {}
    for root in sorted(adjacency):
        if root in groups:
            continue
        frontier = [root]
        while frontier:
            item = frontier.pop()
            if item not in groups:
                groups[item] = root
                frontier.extend(adjacency[item])
    return groups


def describe(question_articles, selected, denominator):
    graph = {q: set() for q in question_articles}
    for left, right in combinations(graph, 2):
        a, b = question_articles[left], question_articles[right]
        count = len(a & b)
        if count and (denominator is None or denominator*count >= min(len(a), len(b))):
            graph[left].add(right)
            graph[right].add(left)
    full = partition(graph)
    members = Counter(full[q] for q in selected)
    sub = {q: graph[q] & selected for q in selected}
    induced = Counter(partition(sub).values())
    edges = sum(map(len, sub.values()))//2
    # A greedy subset only bounds what might be feasible. It is never scored.
    remaining, kept = set(selected), set()
    while remaining:
        q = min(remaining, key=lambda q: (len(sub[q] & remaining), q))
        remaining -= {q} | sub[q]
        kept.add(q)
    p.check(all(sub[q].isdisjoint(kept) for q in kept))
    return dict(selected=len(selected), components=len(members), largest=max(members.values(),default=0),
                direct_links=edges, induced_components=len(induced),
                largest_induced=max(induced.values(),default=0), greedy_nonadjacent=len(kept))


def calculate():
    recorded = json.loads((HERE/"counts.json").read_bytes())
    banks, digest = p.acquire(False)
    p.check(recorded["projection"] == digest)
    documents = defaultdict(set)
    for q, pid in banks["union"]:
        documents[q].add(pid)
    # All title requests were recovered and passed the original title screen.
    bank = recorded["banks"]["union"]
    p.check(recorded["title_queries"] == recorded["recovered"] == bank["exclusions"]["eligible"])
    events = [json.loads(line) for line in (HERE/"events.jsonl").read_bytes().splitlines()]
    eligible = set()
    for stamp in (e for e in events if "received" in e):
        body = (p.PRIVATE/("page-"+str(stamp["page"]))).read_bytes()
        p.check(p.sha256(body).hexdigest() == stamp["projection"])
        part = json.loads(body)
        p.check(len(part) == stamp["received"] and all(part.values()) and eligible.isdisjoint(part))
        eligible.update(part)
    p.check(sum(len(refs & eligible) for refs in documents.values()) == len(eligible)
            == recorded["recovered"])
    answer = {}
    for threshold in (3, 6, 9, 18, 36):
        use = {q for q, refs in documents.items() if len(refs & eligible) >= threshold}
        table = {name: describe(documents, use, denominator)
                 for name, denominator in (("any", None), ("tenth", 10), ("fifth", 5), ("half", 2))}
        original = bank["at_least"][str(threshold)]
        p.check(table["any"]["components"] == original["components"]
                and table["any"]["largest"] == original["largest"]
                and table["any"]["selected"] == original["n"])
        answer[str(threshold)] = table
    return answer


if __name__ == "__main__":
    p.check(sys.argv[1:] in ([], ["--write"]))
    target = HERE/"sensitivity.json"
    result = calculate()
    if sys.argv[1:] and not target.exists():
        with target.open("x", encoding="utf-8", newline="\n") as f:
            print(json.dumps(result, indent=2, sort_keys=True), file=f)
    p.check(json.loads(target.read_bytes()) == result)
    print(result["9"])
