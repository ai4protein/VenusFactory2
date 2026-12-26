"""Read-only reconstruction of the two released numerical bibliographic panels.

From the checkout root pass the local review cache as the only argument. The only
outputs are aggregate numerical checks. This program makes no remote requests.
"""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode

W = Path(__file__).resolve().parents[4]
HERE = Path(sys.argv[1]).resolve() if __name__ == "__main__" and len(sys.argv) == 2 else None
STUDY = W / "docs/rsi/review-inheritance"
sys.dont_write_bytecode = True
sys.path.insert(0, str(W))
from scripts.evidence_lab.attribution_corpus import _normal
from scripts.evidence_lab.relish_corpus import ranks
from scripts.evidence_lab.passage_panel import _history as prior_to_passage

SOURCE = "greekc_triage_training_v02.tsv"
ORIGIN = f"https://zenodo.org/api/records/2562939/files/{SOURCE}/content"
PIN = "c0a50da70064a851a4068a3bbecd633266c3de7040462e80212f281a5a02bd6a"
SOURCE_META = "dc397368ce13d99d398cb57cf37bc5013c0e37b601ed36444a168119207dadaa"
PASSAGES = {
    "data_2006_trec2006.raw.relevance.tsv.txt": "0b12dfbfc7d5c5bc2ab6fd8299ad51b76a65bddbd032c5f9e6cd796574bd025a",
    "data_2007_trecgen2007.all.judgments.tsv.txt": "4a97c55e86a4d85b1692a3584c53a6f264c89c5f0568afb92c8bc887f88269d5",
}
HOST = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
INDEX = HERE / "index09" if HERE else None
QUERY = '("protein"[Title] OR "proteins"[Title]) AND english[la] AND {}[dp] AND medline[sb]'
METHODS = [(1,), tuple(range(5)), (0,), (2,), (3,), (4,), *combinations(range(5), 2)]


def check(valid):
    if not valid:
        raise ValueError


def fingerprint(x):
    return sha256(json.dumps(x, separators=(",", ":"), sort_keys=True,
                            ensure_ascii=False).encode()).hexdigest()


def unique(items):
    obj = dict(items)
    check(len(obj) == len(items))
    return obj


def read(path, checksum=None):
    check(path.is_file() and not path.is_symlink())
    data = path.read_bytes()
    if checksum is not None:
        check(sha256(data).hexdigest() == checksum)
    return data


def obj(path, checksum=None):
    return json.loads(read(path, checksum), object_pairs_hook=unique)


def order(prefix, values):
    return sorted(values, key=lambda pid: sha256((prefix+"|"+pid).encode("ascii")).hexdigest())


def logs(local, name):
    raw = read(local)
    check(raw == read(STUDY / name))
    return [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]


def transport(events, endpoint, path, **params):
    url = HOST+endpoint+".fcgi?"+urlencode(dict(db="pubmed", tool="VenusFactory2Bibliometrics", **params))
    request = sha256(url.encode()).hexdigest()
    ok = [row["projected"] for row in events if row.get("request") == request and
          row["endpoint"] == endpoint and "error" not in row]
    checksum = sha256(read(path)).hexdigest()
    check(ok == [checksum])
    return checksum


def older():
    blocked, names, _ = prior_to_passage(HERE.parent / "expert-validation")
    base = HERE.parent / "passage-validation"
    for name, checksum in PASSAGES.items():
        for row in read(base / name, checksum).splitlines():
            if row.strip() and not row.lstrip().startswith(b"#"):
                match = re.match(rb"\s*\d+\s+([1-9][0-9]*)\s", row)
                check(match is not None)
                blocked.add(match.group(1).decode("ascii"))
    pages = obj(base / "pages.json")
    check(fingerprint(pages) == "9a98c2279b05b681c70fed8f0e6392efc315a54b4d52fa81481ab002eb459040")
    for filename, checksum in pages.items():
        names.update(_normal(v) for v in obj(base / "titles" / filename, checksum).values())
    names.discard("")
    check((len(blocked), len(names)) == (1721175, 177100))
    return blocked, names


def acquisition(source, old_ids, old_titles):
    check(fingerprint(source) == SOURCE_META)
    raw = read(HERE / SOURCE, PIN)
    requests = logs(HERE / "requests.jsonl", "archive.jsonl")
    check(any(row["url"] == ORIGIN and row.get("sha256") == PIN and row.get("size") == len(raw)
              and row.get("status") == 200 and "error" not in row for row in requests))
    labels = {}
    for record in raw.splitlines():
        pid, _, label = record.split(b"\t")
        check(pid.isdigit() and not pid.startswith(b"0") and label in (b"0", b"1"))
        pid = pid.decode("ascii")
        check(pid not in labels)
        labels[pid] = int(label)
    check(len(labels) == 12604)
    ids = sorted(labels, key=int)
    pages = obj(HERE / "pages.json")
    check(fingerprint(pages) == source["pages_sha256"])
    events = logs(HERE / "metadata.jsonl", "titles.jsonl")
    titles = {}
    check(len(pages) == 85)
    for page, start in enumerate(range(0, len(ids), 150)):
        subset = ids[start:start+150]
        path = HERE / "titles" / f"{page:04d}.json"
        checksum = transport(events, "efetch", path, id=",".join(subset), retmode="xml")
        check(pages[path.name] == checksum)
        batch = obj(path, checksum)
        check(set(batch) <= set(subset) and all(type(s) is str for s in batch.values()))
        titles.update({k:_normal(s) for k,s in batch.items()})
    missing = dict(absent=[p for p in ids if p not in titles],
                   empty=[p for p in ids if p in titles and not titles[p]])
    check(obj(HERE / "missing.json") == missing)
    titles.update(dict.fromkeys(missing["absent"], ""))
    check(fingerprint(titles) == source["titles_sha256"])
    repeats = Counter(titles.values())
    remaining = set(labels) - old_ids
    valid = {p for p in remaining if titles[p] and titles[p] not in old_titles and repeats[titles[p]] == 1}
    selected = order("vf-review-triage-order", valid)
    ordered = [(p,titles[p],labels[p]) for p in selected]
    check(fingerprint(ordered) == source["rows_sha256"] and len(ordered) == source["eligible"])
    return selected, titles, labels


def expert_groups(ordered, titles, labels, meta):
    reserved = ordered[:1200]
    seeds = [p for p in reserved if labels[p] == 1][:6]
    n, rem = divmod(len(ordered)-1200, 198)
    check(len(seeds) == 6 and n >= 30)
    flat = ordered[1200:1200+198*n]
    check(set(flat).isdisjoint(reserved) and len(set(flat)) == len(flat))
    groups = [[flat[i:i+22] for i in range(j,j+198,22)] for j in range(0,len(flat),198)]
    info = dict(reference=1200, shared_queries=6, groups=n, candidates=len(flat),
                positives=sum(labels[p] for p in flat), remainder=rem,
                assignment=fingerprint([seeds,groups]),
                records=fingerprint([(p,titles[p],labels[p]) for p in ordered]))
    check(info == meta)
    return [(seeds, buckets) for buckets in groups]


def indexed_source():
    events = logs(INDEX / "metadata.jsonl", "index09.jsonl")
    periods = ("2009/01/01:2009/03/31", "2009/04/01:2009/06/30",
               "2009/07/01:2009/09/30", "2009/10/01:2009/12/31", "2009")
    roster = set()
    for period in periods:
        path = INDEX / (period[:7].replace("/", "-")+".json")
        count_only = period == "2009"
        check_hash = transport(events, "esearch", path, retmode="json", term=QUERY.format(period),
                               retmax=0 if count_only else 9999)
        data = obj(path, check_hash)
        ids = data["ids"]
        check(data["period"] == period and len(set(ids)) == len(ids))
        check(type(data["total"]) is int and data["total"] > 0)
        if count_only:
            check(not ids and len(roster) == data["total"])
        else:
            check(all(re.fullmatch("[1-9][0-9]*", p) for p in ids))
            check(len(ids) == data["total"] <= 9999)
            roster.update(ids)
    ordered = sorted(roster, key=int)
    check(ordered == obj(INDEX / "identifiers.json"))
    manifest = obj(INDEX / "records.json")
    check(len(ordered) == manifest["total"] and len(manifest["pages"]) == (len(ordered)+119)//120)
    items = {}
    for page, start in enumerate(range(0, len(ordered), 120)):
        subset = ordered[start:start+120]
        path = INDEX / "records" / f"{page:04d}.json"
        checksum = transport(events, "efetch", path, id=",".join(subset), retmode="xml")
        check(checksum == manifest["pages"][path.name])
        rows = obj(path, checksum)
        check(len(rows) == len(subset) and {r["id"] for r in rows} == set(subset))
        for item in rows:
            check(set(item) == {"id","title","method","completed","descriptors","qualified"})
            check(type(item["completed"]) is int and type(item["title"]) is str)
            for key in ("descriptors", "qualified"):
                values = item[key]
                check(type(values) is list and values == sorted(set(values)))
                check(all(isinstance(v,str) and v and v == v.strip() for v in values))
            items[item["id"]] = item
    check(set(items) == roster)
    return items, fingerprint(manifest)


def index_groups(items, source, prior, names, meta):
    titles = {pid:_normal(row["title"]) for pid,row in items.items()}
    same = Counter(titles.values())
    eligible = set(items)
    removed = {}
    filters = [
        ("nonmanual", lambda p: items[p]["method"] == "Manual"),
        ("year", lambda p: 2009 <= items[p]["completed"] <= 2011),
        ("keyword", lambda p: bool({"protein","proteins"}.intersection(titles[p].split()))),
        ("prior_id", lambda p: p not in prior),
        ("prior_title", lambda p: titles[p] not in names),
        ("alias", lambda p: same[titles[p]] == 1)]
    for name, condition in filters:
        after = set(filter(condition, eligible))
        removed[name] = len(eligible)-len(after)
        eligible = after
    ids = order("vf-index", eligible)
    batches, removed["remainder"] = divmod(len(ids), 204)
    check(batches >= 30)
    groups, queries, candidates, broad = [], {}, {}, {}
    for j in range(batches):
        block = ids[204*j:204*j+204]
        seeds = block[:6]
        buckets = [[] for _ in range(9)]
        for pos, p in enumerate(order("vf-index-pool", block[6:])):
            buckets[pos%9].append(p)
        groups.append((seeds, [order("vf-index-tie", pool) for pool in buckets]))
        queries.update({p:titles[p] for p in seeds})
        candidates.update({p:titles[p] for p in block[6:]})
        for p in block:
            broad[p] = set(items[p]["descriptors"]) | set(items[p]["qualified"])
    check(len(queries) == 6*batches and len(candidates) == 198*batches)
    used = {**queries, **candidates}
    check(len(used) == len(set(used.values())) == 204*batches)
    check(set(used).isdisjoint(prior) and names.isdisjoint(used.values()))
    info = dict(records=len(items), groups=batches, queries=len(queries), candidates=len(candidates),
                removed=removed, blocked=len(prior), aliases=len(names),
                exclusions=fingerprint([sorted(prior), sorted(names)]), source=source,
                assignment=fingerprint(groups), titles=fingerprint([queries,candidates]))
    check(info == meta)
    return groups, used, broad, titles


def verify_scores(groups, titles, positive, archive):
    errors = Counter()
    check(len(groups) == len(archive))
    for index, ((queries,pools), row) in enumerate(zip(groups,archive,strict=True),1):
        check(set(row) == {"topic","reviews"} and type(row["topic"]) is int and row["topic"] == index)
        check(len(queries) == 6 and len(pools) == 9)
        for seed, series in zip(queries,row["reviews"],strict=True):
            for pool, expected in zip(pools,series,strict=True):
                check(len(pool) == len(set(pool)) == 22 and seed not in pool)
                check(len(expected) == 16 and all(type(x) is int and 0 <= x <= 10000 for x in expected))
                rank = ranks(titles[seed], [titles[p] for p in pool])
                check(len(rank) == 5 and all(sorted(r) == list(range(1,23)) for r in rank))
                utility = [int(positive(seed, p)) for p in pool]
                votes = [[divmod(10**9,60+v)[0] for v in r] for r in rank]
                for subset, archived in zip(METHODS,expected,strict=True):
                    ranking = sorted((-sum(votes[j][i] for j in subset), i) for i in range(22))
                    score = 1000*sum(utility[i] for _,i in ranking[:10])
                    errors[abs(archived-score)] += 1
    check(sum(errors.values()) == len(groups)*6*9*16)
    return dict(groups=len(groups), cells=sum(errors.values()), max_abs_error_bp=max(errors),
                mismatches=sum(errors.values())-errors[0])


def verify():
    path = STUDY / "panel.json"
    check(path.is_file())
    archived = obj(path)
    check(set(archived) == {"source","expert","index09"})
    previous, names = older()
    ordered, titles, labels = acquisition(archived["source"], previous, names)
    expert = expert_groups(ordered, titles, labels, archived["expert"]["meta"])
    items, source = indexed_source()
    all_names = set(titles.values())-{""}
    groups, used, broad, raw_titles = index_groups(items, source, previous | set(titles),
                                                  names | all_names, archived["index09"]["meta"])
    repeated_id = len(set(used) & set(titles))
    repeated_name = len(set(used.values()) & all_names)
    check(not repeated_id and not repeated_name)
    a = verify_scores(expert, titles, lambda q,p: labels[p], archived["expert"]["rows"])
    b = verify_scores(groups, used, lambda q,p: not broad[q].isdisjoint(broad[p]),
                      archived["index09"]["rows"])
    return dict(expert=a, index09=b, raw_common_ids=len(set(items)&set(titles)),
                raw_common_titles=len(set(raw_titles.values()) & all_names),
                retained_vs_full_expert_common_ids=repeated_id,
                retained_vs_full_expert_common_titles=repeated_name,
                expert_sources=len(titles), expert_eligible=len(ordered),
                index09_sources=len(items), index09_used=len(used),
                history_ids=len(previous), history_titles=len(names),
                cells=a["cells"]+b["cells"], mismatches=a["mismatches"]+b["mismatches"])


if __name__ == "__main__":
    if HERE is None:
        raise SystemExit("Pass the path of the local review cache")
    try:
        out = verify()
    except Exception as exc:
        frame = exc.__traceback__
        while frame.tb_next:
            frame = frame.tb_next
        print(json.dumps(dict(verified=0, failed_line=frame.tb_lineno)))
        raise SystemExit(1)
    out["verified"] = int(out["mismatches"] == 0)
    print(json.dumps(out, sort_keys=True))
    raise SystemExit(1-out["verified"])
