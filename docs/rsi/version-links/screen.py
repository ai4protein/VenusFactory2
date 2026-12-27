"""Reconstruct bibliographic families, then exclude prior exposure, then rank."""
from collections import Counter, defaultdict
import json

from reader import BASE, PRIVATE, digest, require, save, wire
from recover import collect


class Groups:
    def __init__(self):
        self.parent = {}

    def root(self, key):
        p = self.parent
        p.setdefault(key,key)
        while key != p[key]:
            p[key] = p[p[key]]
            key = p[key]
        return key

    def join(self, x, y):
        a,b = self.root(x), self.root(y)
        if a!=b:
            self.parent[b] = a


def components(papers, pre):
    union = Groups()
    by_alias = {}
    records = {r["number"]:r for r in papers} | pre
    require(len(records)==len(papers)+len(pre),"publication identity collision")
    for key, r in records.items():
        require(key==r["number"],"wrong key")
        union.root(key)
        for other in r["links"]+r["others"]+r.get("family",[]):
            union.join(key,other)
        for k in ("title","doi"):
            if r[k]:
                union.join(key,by_alias.setdefault((k,r[k]),key))
    ids = defaultdict(set)
    for key in union.parent:
        ids[union.root(key)].add(key)
    for keys in ids.values():
        rows = [records[k] for k in sorted(keys & records.keys())]
        med = [r for r in rows if "year" in r]
        ppr = [r for r in rows if "year" not in r]
        require(med,"unattached preprint component")
        yield keys,med,ppr


def schema():
    info = json.loads((BASE/"inventory.json").read_bytes())
    log = json.loads((BASE/"relations.json").read_bytes())
    hashes = set()
    for src in ("MED","PPR"):
        filename="fields-"+src.lower()
        data = (PRIVATE/"inventory"/(filename+".json")).read_bytes()
        require(info["schema"][src]["projection"]==digest(data),"changed field sample")
        hashes.update(json.loads(data)["fingerprints"])
        name="relation-"+src.lower()
        extra=(PRIVATE/"relations"/(name+".json")).read_bytes()
        receipts = [e for e in log["events"] if e["name"]==name and e["stage"]=="ok"]
        require(len(receipts)==1 and receipts[0]["projection"]==digest(extra),"schema check")
        hashes.update(json.loads(extra)["previous"]["fingerprints"])
    from probe import reconcile
    return hashes | reconcile()


def reason(component, prior, probe):
    ids, med, ppr = component
    old, titles, dois, banned, _ = prior
    all_rows = med+ppr
    if ids & old:
        return "known_number"
    if any(bytes.fromhex(r["title"]) in titles for r in all_rows if r["title"]):
        return "known_title"
    if any(r["doi"] in dois for r in all_rows if r["doi"]):
        return "known_doi"
    if any(digest(i.casefold()) in probe for i in ids) or any(
            r[k] in probe for r in all_rows for k in ("doi","title") if r[k]):
        return "schema"
    if any(r["elife"] or r["venue"]==digest("101579614") for r in med):
        return "survey_publisher"
    if any(not r["venue"] for r in med):
        return "missing_journal"
    if any(r["venue"] in banned for r in med):
        return "evaluated_journal"
    if len(med)!=1 or len(ppr)>1:
        return "multiple_records"
    if len(ppr)!=1:
        return "no_preprint"
    m,p=med[0],ppr[0]
    if (m["links"]!=[p["number"]] or p["links"]!=[m["number"]] or p["family_missing"]
            or any(x["others"] or x["ambiguous"] for x in all_rows)):
        return "ambiguous_link"
    if not m["doi"] or not p["doi"] or m["doi"]==p["doi"]:
        return "ambiguous_doi"
    if not m["title"] or not p["title"]:
        return "missing_title"
    if not m["date"] or not p["date"] or p["date"]>m["date"]:
        return "date"
    return "eligible"


def summarize(rows):
    venues = Counter(x["journal"] for x in rows)
    return dict(records=len(rows), journals=len(venues),
                at_least={str(n):sum(size>=n for size in venues.values()) for n in (6,12,24,48)},
                by_year=dict(Counter(x["year"] for x in rows)), largest=max(venues.values(),default=0))


def screen(papers, pre, prior, probe):
    raw, flow, pairs = Counter(), Counter(), []
    for group in components(papers,pre):
        ids, med, ppr = group
        key = reason(group,prior,probe)
        raw[key] += 1
        flow[key] += len(med)
        if key=="eligible":
            m,p=med[0],ppr[0]
            # Independent namespaces. The title scorer receives only PPR keys and tokens.
            pairs.append(dict(q=digest("q/v1/"+m["number"]),doc=digest("d/v1/"+p["number"]),
                 query=m["tokens"],tokens=p["tokens"],asof=m["date"],available=p["date"],
                 journal=m["venue"],literal=m["literal"],year=m["year"],
                 fresh=m["venue"] not in prior[4]))
    pairs.sort(key=lambda x:x["q"])
    require(sum(flow.values())==len(papers) and
            len({r["doc"] for r in pairs})==len({r["q"] for r in pairs})==flow["eligible"],
            "bad partition")
    info = dict(components=dict(raw),flow=dict(flow),pairs=digest(wire(pairs)),
                cohorts={k:summarize(part) for k,part in strata(pairs).items()})
    return pairs,info


def strata(pairs):
    return {"all":pairs, "literal":[x for x in pairs if x["literal"]],
            "fresh":[x for x in pairs if x["fresh"]],
            "literal_fresh":[x for x in pairs if x["fresh"] and x["literal"]]}


def run():
    import history
    from check_dated import verify_closed
    verify_closed()
    med, pre = collect(False)
    prior = history.load()
    pairs, info = screen(med,pre,prior,schema())
    info["history"] = history.summary(prior)
    info["source"] = digest((BASE/"dated_collection.json").read_bytes().replace(b"\r\n",b"\n"))
    save(BASE/"screen.json",info)
    save(PRIVATE/"eligible.json",pairs)
    print(json.dumps(dict(flow=info["flow"],cohorts=info["cohorts"])))
    return prior  # Share only in memory with the subsequent exclusion audit.


if __name__=="__main__":
    run()
