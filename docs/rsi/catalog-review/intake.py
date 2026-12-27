"""Anonymous, dated outlet blocks for evaluating search coverage forecasts."""
from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
import json
import re

import access as a
from access import log, need, normal, pack, sha


def records(year, stage):
    items = []
    total = None
    cursor = "*"
    for j in range(140):
        request = a.url.urlencode(dict(query=a.QUERY.format(year), format="json", resultType="lite",
                                       pageSize=1000, cursorMark=cursor))
        data = json.loads(a.fetch("search?"+request, stage+"-"+str(year)+"-"+str(j)))
        count = data["hitCount"]
        need(0 < count <= 140000 and (total is None or total == count))
        total = count
        rows = data.get("resultList", {}).get("result", [])
        items.extend(rows)
        following = data.get("nextCursorMark")
        log("page", stage=stage, year=year, page=j, n=len(rows), expected=count,
            cumulative=len(items), more=bool(following))
        if len(items) == count or not rows or not following or cursor == following:
            break
        cursor = following
    n = len(items)
    unique = len({row.get("id") for row in items})
    print("search", year, "returned", n, "distinct", unique, "reported", total, flush=True)
    need(unique == total and all(row["source"] == "MED" for row in items))
    return reconcile([fields(row, year) for row in items], total, stage, year), total


def reconcile(rows, total, stage, year):
    by_key = {}
    for r in rows:
        pmid = r[0][0]
        need(pmid.isdecimal() and by_key.setdefault(pmid,r) == r)
    need(len(by_key) == total)
    log("membership", stage=stage, year=year, returned=len(rows), distinct=total,
        exact_repeats=len(rows)-total)
    return list(by_key.values())


def tag(*parts):
    return sha("|".join(parts).encode())


def fields(r, year):
    title = r.get("title") or ""
    keys = tuple(normal(r.get(k)) for k in ("id","doi","title","pmcid"))
    journal = tuple(normal(r.get(k)) for k in ("journalIssn","journalTitle"))
    names = sorted({normal(s) for s in (r.get("authorString") or "").split(",")
                    if len(normal(s)) >= 4 and normal(s) not in ("etal","anonymous","others")})
    when = r.get("firstPublicationDate") or ""
    label = int(bool(re.search(r"(?<!\w)proteins?(?!\w)", title, re.I)))
    return keys, journal, tuple(names), when, year, label


def frame(years, stage):
    with a.ThreadPoolExecutor(max_workers=min(4, len(years))) as pool:
        pages = list(pool.map(lambda year: records(year, stage), years))
    raw = [r for records_, _ in pages for r in records_]
    return raw, dict(hit=[t for _,t in pages], returned=[len(v) for v,_ in pages],
                     years=list(years), digest=sha(pack(sorted(raw))))


def eligible(records):
    seen = Counter((j, key) for keys, *_ in records for j, key in enumerate(keys) if key)
    outlets = defaultdict(list)
    reasons = Counter()
    for keys, outlet, people, day, year, label in records:
        if not all(keys[:3]) or not all(outlet):
            reasons["incomplete"] += 1
        elif any(seen[j,key] > 1 for j,key in enumerate(keys) if key):
            reasons["duplicate"] += 1
        elif not 2 <= len(people) <= 60:
            reasons["names"] += 1
        elif not re.fullmatch(str(year)+r"-[0-9]{2}-[0-9]{2}", day):
            reasons["date"] += 1
        else:
            need(date.fromisoformat(day).year == year)
            outlets[outlet].append((day, keys[0], people, label))
            reasons["kept"] += 1
    forms = Counter((k,x) for journal in outlets for k,x in enumerate(journal))
    clean = {j:v for j,v in outlets.items() if all(forms[k,x] == 1 for k,x in enumerate(j))}
    return clean, dict(records=dict(reasons), outlets=len(outlets), unambiguous=len(clean))


def extract(rows):
    # Keep one paper per day and discard further papers from a team sharing
    # two name signatures with any selected paper. Never consult the label.
    chosen, teams, days = [], set(), set()
    for day, pmid, names, label in sorted(rows, key=lambda v:(v[0], tag("day-v1",v[1]))):
        if day in days:
            continue
        pairs = set(combinations(names,2))
        if pairs & teams:
            continue
        days.add(day)
        teams.update(pairs)
        chosen.append(label)
        if len(chosen) == 12:
            return [sum(chosen[i:i+3]) for i in range(0,12,3)], teams
    return None


def groups(teams):
    parent = list(range(len(teams)))
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    membership = {}
    for i, pairs in enumerate(teams):
        for pair in pairs:
            j = membership.setdefault(pair,i)
            left, right = root(i), root(j)
            parent[max(left,right)] = min(left,right)
    return [root(i) for i in range(len(teams))]


def journals(raw):
    pool, report = eligible(raw)
    ready = [(j,extract(pool[j])) for j in sorted(pool, key=lambda k:tag("outlet-v1",*k))]
    return [(j,c) for j,c in ready if c], dict(report, sufficient=sum(bool(c) for _,c in ready))
