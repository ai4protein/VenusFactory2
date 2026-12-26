"""Offline reconstruction of two disjoint review bibliography samples.

The released acquisition scripts are provenance records only. Neither those
scripts nor code in a private cache is imported or executed. Both inventories
must match their receipts before a caller may request numerical scores.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode

from scripts.evidence_lab import attribution_corpus as text, fetch_trial_titles as api
from scripts.evidence_lab import fetch_replication_titles as replica, mesh_panel as mesh
from scripts.evidence_lab import passage_panel as passage, review_archive, trial_citations as trial

ARCHIVE = Path(__file__).resolve().parents[2] / "docs/rsi/direct-review/acquisition"
YEARS = {
    "2023": ("direct-review-validation", "vf-direct-review|", "fetch_direct.py",
             "fdd2c731bb9eda3ca34913c9f552a12a6b927abf8ae693dea3dfff0011dccb1c"),
    "2022": ("direct-replication-validation", "vf-direct-replication|", "fetch_replication.py",
             "555c9402cb09809ee93e2baad8b1693e01bf2d995be23a9c295fa9f8ceaf02ff"),
}
SAMPLE = 600
_digest = trial._digest


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _read(path, expected=None):
    _check(path.is_file() and not path.is_symlink(), "Missing or indirect input")
    data = path.read_bytes()
    if expected is not None and sha256(data).hexdigest() != expected:
        # A checkout may have changed LF to CRLF or vice versa.
        lf = data.replace(b"\r\n", b"\n")
        for candidate in (lf, lf.replace(b"\n", b"\r\n")):
            if sha256(candidate).hexdigest() == expected:
                return candidate
        raise ValueError("Changed input "+path.name)
    return data


def _json(raw):
    return json.loads(raw, object_pairs_hook=mesh._unique)


def _entries(raw):
    return [_json(line) for line in raw.splitlines()]


def _receipts(year, cache):
    """Use pinned public logs and validate any private copies against them."""
    _, salt, script, expected = YEARS[year]
    public = ARCHIVE / year
    hashes = _json(_read(public / "checksums.json", expected))
    private = {"cohort.json", "inventory.json", "overlap.json"}
    files = {}
    for name, checksum in hashes.items():
        path = cache if name in private else public
        files[name] = _read(path / name, checksum)
        if name not in private | {"events.jsonl", "reruns.jsonl"} and (cache / name).exists():
            _read(cache / name, checksum)
    rules = _json(files["rules.json"])
    query = api.QUERY.replace("2025-", year+"-")
    _check(files["rules.sha256"].decode("ascii").strip() == hashes["rules.json"]
           and rules["query"] == query and rules["order_prefix"] == salt
           and rules["limit"] == SAMPLE and rules["score"] is False
           and rules["api"] == api.BASE and rules["page_size"] == 1000,
           "Incorrect sampling rules")
    for name, checksum in rules["scripts_sha256"].items():
        if name == script:
            _check(checksum == hashes[name], "Acquisition script mismatch")
        elif name == "fetch_direct.py":
            _read(ARCHIVE / "2023" / name, checksum)
        else:
            _read(Path(__file__).with_name(name), checksum)
    events = _entries(files["events.jsonl"])
    if (cache / "events.jsonl").exists():
        # Later local offline checks may append events. They are not requests.
        local = _entries(_read(cache / "events.jsonl"))
        _check(local[:len(events)] == events, "Changed acquisition events")
        for event in local[len(events):]:
            _check(event["action"] in {"start","selection","bibliographies","inventory"}
                   and event.get("online", False) is False, "Unexpected acquisition after closure")
    requests = _entries(files["retrieval.jsonl"])
    _check(events[0]["action"] == "locked" and events[1]["action"] == "start"
           and events[1]["online"] is True and events[-1]["action"] == "inventory"
           and events[0]["rules_sha256"] == events[1]["rules_sha256"] == hashes["rules.json"]
           and events[0]["at"] <= events[1]["at"] <= min(r["at"] for r in requests)
           and max(r["at"] for r in requests) <= events[-1]["at"],
           "Invalid acquisition timeline")
    return rules, hashes, files, events, requests


def _history(folder):
    """Recover the complete pre-2023 inventories without decoding any triage judgment."""
    root = folder / "review-inheritance-validation"
    ids, names = review_archive.historical(root)
    raw = _read(root / review_archive.FILENAME, review_archive.SHA256)
    pids = {line.partition(b"\t")[0].decode("ascii") for line in raw.splitlines()}
    _check(len(pids) == 12604 and all(map(mesh._pmid,pids)), "Invalid archive roster")
    titles, pages = passage._titles(root, pids)
    ids.update(pids)
    names.update(t for t in titles.values() if t)
    complete = {p:titles.get(p,"") for p in pids}
    index = root / "index09"
    manifest = passage._json(index / "records.json")
    seen = set()
    for item in mesh._records(index, manifest):
        p = item["id"]
        _check(p not in seen, "Duplicate index identifier")
        seen.add(p)
        title = text._normal(item["title"])
        if title:
            names.add(title)
    _check(len(seen) == manifest["total"] == 25103
           and sorted(seen,key=int) == passage._json(index / "identifiers.json"),
           "Incomplete index roster")
    ids.update(seen)
    info = dict(ids=len(ids), titles=len(names), ids_sha256=_digest(sorted(ids)),
                titles_sha256=_digest(sorted(names)), archive_titles_sha256=_digest(complete),
                archive_pages_sha256=pages, index09_manifest_sha256=_digest(manifest))
    return set(map(int,ids)), names, info


class _Pages:
    """Constrain every cached projection to its endpoint, parameters and response digest."""

    def __init__(self, cache, rules, requests):
        self.root, self.rules = cache, rules
        self.success = Counter((r["request"],r["body"],r["returned"])
                               for r in requests if "error" not in r)
        self.opened = set()

    def page(self, path, endpoint, **params):
        url = api.BASE + endpoint + "?" + urlencode(dict(**params, format="json", pageSize=1000))
        page = _json(_read(path))
        _check(set(page) == {"hits","items","cursor","body","url"} and page["url"] == api.sha(url)
               and type(page["hits"]) is int and page["hits"] >= 0
               and isinstance(page["items"],list) and len(page["items"]) <= 1000,
               "Invalid bibliographic page")
        fields = self.rules["source_fields" if endpoint == "search" else "reference_fields"]
        _check(all(set(row) == set(fields) and all(type(v) is str for v in row.values())
                   for row in page["items"]), "Unexpected bibliographic fields")
        key = page["url"], page["body"], len(page["items"])
        _check(path not in self.opened and self.success[key] == 1, "Missing or duplicate receipt")
        self.opened.add(path)
        self.success[key] -= 1
        return page

    def collect(self, pid=None):
        records, cursor, hits = [], "*", None
        for n in range(20):
            if pid is None:
                page = self.page(self.root / f"search-{n}.json", "search", query=self.rules["query"],
                                 cursorMark=cursor, resultType="lite")
            else:
                page = self.page(self.root / "refs" / f"{pid}-{n+1}.json",
                                 "MED/"+pid+"/references", page=n+1)
            if hits is None:
                hits = page["hits"]
            records.extend(page["items"])
            _check(hits == page["hits"] and len(records) <= hits, "Inconsistent page counts")
            if len(records) == hits:
                return records
            cursor = page["cursor"]
            _check(page["items"] and (pid is not None or type(cursor) is str and cursor),
                   "Incomplete pagination")
        raise ValueError("Incomplete bibliography")

    def finish(self):
        available = set(self.root.glob("search-*.json")) | set((self.root/"refs").glob("*.json"))
        _check(available == self.opened and not any(self.success.values()), "Unused receipt or page")


def _select(year, docs, prior, names):
    _check(len({r["id"] for r in docs}) == len(docs), "Duplicate search result")
    candidates = {}
    for r in docs:
        pid, title = r["id"], text._normal(r["title"])
        if (r["source"] == "MED" and mesh._pmid(pid) and int(pid) not in prior and title not in names
                and r["isOpenAccess"] == r["hasReferences"] == "Y"
                and r["firstPublicationDate"].startswith(year+"-")
                and {"protein","proteins"}.intersection(title.split())):
            candidates[pid] = title
    salt = YEARS[year][1]
    unique = {}
    for p in sorted(candidates, key=lambda k:api.sha(salt+k)):
        unique.setdefault(candidates[p],p)
    _check(len(unique) >= SAMPLE, "Insufficient eligible reviews")
    return dict(hits=len(docs), eligible=len(candidates), unique=len(unique),
                query=api.QUERY.replace("2025-",year+"-"), selected=list(unique.values())[:SAMPLE])


def _year(folder, year, history):
    cache = folder / YEARS[year][0]
    prior, names, info = history
    rules, hashes, files, events, requests = _receipts(year, cache)
    _check(rules["history"] == info, "Historical inventory mismatch")
    pages = _Pages(cache, rules, requests)
    docs = pages.collect()
    cohort = _select(year, docs, prior, names)
    _check(cohort == _json(files["cohort.json"]), "Changed sample")
    selected = cohort["selected"]
    refs = {s:pages.collect(s) for s in selected}
    pages.finish()
    meta, groups, queries, titles, owner = replica._prepare(docs, selected, refs, prior, names)
    for key in ("prior_source_sha256","prior_cohort_sha256"):
        meta["legacy_2025_"+key] = meta.pop(key)
    meta.update(source_sha256=_digest([docs,refs]), cohort_sha256=_digest(cohort),
                rules_sha256=hashes["rules.json"], history=info)
    _check(meta == _json(files["inventory.json"]) and _digest(meta) == events[-1]["inventory_sha256"],
           "Source or group mismatch")
    used = set(map(int,queries)) | set(map(int,titles)), set(queries.values()) | set(titles.values())
    _check(len(used[0]) == len(used[1]) == meta["reviews"]+meta["candidates"]
           and not used[0] & prior and not used[1] & names, "Historical document overlap")
    return meta, (groups,queries,titles,owner), used, (docs,refs,hashes,files)


def _extend(history, raw):
    prior, names, info = history
    docs, refs, hashes, _ = raw
    # Include every retrieval, even an ineligible review or a citation removed
    # before grouping. Title-only records also contribute exclusion aliases.
    ids, titles = replica._blocked(set(), docs, refs)
    blocked, aliases = prior | ids, names | titles
    keys = (YEARS["2023"][2],"rules.json","cohort.json","inventory.json","retrieval.jsonl")
    current = dict(prior=info, direct_sha256={key:hashes[key] for key in keys},
                   direct_search=len(docs), direct_review_count=len(refs),
                   direct_references=sum(map(len,refs.values())), direct_ids=len(ids),
                   direct_titles=len(titles), ids=len(blocked), titles=len(aliases),
                   ids_sha256=_digest(sorted(map(str,blocked))), titles_sha256=_digest(sorted(aliases)))
    return (blocked,aliases,current), (ids,titles)


def build(folder: Path, score: bool = False) -> dict:
    """Use the parent directory of the two independent local caches as folder."""
    if type(score) is not bool:
        raise TypeError("score must be a boolean")
    history = _history(folder)
    first = _year(folder, "2023", history)
    extended, all_first = _extend(history, first[3])
    second = _year(folder, "2022", extended)
    overlap = {}
    for key, source in (("full2023",all_first), ("used2023",first[2]), ("history",extended)):
        overlap["overlap_"+key+"_id"] = len(second[2][0] & source[0])
        overlap["overlap_"+key+"_title"] = len(second[2][1] & source[1])
    _check(not any(overlap.values()) and overlap == _json(second[3][3]["overlap.json"]),
           "Cross-year overlap")
    samples = {"2023":first,"2022":second}
    if not score:
        return {year:item[0] for year,item in samples.items()}
    return {year:dict(meta=item[0], rows=trial._panel(*item[1])) for year,item in samples.items()}
